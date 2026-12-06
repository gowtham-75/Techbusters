"""Structured execution events (persisted + logged). Summaries are short operational notes,
never chain-of-thought, and all data is masked before storage."""

from __future__ import annotations

from typing import Any

from app.core.logging import get_logger
from app.core.security import mask_sensitive, truncate
from app.repositories import Repositories
from app.schemas.contracts import WorkflowExecutionEvent

logger = get_logger("sandesh.events")


class EventRecorder:
    def __init__(self, repos: Repositories) -> None:
        self._repos = repos

    def record(
        self,
        *,
        execution_id: str,
        thread_id: str,
        workflow: str,
        event_type: str,
        summary: str,
        status: str = "success",
        agent: str | None = None,
        node: str | None = None,
        data: dict[str, Any] | None = None,
    ) -> WorkflowExecutionEvent:
        summary = truncate(mask_sensitive(summary), 300)
        event = self._repos.executions.add_event(
            execution_id=execution_id,
            thread_id=thread_id,
            workflow=workflow,
            event_type=event_type,
            status=status,
            summary=summary,
            agent=agent,
            node=node,
            data=data,
        )
        logger.info(
            summary,
            extra={
                "event_type": event_type,
                "execution_id": execution_id,
                "thread_id": thread_id,
                "workflow": workflow,
                "agent": agent,
                "node": node,
                "status": status,
                "sequence": event.sequence,
            },
        )
        return event
