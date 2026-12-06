"""Application error hierarchy mapped to a consistent JSON error envelope."""

from __future__ import annotations

from typing import Any


class AppError(Exception):
    status_code: int = 400
    code: str = "bad_request"

    def __init__(self, message: str, *, code: str | None = None, status_code: int | None = None, details: Any = None):
        super().__init__(message)
        self.message = message
        if code:
            self.code = code
        if status_code:
            self.status_code = status_code
        self.details = details


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"


class ApprovalError(AppError):
    status_code = 409
    code = "approval_invalid"


class ApprovalExpiredError(ApprovalError):
    status_code = 410
    code = "approval_expired"


class ValidationFailedError(AppError):
    status_code = 422
    code = "validation_failed"


class PolicyViolationError(AppError):
    status_code = 403
    code = "policy_violation"


class WorkflowFailedError(AppError):
    status_code = 500
    code = "workflow_failed"


class ToolExecutionError(AppError):
    status_code = 500
    code = "tool_failed"
