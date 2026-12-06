"""Repository layer. Business logic depends on these methods, not on SQLAlchemy sessions.

Each call opens a short-lived session, so repositories are safe to share across
request threads and graph nodes.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.security import mask_data, mask_sensitive, new_id
from app.db.models import (
    ApprovalRecord,
    ContactRecord,
    ConversationRecord,
    ConversationTurnRecord,
    ExecutionEventRecord,
    ForwardRecord,
    MessageAnalysisRecord,
    MessageRecord,
    ReminderRecord,
    ReplyDraftRecord,
    SimulatedSentMessageRecord,
    ToolExecutionRecord,
    UrlOpenRecord,
    UrlSafetyAssessmentRecord,
    WorkflowExecutionRecord,
)
from app.schemas.contracts import (
    ApprovalRequest,
    ApprovalStatus,
    Contact,
    ConversationInfo,
    ConversationTurn,
    InputChannel,
    Message,
    MessageAnalysis,
    ReplyDraft,
    SavedReminder,
    UrlSafetyAssessment,
    WorkflowExecutionEvent,
)


def aware(dt: datetime | None) -> datetime | None:
    """SQLite drops tzinfo; all stored datetimes are UTC."""
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class _Repo:
    def __init__(self, session_factory: sessionmaker[Session]):
        self._sf = session_factory


# --------------------------------------------------------------------------- messages


class MessageRepository(_Repo):
    @staticmethod
    def _to_model(r: MessageRecord) -> Message:
        return Message(
            id=r.id,
            sender=r.sender,
            initials=r.initials,
            content=r.content,
            timestamp_label=r.timestamp_label,
            source=r.source,  # type: ignore[arg-type]
            category=r.category,  # type: ignore[arg-type]
            priority=r.priority,  # type: ignore[arg-type]
            unread=r.unread,
            avatar_color=r.avatar_color,
        )

    def list(self) -> list[Message]:
        with self._sf() as s:
            rows = s.scalars(select(MessageRecord).order_by(MessageRecord.sort_order)).all()
            return [self._to_model(r) for r in rows]

    def get(self, message_id: str) -> Message | None:
        with self._sf() as s:
            r = s.get(MessageRecord, message_id)
            return self._to_model(r) if r else None

    def mark_read(self, message_id: str) -> None:
        with self._sf() as s, s.begin():
            s.execute(update(MessageRecord).where(MessageRecord.id == message_id).values(unread=False))

    def count(self) -> int:
        with self._sf() as s:
            return int(s.scalar(select(func.count(MessageRecord.id))) or 0)


class ContactRepository(_Repo):
    def list(self) -> list[Contact]:
        with self._sf() as s:
            return [Contact(id=r.id, name=r.name, initials=r.initials) for r in s.scalars(select(ContactRecord)).all()]

    def get(self, contact_id: str) -> Contact | None:
        with self._sf() as s:
            r = s.get(ContactRecord, contact_id)
            return Contact(id=r.id, name=r.name, initials=r.initials) if r else None


# --------------------------------------------------------------------------- conversations


class ConversationRepository(_Repo):
    @staticmethod
    def _to_model(r: ConversationRecord) -> ConversationInfo:
        return ConversationInfo(
            thread_id=r.thread_id,
            message_id=r.message_id,
            language=r.language,
            status=r.status,
            active_reply_draft_id=r.active_reply_draft_id,
            reminder_draft=r.reminder_draft,
            created_at=aware(r.created_at),
            updated_at=aware(r.updated_at),
        )

    def create(self, message_id: str, language: str, thread_id: str | None = None) -> ConversationInfo:
        with self._sf() as s, s.begin():
            now = _utcnow()
            rec = ConversationRecord(
                thread_id=thread_id or new_id("thread"),
                message_id=message_id,
                language=language,
                status="RECEIVED",
                created_at=now,
                updated_at=now,
            )
            s.add(rec)
            s.flush()
            return self._to_model(rec)

    def get(self, thread_id: str) -> ConversationInfo | None:
        with self._sf() as s:
            r = s.get(ConversationRecord, thread_id)
            return self._to_model(r) if r else None

    def update(self, thread_id: str, **fields: Any) -> None:
        allowed = {"language", "status", "active_reply_draft_id", "reminder_draft"}
        values = {k: v for k, v in fields.items() if k in allowed}
        if not values:
            return
        values["updated_at"] = _utcnow()
        with self._sf() as s, s.begin():
            s.execute(update(ConversationRecord).where(ConversationRecord.thread_id == thread_id).values(**values))

    def add_turn(
        self,
        thread_id: str,
        role: str,
        content: str,
        language: str,
        input_channel: InputChannel | str | None = None,
        intent: str | None = None,
        execution_id: str | None = None,
    ) -> ConversationTurn:
        channel = input_channel.value if isinstance(input_channel, InputChannel) else input_channel
        with self._sf() as s, s.begin():
            rec = ConversationTurnRecord(
                id=new_id("turn"),
                thread_id=thread_id,
                role=role,
                content=mask_sensitive(content),
                language=language,
                input_channel=channel,
                intent=intent,
                execution_id=execution_id,
                created_at=_utcnow(),
            )
            s.add(rec)
            s.flush()
            return self._turn(rec)

    @staticmethod
    def _turn(r: ConversationTurnRecord) -> ConversationTurn:
        return ConversationTurn(
            id=r.id,
            thread_id=r.thread_id,
            role=r.role,  # type: ignore[arg-type]
            content=r.content,
            language=r.language,
            input_channel=r.input_channel,  # type: ignore[arg-type]
            intent=r.intent,
            execution_id=r.execution_id,
            created_at=aware(r.created_at),
        )

    def list_turns(self, thread_id: str, limit: int = 50) -> list[ConversationTurn]:
        with self._sf() as s:
            rows = s.scalars(
                select(ConversationTurnRecord)
                .where(ConversationTurnRecord.thread_id == thread_id)
                .order_by(ConversationTurnRecord.created_at.desc(), ConversationTurnRecord.id.desc())
                .limit(limit)
            ).all()
            return [self._turn(r) for r in reversed(rows)]


class AnalysisRepository(_Repo):
    def save(self, analysis: MessageAnalysis, thread_id: str | None, execution_id: str | None) -> str:
        with self._sf() as s, s.begin():
            rec = MessageAnalysisRecord(
                id=new_id("analysis"),
                message_id=analysis.message_id,
                thread_id=thread_id,
                execution_id=execution_id,
                analysis=analysis.model_dump(mode="json"),
                created_at=_utcnow(),
            )
            s.add(rec)
            return rec.id

    def latest_for_thread(self, thread_id: str) -> MessageAnalysis | None:
        with self._sf() as s:
            r = s.scalars(
                select(MessageAnalysisRecord)
                .where(MessageAnalysisRecord.thread_id == thread_id)
                .order_by(MessageAnalysisRecord.created_at.desc())
                .limit(1)
            ).first()
            return MessageAnalysis.model_validate(r.analysis) if r else None


# --------------------------------------------------------------------------- executions & events


class ExecutionRepository(_Repo):
    def start(self, execution_id: str, thread_id: str, workflow: str, request: dict[str, Any]) -> None:
        with self._sf() as s, s.begin():
            s.add(
                WorkflowExecutionRecord(
                    id=execution_id,
                    thread_id=thread_id,
                    workflow=workflow,
                    status="RECEIVED",
                    request=mask_data(request),
                    started_at=_utcnow(),
                )
            )

    def set_status(
        self, execution_id: str, status: str, *, summary: str | None = None, error: str | None = None, completed: bool = False
    ) -> None:
        values: dict[str, Any] = {"status": status}
        if summary is not None:
            values["result_summary"] = summary
        if error is not None:
            values["error"] = error
        if completed:
            values["completed_at"] = _utcnow()
        with self._sf() as s, s.begin():
            s.execute(update(WorkflowExecutionRecord).where(WorkflowExecutionRecord.id == execution_id).values(**values))

    def get(self, execution_id: str) -> dict[str, Any] | None:
        with self._sf() as s:
            r = s.get(WorkflowExecutionRecord, execution_id)
            if not r:
                return None
            return {
                "execution_id": r.id,
                "thread_id": r.thread_id,
                "workflow": r.workflow,
                "status": r.status,
                "request": r.request,
                "result_summary": r.result_summary,
                "error": r.error,
                "started_at": aware(r.started_at),
                "completed_at": aware(r.completed_at),
            }

    def add_event(
        self,
        *,
        execution_id: str,
        thread_id: str,
        workflow: str,
        event_type: str,
        status: str,
        summary: str,
        agent: str | None = None,
        node: str | None = None,
        data: dict[str, Any] | None = None,
    ) -> WorkflowExecutionEvent:
        for _attempt in range(5):
            try:
                with self._sf() as s, s.begin():
                    seq = (
                        s.scalar(
                            select(func.max(ExecutionEventRecord.sequence)).where(
                                ExecutionEventRecord.execution_id == execution_id
                            )
                        )
                        or 0
                    ) + 1
                    rec = ExecutionEventRecord(
                        execution_id=execution_id,
                        thread_id=thread_id,
                        sequence=seq,
                        event_type=event_type,
                        agent=agent,
                        node=node,
                        workflow=workflow,
                        status=status,
                        summary=summary,
                        data=mask_data(data) if data else None,
                        timestamp=_utcnow(),
                    )
                    s.add(rec)
                    s.flush()
                    return self._event(rec)
            except IntegrityError:
                continue
        raise RuntimeError("Could not allocate event sequence")

    @staticmethod
    def _event(r: ExecutionEventRecord) -> WorkflowExecutionEvent:
        return WorkflowExecutionEvent(
            execution_id=r.execution_id,
            thread_id=r.thread_id,
            sequence=r.sequence,
            event_type=r.event_type,
            agent=r.agent,
            node=r.node,
            workflow=r.workflow,
            status=r.status,
            summary=r.summary,
            timestamp=aware(r.timestamp),
            data=r.data,
        )

    def list_events(self, execution_id: str) -> list[WorkflowExecutionEvent]:
        with self._sf() as s:
            rows = s.scalars(
                select(ExecutionEventRecord)
                .where(ExecutionEventRecord.execution_id == execution_id)
                .order_by(ExecutionEventRecord.sequence)
            ).all()
            return [self._event(r) for r in rows]

    def list_thread_events(self, thread_id: str, limit: int = 200) -> list[WorkflowExecutionEvent]:
        with self._sf() as s:
            rows = s.scalars(
                select(ExecutionEventRecord)
                .where(ExecutionEventRecord.thread_id == thread_id)
                .order_by(ExecutionEventRecord.id.desc())
                .limit(limit)
            ).all()
            return [self._event(r) for r in reversed(rows)]


class ToolExecutionRepository(_Repo):
    def add(self, **fields: Any) -> str:
        rec_id = new_id("toolrun")
        fields["arguments"] = mask_data(fields.get("arguments"))
        fields["output"] = mask_data(fields.get("output"))
        with self._sf() as s, s.begin():
            s.add(ToolExecutionRecord(id=rec_id, created_at=_utcnow(), **fields))
        return rec_id

    def list_for_execution(self, execution_id: str) -> list[dict[str, Any]]:
        with self._sf() as s:
            rows = s.scalars(select(ToolExecutionRecord).where(ToolExecutionRecord.execution_id == execution_id)).all()
            return [
                {"id": r.id, "tool_name": r.tool_name, "status": r.status, "approval_id": r.approval_id, "error": r.error}
                for r in rows
            ]

    def count(self, tool_name: str | None = None, status: str | None = None) -> int:
        with self._sf() as s:
            q = select(func.count(ToolExecutionRecord.id))
            if tool_name:
                q = q.where(ToolExecutionRecord.tool_name == tool_name)
            if status:
                q = q.where(ToolExecutionRecord.status == status)
            return int(s.scalar(q) or 0)


# --------------------------------------------------------------------------- approvals


class ApprovalRepository(_Repo):
    @staticmethod
    def _to_model(r: ApprovalRecord) -> ApprovalRequest:
        return ApprovalRequest(
            id=r.id,
            thread_id=r.thread_id,
            execution_id=r.execution_id,
            action_type=r.action_type,
            tool_name=r.tool_name,
            payload=r.payload,
            payload_hash=r.payload_hash,
            status=r.status,  # type: ignore[arg-type]
            summary=r.summary,
            created_at=aware(r.created_at),
            expires_at=aware(r.expires_at),
            decided_at=aware(r.decided_at),
            decision_reason=r.decision_reason,
        )

    def create(self, approval: ApprovalRequest) -> ApprovalRequest:
        with self._sf() as s, s.begin():
            rec = ApprovalRecord(
                id=approval.id,
                thread_id=approval.thread_id,
                execution_id=approval.execution_id,
                action_type=approval.action_type,
                tool_name=approval.tool_name,
                payload=approval.payload,
                payload_hash=approval.payload_hash,
                status=approval.status.value,
                summary=approval.summary,
                created_at=approval.created_at,
                expires_at=approval.expires_at,
            )
            s.add(rec)
            s.flush()
            return self._to_model(rec)

    def get(self, approval_id: str) -> ApprovalRequest | None:
        with self._sf() as s:
            r = s.get(ApprovalRecord, approval_id)
            return self._to_model(r) if r else None

    def transition(
        self,
        approval_id: str,
        from_statuses: Iterable[ApprovalStatus],
        to_status: ApprovalStatus,
        *,
        reason: str | None = None,
        consumed: bool = False,
    ) -> bool:
        """Atomic compare-and-set status change. Returns False if the record was not in an allowed state."""
        values: dict[str, Any] = {"status": to_status.value}
        now = _utcnow()
        if consumed:
            values["consumed_at"] = now
        else:
            values["decided_at"] = now
        if reason is not None:
            values["decision_reason"] = reason
        with self._sf() as s, s.begin():
            res = s.execute(
                update(ApprovalRecord)
                .where(ApprovalRecord.id == approval_id)
                .where(ApprovalRecord.status.in_([st.value for st in from_statuses]))
                .values(**values)
            )
            return res.rowcount == 1

    def open_for_thread(self, thread_id: str) -> list[ApprovalRequest]:
        with self._sf() as s:
            rows = s.scalars(
                select(ApprovalRecord)
                .where(ApprovalRecord.thread_id == thread_id)
                .where(ApprovalRecord.status.in_([ApprovalStatus.PENDING.value, ApprovalStatus.APPROVED.value]))
            ).all()
            return [self._to_model(r) for r in rows]


# --------------------------------------------------------------------------- drafts & outputs


class ReplyDraftRepository(_Repo):
    @staticmethod
    def _to_model(r: ReplyDraftRecord) -> ReplyDraft:
        return ReplyDraft(
            id=r.id,
            thread_id=r.thread_id,
            message_id=r.message_id,
            recipient=r.recipient,
            language=r.language,
            tone=r.tone,  # type: ignore[arg-type]
            text=r.text,
            version=r.version,
            status=r.status,  # type: ignore[arg-type]
            edit_explanation=r.edit_explanation,
            provider=r.provider,
            mock=r.mock,
            translation_status=r.translation_status,
            updated_at=aware(r.updated_at),
        )

    def create(self, draft: ReplyDraft) -> ReplyDraft:
        with self._sf() as s, s.begin():
            now = _utcnow()
            rec = ReplyDraftRecord(
                id=draft.id,
                thread_id=draft.thread_id,
                message_id=draft.message_id,
                recipient=draft.recipient,
                language=draft.language,
                tone=draft.tone.value,
                text=draft.text,
                version=draft.version,
                status=draft.status,
                edit_explanation=draft.edit_explanation,
                provider=draft.provider,
                mock=draft.mock,
                translation_status=draft.translation_status,
                created_at=now,
                updated_at=now,
            )
            s.add(rec)
            s.flush()
            return self._to_model(rec)

    def get(self, draft_id: str) -> ReplyDraft | None:
        with self._sf() as s:
            r = s.get(ReplyDraftRecord, draft_id)
            return self._to_model(r) if r else None

    def update(self, draft_id: str, **fields: Any) -> ReplyDraft:
        allowed = {"text", "tone", "language", "status", "edit_explanation", "provider", "mock", "translation_status"}
        with self._sf() as s, s.begin():
            r = s.get(ReplyDraftRecord, draft_id)
            if r is None:
                raise KeyError(draft_id)
            text_changed = "text" in fields and fields["text"] != r.text
            for k, v in fields.items():
                if k in allowed:
                    setattr(r, k, v.value if hasattr(v, "value") else v)
            if text_changed:
                r.version += 1
            r.updated_at = _utcnow()
            s.flush()
            return self._to_model(r)


class ReminderRepository(_Repo):
    @staticmethod
    def _to_model(r: ReminderRecord) -> SavedReminder:
        return SavedReminder(
            id=r.id,
            thread_id=r.thread_id,
            message_id=r.message_id,
            title=r.title,
            date=date.fromisoformat(r.date),
            time=r.time,
            speak_aloud=r.speak_aloud,
            approval_id=r.approval_id,
            created_at=aware(r.created_at),
        )

    def create(self, **fields: Any) -> SavedReminder:
        with self._sf() as s, s.begin():
            rec = ReminderRecord(id=new_id("reminder"), created_at=_utcnow(), **fields)
            s.add(rec)
            s.flush()
            return self._to_model(rec)

    def list(self) -> list[SavedReminder]:
        with self._sf() as s:
            rows = s.scalars(select(ReminderRecord).order_by(ReminderRecord.date, ReminderRecord.time)).all()
            return [self._to_model(r) for r in rows]

    def count(self) -> int:
        with self._sf() as s:
            return int(s.scalar(select(func.count(ReminderRecord.id))) or 0)


class OutboxRepository(_Repo):
    """Simulated sends, forwards and link-open requests. Nothing leaves the server."""

    def add_sent(self, **fields: Any) -> dict[str, Any]:
        with self._sf() as s, s.begin():
            rec = SimulatedSentMessageRecord(id=new_id("sent"), created_at=_utcnow(), **fields)
            s.add(rec)
            s.flush()
            return {"id": rec.id, "recipient": rec.recipient, "text": rec.text, "created_at": aware(rec.created_at).isoformat()}

    def add_forward(self, **fields: Any) -> dict[str, Any]:
        with self._sf() as s, s.begin():
            rec = ForwardRecord(id=new_id("fwd"), created_at=_utcnow(), **fields)
            s.add(rec)
            s.flush()
            return {"id": rec.id, "recipient_name": rec.recipient_name, "created_at": aware(rec.created_at).isoformat()}

    def add_forward_many(self, recipients: list[dict[str, Any]], **fields: Any) -> list[dict[str, Any]]:
        with self._sf() as s, s.begin():
            records = [
                ForwardRecord(id=new_id("fwd"), created_at=_utcnow(), **fields, **recipient)
                for recipient in recipients
            ]
            s.add_all(records)
            s.flush()
            return [
                {"id": rec.id, "recipient_name": rec.recipient_name, "created_at": aware(rec.created_at).isoformat()}
                for rec in records
            ]

    def add_url_open(self, **fields: Any) -> dict[str, Any]:
        with self._sf() as s, s.begin():
            rec = UrlOpenRecord(id=new_id("urlopen"), created_at=_utcnow(), **fields)
            s.add(rec)
            s.flush()
            return {"id": rec.id, "url": rec.url}

    def counts(self) -> dict[str, int]:
        with self._sf() as s:
            return {
                "sent": int(s.scalar(select(func.count(SimulatedSentMessageRecord.id))) or 0),
                "forwards": int(s.scalar(select(func.count(ForwardRecord.id))) or 0),
                "url_opens": int(s.scalar(select(func.count(UrlOpenRecord.id))) or 0),
            }


class UrlSafetyRepository(_Repo):
    def save(self, assessment: UrlSafetyAssessment, thread_id: str | None) -> None:
        with self._sf() as s, s.begin():
            s.add(
                UrlSafetyAssessmentRecord(
                    id=assessment.id,
                    message_id=assessment.message_id,
                    thread_id=thread_id,
                    url=assessment.url,
                    status=assessment.status.value,
                    provider=assessment.provider,
                    assessment=assessment.model_dump(mode="json"),
                    checked_at=assessment.checked_at,
                )
            )

    def get(self, assessment_id: str) -> UrlSafetyAssessment | None:
        with self._sf() as s:
            r = s.get(UrlSafetyAssessmentRecord, assessment_id)
            return UrlSafetyAssessment.model_validate(r.assessment) if r else None


class PrivacyRepository(_Repo):
    """Deletes user-generated data. Seeded messages and contacts are kept."""

    def clear_user_data(self) -> dict[str, int]:
        tables = [
            UrlOpenRecord,
            ForwardRecord,
            SimulatedSentMessageRecord,
            ReminderRecord,
            ReplyDraftRecord,
            ApprovalRecord,
            ToolExecutionRecord,
            ExecutionEventRecord,
            WorkflowExecutionRecord,
            MessageAnalysisRecord,
            UrlSafetyAssessmentRecord,
            ConversationTurnRecord,
            ConversationRecord,
        ]
        counts: dict[str, int] = {}
        with self._sf() as s, s.begin():
            for model in tables:
                res = s.execute(delete(model))
                counts[model.__tablename__] = res.rowcount or 0
            s.execute(update(MessageRecord).where(MessageRecord.id.in_(["MSG001", "MSG002"])).values(unread=True))
        return counts


class Repositories:
    """Aggregate passed to services and graph nodes."""

    def __init__(self, session_factory: sessionmaker[Session]):
        self.messages = MessageRepository(session_factory)
        self.contacts = ContactRepository(session_factory)
        self.conversations = ConversationRepository(session_factory)
        self.analyses = AnalysisRepository(session_factory)
        self.executions = ExecutionRepository(session_factory)
        self.tool_runs = ToolExecutionRepository(session_factory)
        self.approvals = ApprovalRepository(session_factory)
        self.replies = ReplyDraftRepository(session_factory)
        self.reminders = ReminderRepository(session_factory)
        self.outbox = OutboxRepository(session_factory)
        self.url_safety = UrlSafetyRepository(session_factory)
        self.privacy = PrivacyRepository(session_factory)
