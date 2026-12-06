"""SQLAlchemy 2.x ORM models. SQLite locally; portable to PostgreSQL (JSON columns, string ids)."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class MessageRecord(Base):
    __tablename__ = "messages"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    sender: Mapped[str] = mapped_column(String(120))
    initials: Mapped[str] = mapped_column(String(4))
    content: Mapped[str] = mapped_column(Text)
    timestamp_label: Mapped[str] = mapped_column(String(40))
    source: Mapped[str] = mapped_column(String(40))
    category: Mapped[str] = mapped_column(String(40))
    priority: Mapped[str] = mapped_column(String(10))
    unread: Mapped[bool] = mapped_column(Boolean, default=True)
    avatar_color: Mapped[str] = mapped_column(String(16), default="#6750A4")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class ContactRecord(Base):
    __tablename__ = "contacts"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    initials: Mapped[str] = mapped_column(String(4))


class ConversationRecord(Base):
    __tablename__ = "conversations"
    thread_id: Mapped[str] = mapped_column(String(48), primary_key=True)
    message_id: Mapped[str] = mapped_column(ForeignKey("messages.id"))
    language: Mapped[str] = mapped_column(String(16), default="en")
    status: Mapped[str] = mapped_column(String(32), default="RECEIVED")
    active_reply_draft_id: Mapped[str | None] = mapped_column(String(48), nullable=True)
    reminder_draft: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)


class ConversationTurnRecord(Base):
    __tablename__ = "conversation_turns"
    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    thread_id: Mapped[str] = mapped_column(ForeignKey("conversations.thread_id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(16))
    content: Mapped[str] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(16))
    input_channel: Mapped[str | None] = mapped_column(String(24), nullable=True)
    intent: Mapped[str | None] = mapped_column(String(40), nullable=True)
    execution_id: Mapped[str | None] = mapped_column(String(48), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class MessageAnalysisRecord(Base):
    __tablename__ = "message_analyses"
    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    message_id: Mapped[str] = mapped_column(ForeignKey("messages.id"), index=True)
    thread_id: Mapped[str | None] = mapped_column(String(48), nullable=True, index=True)
    execution_id: Mapped[str | None] = mapped_column(String(48), nullable=True)
    analysis: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class WorkflowExecutionRecord(Base):
    __tablename__ = "workflow_executions"
    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    thread_id: Mapped[str] = mapped_column(String(48), index=True)
    workflow: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(32))
    request: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    result_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ExecutionEventRecord(Base):
    __tablename__ = "execution_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    execution_id: Mapped[str] = mapped_column(String(48), index=True)
    thread_id: Mapped[str] = mapped_column(String(48), index=True)
    sequence: Mapped[int] = mapped_column(Integer)
    event_type: Mapped[str] = mapped_column(String(40))
    agent: Mapped[str | None] = mapped_column(String(60), nullable=True)
    node: Mapped[str | None] = mapped_column(String(60), nullable=True)
    workflow: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(24))
    summary: Mapped[str] = mapped_column(Text)
    data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    __table_args__ = (Index("ix_events_exec_seq", "execution_id", "sequence", unique=True),)


class ToolExecutionRecord(Base):
    __tablename__ = "tool_executions"
    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    execution_id: Mapped[str] = mapped_column(String(48), index=True)
    thread_id: Mapped[str] = mapped_column(String(48), index=True)
    tool_name: Mapped[str] = mapped_column(String(60))
    caller: Mapped[str] = mapped_column(String(60))
    permission: Mapped[str] = mapped_column(String(32))
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=False)
    approval_id: Mapped[str | None] = mapped_column(String(48), nullable=True)
    status: Mapped[str] = mapped_column(String(16))
    arguments: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    output: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    provider: Mapped[str] = mapped_column(String(60))
    mock: Mapped[bool] = mapped_column(Boolean, default=True)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class ApprovalRecord(Base):
    __tablename__ = "approvals"
    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    thread_id: Mapped[str] = mapped_column(String(48), index=True)
    execution_id: Mapped[str] = mapped_column(String(48), index=True)
    action_type: Mapped[str] = mapped_column(String(40))
    tool_name: Mapped[str] = mapped_column(String(60))
    payload: Mapped[dict] = mapped_column(JSON)
    payload_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), index=True)
    summary: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decision_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class ReplyDraftRecord(Base):
    __tablename__ = "reply_drafts"
    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    thread_id: Mapped[str] = mapped_column(String(48), index=True)
    message_id: Mapped[str] = mapped_column(String(32))
    recipient: Mapped[str] = mapped_column(String(120))
    language: Mapped[str] = mapped_column(String(16))
    tone: Mapped[str] = mapped_column(String(16))
    text: Mapped[str] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(24), default="draft")
    edit_explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    provider: Mapped[str] = mapped_column(String(60))
    mock: Mapped[bool] = mapped_column(Boolean, default=True)
    translation_status: Mapped[str] = mapped_column(String(32), default="ok")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)


class ReminderRecord(Base):
    __tablename__ = "reminders"
    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    thread_id: Mapped[str] = mapped_column(String(48), index=True)
    message_id: Mapped[str] = mapped_column(String(32))
    title: Mapped[str] = mapped_column(String(160))
    date: Mapped[str] = mapped_column(String(10))
    time: Mapped[str] = mapped_column(String(5))
    speak_aloud: Mapped[bool] = mapped_column(Boolean, default=True)
    evidence: Mapped[list | None] = mapped_column(JSON, nullable=True)
    approval_id: Mapped[str] = mapped_column(String(48), unique=True)
    status: Mapped[str] = mapped_column(String(16), default="saved")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class SimulatedSentMessageRecord(Base):
    __tablename__ = "simulated_sent_messages"
    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    thread_id: Mapped[str] = mapped_column(String(48), index=True)
    message_id: Mapped[str] = mapped_column(String(32))
    draft_id: Mapped[str] = mapped_column(String(48))
    recipient: Mapped[str] = mapped_column(String(120))
    text: Mapped[str] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(16))
    approval_id: Mapped[str] = mapped_column(String(48), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class ForwardRecord(Base):
    __tablename__ = "simulated_forwards"
    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    thread_id: Mapped[str] = mapped_column(String(48), index=True)
    message_id: Mapped[str] = mapped_column(String(32))
    recipient_id: Mapped[str] = mapped_column(String(32))
    recipient_name: Mapped[str] = mapped_column(String(80))
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    approval_id: Mapped[str] = mapped_column(String(48))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class UrlSafetyAssessmentRecord(Base):
    __tablename__ = "url_safety_assessments"
    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    message_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    thread_id: Mapped[str | None] = mapped_column(String(48), nullable=True)
    url: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(24))
    provider: Mapped[str] = mapped_column(String(60))
    assessment: Mapped[dict] = mapped_column(JSON)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class UrlOpenRecord(Base):
    __tablename__ = "url_open_requests"
    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    thread_id: Mapped[str] = mapped_column(String(48), index=True)
    message_id: Mapped[str] = mapped_column(String(32))
    url: Mapped[str] = mapped_column(Text)
    assessment_status: Mapped[str] = mapped_column(String(24))
    approval_id: Mapped[str] = mapped_column(String(48), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
