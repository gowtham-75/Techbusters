"""Common agent plumbing: every agent calls tools only through the registry, under its own
caller identity, and reports concise operational events (never chain-of-thought)."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from pydantic import BaseModel

from app.services.events import EventRecorder
from app.tools.registry import ToolContext, ToolRegistry


class BaseAgent:
    name: str = "Agent"

    def __init__(self, registry: ToolRegistry, events: EventRecorder) -> None:
        self.registry = registry
        self.events = events

    def _ctx(self, ctx: ToolContext) -> ToolContext:
        return replace(ctx, caller=self.name)

    def tool(self, name: str, args: dict[str, Any] | BaseModel, ctx: ToolContext) -> dict[str, Any]:
        return self.registry.run(name, args, self._ctx(ctx))

    def try_tool(self, name: str, args: dict[str, Any] | BaseModel, ctx: ToolContext) -> tuple[dict[str, Any] | None, str | None]:
        result = self.registry.execute(name, args, self._ctx(ctx))
        if result.status == "success":
            return result.output, None
        return None, result.error or result.status

    def emit(self, ctx: ToolContext, event_type: str, summary: str, status: str = "success", data: dict | None = None,
             node: str | None = None) -> None:
        self.events.record(execution_id=ctx.execution_id, thread_id=ctx.thread_id, workflow=ctx.workflow,
                           event_type=event_type, summary=summary, status=status, agent=self.name, node=node, data=data)
