"""Central tool registry and guarded execution boundary.

Agents never call protected services directly. Every call goes through `ToolRegistry.execute`,
which: validates arguments -> checks permission/caller -> enforces server-side approval
(single-use, payload-bound) -> runs with a timeout -> validates output -> persists a masked
tool execution record -> emits TOOL_* events.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, ValidationError

from app.core.errors import ApprovalError, ToolExecutionError
from app.core.logging import get_logger
from app.core.security import truncate
from app.repositories import Repositories
from app.schemas.contracts import Permission, ToolResult
from app.services.approvals import ApprovalService
from app.services.events import EventRecorder

logger = get_logger(__name__)

# Which permissions each workflow may exercise. Anything not listed is READ_ONLY.
WORKFLOW_PERMISSIONS: dict[str, frozenset[Permission]] = {
    "reply_send": frozenset({Permission.READ_ONLY, Permission.EXTERNAL_SIDE_EFFECT}),
    "reminder_create": frozenset({Permission.READ_ONLY, Permission.LOCAL_WRITE}),
    "forward_create": frozenset({Permission.READ_ONLY, Permission.EXTERNAL_SIDE_EFFECT}),
    "open_link": frozenset({Permission.READ_ONLY, Permission.EXTERNAL_SIDE_EFFECT}),
}


def permissions_for(workflow: str) -> frozenset[Permission]:
    return WORKFLOW_PERMISSIONS.get(workflow, frozenset({Permission.READ_ONLY}))


@dataclass(frozen=True)
class ToolContext:
    thread_id: str
    execution_id: str
    workflow: str
    caller: str
    allowed_permissions: frozenset[Permission] = field(default_factory=lambda: frozenset({Permission.READ_ONLY}))
    approval_id: str | None = None


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    input_model: type[BaseModel]
    output_model: type[BaseModel]
    permission: Permission
    requires_approval: bool
    handler: Callable[[Any, ToolContext], Any]
    provider: Callable[[], tuple[str, bool]] = lambda: ("internal", False)
    timeout_seconds: float | None = None
    allowed_callers: frozenset[str] | None = None

    def describe(self) -> dict[str, Any]:
        provider, mock = self.provider()
        return {
            "name": self.name,
            "description": self.description,
            "permission": self.permission.value,
            "requires_approval": self.requires_approval,
            "provider": provider,
            "mock": mock,
            "input_schema": self.input_model.model_json_schema(),
            "output_schema": self.output_model.model_json_schema(),
        }


class ToolRegistry:
    def __init__(
        self,
        repos: Repositories,
        events: EventRecorder,
        approvals: ApprovalService,
        default_timeout_seconds: float,
    ) -> None:
        self._repos = repos
        self._events = events
        self._approvals = approvals
        self._default_timeout = default_timeout_seconds
        self._specs: dict[str, ToolSpec] = {}
        self._pool = ThreadPoolExecutor(max_workers=8, thread_name_prefix="tool")

    def register(self, spec: ToolSpec) -> None:
        if spec.name in self._specs:
            raise ValueError(f"Tool {spec.name} already registered")
        if spec.permission != Permission.READ_ONLY and not spec.requires_approval:
            raise ValueError(f"Tool {spec.name} has side effects and must require approval")
        self._specs[spec.name] = spec

    def get(self, name: str) -> ToolSpec | None:
        return self._specs.get(name)

    def names(self) -> list[str]:
        return sorted(self._specs)

    def describe(self) -> list[dict[str, Any]]:
        return [self._specs[n].describe() for n in self.names()]

    def canonical_payload(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Normalise arguments exactly as `execute` will, so approval hashes match."""
        spec = self._specs[name]
        return spec.input_model.model_validate(arguments).model_dump(mode="json")

    # ------------------------------------------------------------------ execution
    def execute(self, name: str, arguments: dict[str, Any] | BaseModel, ctx: ToolContext) -> ToolResult:
        spec = self._specs.get(name)
        raw_args = arguments.model_dump(mode="json") if isinstance(arguments, BaseModel) else dict(arguments)
        if spec is None:
            self._event(ctx, "TOOL_DENIED", f"Unknown tool '{name}' was rejected", "denied", {"tool": name})
            return ToolResult(tool_name=name, status="denied", error="Unknown tool", permission=Permission.READ_ONLY,
                              requires_approval=False, provider="none", mock=False)
        provider, mock = spec.provider()
        self._event(ctx, "TOOL_REQUESTED", f"{ctx.caller} requested {name}", "started",
                    {"tool": name, "permission": spec.permission.value, "requires_approval": spec.requires_approval})

        def finish(status: str, *, output: dict[str, Any] | None = None, error: str | None = None,
                   started: float, approval_id: str | None = None) -> ToolResult:
            duration = int((time.perf_counter() - started) * 1000)
            record_id = self._repos.tool_runs.add(
                execution_id=ctx.execution_id,
                thread_id=ctx.thread_id,
                tool_name=name,
                caller=ctx.caller,
                permission=spec.permission.value,
                requires_approval=spec.requires_approval,
                approval_id=approval_id,
                status=status,
                arguments=raw_args,
                output=output,
                error=error,
                provider=provider,
                mock=mock,
                duration_ms=duration,
            )
            event_type = {"success": "TOOL_COMPLETED", "denied": "TOOL_DENIED"}.get(status, "TOOL_FAILED")
            summary = f"{name} {status}" + (f": {truncate(error, 140)}" if error else "")
            self._event(ctx, event_type, summary, status, {"tool": name, "duration_ms": duration, "provider": provider, "mock": mock})
            return ToolResult(tool_name=name, status=status, output=output, error=error, permission=spec.permission,
                              requires_approval=spec.requires_approval, approval_id=approval_id, provider=provider,
                              mock=mock, duration_ms=duration, record_id=record_id)

        started = time.perf_counter()
        # 1. validate arguments
        try:
            parsed = spec.input_model.model_validate(raw_args)
        except ValidationError as exc:
            return finish("failed", error=f"Invalid arguments: {exc.error_count()} error(s)", started=started)
        canonical_args = parsed.model_dump(mode="json")
        # 2. permission and caller checks
        if spec.permission not in ctx.allowed_permissions:
            return finish("denied", error=f"Workflow '{ctx.workflow}' is not permitted to use {spec.permission.value} tools",
                          started=started)
        if spec.allowed_callers is not None and ctx.caller not in spec.allowed_callers:
            return finish("denied", error=f"Caller '{ctx.caller}' is not allowed to use {name}", started=started)
        # 3. server-side approval enforcement (single use, payload-bound)
        approval_id: str | None = None
        if spec.requires_approval:
            try:
                approval = self._approvals.consume(ctx.approval_id, thread_id=ctx.thread_id, tool_name=name, payload=canonical_args)
                approval_id = approval.id
            except ApprovalError as exc:
                return finish("denied", error=exc.message, started=started, approval_id=ctx.approval_id)
        # 4. execute. Side-effecting tools run inline so a timeout can never hide a completed write.
        try:
            if spec.permission == Permission.READ_ONLY:
                future = self._pool.submit(spec.handler, parsed, ctx)
                result = future.result(timeout=spec.timeout_seconds or self._default_timeout)
            else:
                result = spec.handler(parsed, ctx)
        except FutureTimeout:
            return finish("timeout", error=f"{name} timed out", started=started, approval_id=approval_id)
        except Exception as exc:  # noqa: BLE001 - tool boundary
            logger.warning("Tool failed", extra={"tool": name, "error_type": type(exc).__name__})
            message = exc.message if hasattr(exc, "message") else f"{type(exc).__name__}"
            return finish("failed", error=str(message), started=started, approval_id=approval_id)
        # 5. validate output
        try:
            output_model = result if isinstance(result, spec.output_model) else spec.output_model.model_validate(result)
        except ValidationError as exc:
            return finish("failed", error=f"Invalid tool output: {exc.error_count()} error(s)", started=started, approval_id=approval_id)
        return finish("success", output=output_model.model_dump(mode="json"), started=started, approval_id=approval_id)

    def run(self, name: str, arguments: dict[str, Any] | BaseModel, ctx: ToolContext) -> dict[str, Any]:
        """Execute and return output, raising ToolExecutionError on any non-success."""
        result = self.execute(name, arguments, ctx)
        if result.status != "success" or result.output is None:
            raise ToolExecutionError(result.error or f"{name} failed", code=f"tool_{result.status}",
                                     details={"tool": name, "status": result.status})
        return result.output

    def _event(self, ctx: ToolContext, event_type: str, summary: str, status: str, data: dict[str, Any]) -> None:
        self._events.record(
            execution_id=ctx.execution_id,
            thread_id=ctx.thread_id,
            workflow=ctx.workflow,
            event_type=event_type,
            summary=summary,
            status=status,
            agent=ctx.caller,
            data=data,
        )
