"""Server-side human approval records.

An approval is bound to thread, execution, tool and the exact payload (sha256 hash). It is
single-use: execution atomically moves it APPROVED -> CONSUMED, so replays are rejected.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from app.core.clock import Clock
from app.core.errors import ApprovalError, ApprovalExpiredError, NotFoundError
from app.core.security import new_id, payload_hash
from app.repositories import Repositories
from app.schemas.contracts import ApprovalRequest, ApprovalStatus

OPEN_STATUSES = (ApprovalStatus.PENDING, ApprovalStatus.APPROVED)


class ApprovalService:
    def __init__(self, repos: Repositories, clock: Clock, ttl_seconds: int) -> None:
        self._repos = repos
        self._clock = clock
        self._ttl = ttl_seconds

    def create(
        self,
        *,
        thread_id: str,
        execution_id: str,
        action_type: str,
        tool_name: str,
        payload: dict[str, Any],
        summary: str,
    ) -> ApprovalRequest:
        self.supersede_open(thread_id, tool_name=tool_name, reason="Replaced by a newer approval request")
        now = self._clock.now()
        approval = ApprovalRequest(
            id=new_id("approval"),
            thread_id=thread_id,
            execution_id=execution_id,
            action_type=action_type,
            tool_name=tool_name,
            payload=payload,
            payload_hash=payload_hash(payload),
            status=ApprovalStatus.PENDING,
            summary=summary,
            created_at=now,
            expires_at=now + timedelta(seconds=self._ttl),
        )
        return self._repos.approvals.create(approval)

    def get(self, approval_id: str) -> ApprovalRequest:
        approval = self._repos.approvals.get(approval_id)
        if approval is None:
            raise NotFoundError(f"Approval {approval_id} not found", code="APPROVAL_NOT_FOUND")
        return approval

    def is_expired(self, approval: ApprovalRequest) -> bool:
        return self._clock.now() >= approval.expires_at

    def validate_decision(self, approval_id: str, *, thread_id: str, payload_hash_value: str) -> ApprovalRequest:
        """Validate a user decision before the graph is resumed."""
        approval = self.get(approval_id)
        if approval.thread_id != thread_id:
            raise ApprovalError("Approval does not belong to this conversation", code="APPROVAL_THREAD_MISMATCH")
        if approval.status != ApprovalStatus.PENDING:
            raise ApprovalError(
                f"Approval is {approval.status.value}, not PENDING", code="APPROVAL_NOT_PENDING",
                details={"status": approval.status.value},
            )
        if approval.payload_hash != payload_hash_value:
            raise ApprovalError("Approval payload does not match the proposed action", code="APPROVAL_PAYLOAD_MISMATCH")
        if self.is_expired(approval):
            self._repos.approvals.transition(approval.id, [ApprovalStatus.PENDING], ApprovalStatus.EXPIRED, reason="Expired before decision")
            raise ApprovalExpiredError("This approval request has expired. Please start the action again.", code="APPROVAL_EXPIRED")
        return approval

    def decide(self, approval_id: str, approve: bool, reason: str | None = None) -> bool:
        target = ApprovalStatus.APPROVED if approve else ApprovalStatus.REJECTED
        return self._repos.approvals.transition(approval_id, [ApprovalStatus.PENDING], target, reason=reason)

    def consume(self, approval_id: str | None, *, thread_id: str, tool_name: str, payload: dict[str, Any]) -> ApprovalRequest:
        """Called by the tool registry immediately before a protected tool runs."""
        if not approval_id:
            raise ApprovalError("This action requires an approved request", code="APPROVAL_REQUIRED")
        approval = self.get(approval_id)
        if approval.thread_id != thread_id:
            raise ApprovalError("Approval does not belong to this conversation", code="APPROVAL_THREAD_MISMATCH")
        if approval.tool_name != tool_name:
            raise ApprovalError("Approval was issued for a different action", code="APPROVAL_TOOL_MISMATCH")
        if approval.payload_hash != payload_hash(payload):
            raise ApprovalError("Action payload changed after approval", code="APPROVAL_PAYLOAD_MISMATCH")
        if approval.status != ApprovalStatus.APPROVED:
            raise ApprovalError(f"Approval is {approval.status.value}, not APPROVED", code="APPROVAL_NOT_APPROVED")
        if self.is_expired(approval):
            self._repos.approvals.transition(approval.id, [ApprovalStatus.APPROVED], ApprovalStatus.EXPIRED, reason="Expired before execution")
            raise ApprovalExpiredError("Approval expired before execution", code="APPROVAL_EXPIRED")
        if not self._repos.approvals.transition(approval.id, [ApprovalStatus.APPROVED], ApprovalStatus.CONSUMED, consumed=True):
            raise ApprovalError("Approval was already used", code="APPROVAL_ALREADY_USED")
        return approval

    def supersede_open(self, thread_id: str, *, tool_name: str | None = None, reason: str = "Superseded") -> list[str]:
        superseded: list[str] = []
        for approval in self._repos.approvals.open_for_thread(thread_id):
            if tool_name and approval.tool_name != tool_name:
                continue
            if self._repos.approvals.transition(approval.id, OPEN_STATUSES, ApprovalStatus.SUPERSEDED, reason=reason):
                superseded.append(approval.id)
        return superseded
