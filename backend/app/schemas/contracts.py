"""Typed domain contracts shared by agents, tools, the graph and the API."""

from __future__ import annotations

import datetime as _dt
from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Date = _dt.date


class StrEnum(str, Enum):
    def __str__(self) -> str:  # pragma: no cover - cosmetic
        return self.value


class Category(StrEnum):
    BILL_DUE = "BILL_DUE"
    DEADLINE = "DEADLINE"
    BANK_NOTIFICATION = "BANK_NOTIFICATION"
    DELIVERY = "DELIVERY"
    PERSONAL = "PERSONAL"
    GENERAL = "GENERAL"


class Priority(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ActionType(StrEnum):
    MORE_DETAILS = "MORE_DETAILS"
    REPLY = "REPLY"
    SET_REMINDER = "SET_REMINDER"
    FORWARD = "FORWARD"
    ASK = "ASK"
    CHECK_LINK_SAFETY = "CHECK_LINK_SAFETY"


class InputChannel(StrEnum):
    TEXT = "text"
    VOICE_TRANSCRIPT = "voice_transcript"
    UI_ACTION = "ui_action"


class WorkflowStatus(StrEnum):
    RECEIVED = "RECEIVED"
    VALIDATING = "VALIDATING"
    ANALYZING = "ANALYZING"
    PLANNING = "PLANNING"
    AWAITING_USER_INPUT = "AWAITING_USER_INPUT"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    EXECUTING = "EXECUTING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class ApprovalStatus(StrEnum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    CONSUMED = "CONSUMED"
    SUPERSEDED = "SUPERSEDED"


class UrlSafetyStatus(StrEnum):
    SAFE_VERIFIED = "SAFE_VERIFIED"
    POTENTIALLY_UNSAFE = "POTENTIALLY_UNSAFE"
    UNVERIFIED = "UNVERIFIED"
    CHECK_FAILED = "CHECK_FAILED"


class Severity(StrEnum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Permission(StrEnum):
    READ_ONLY = "READ_ONLY"
    LOCAL_WRITE = "LOCAL_WRITE"
    EXTERNAL_SIDE_EFFECT = "EXTERNAL_SIDE_EFFECT"


class Tone(StrEnum):
    POLITE = "polite"
    PROFESSIONAL = "professional"
    FRIENDLY = "friendly"
    CASUAL = "casual"
    SHORT = "short"


Language = Literal["en", "ta", "hi", "te", "kn", "ml", "hinglish", "tanglish"]
SUPPORTED_LANGUAGES: tuple[str, ...] = ("en", "ta", "hi", "te", "kn", "ml", "hinglish", "tanglish")

WorkflowName = Literal[
    "understand",
    "language",
    "action",
    "turn",
    "reply_draft",
    "reply_edit",
    "reply_send",
    "reminder_draft",
    "reminder_create",
    "forward_draft",
    "forward_create",
    "url_safety",
    "open_link",
]


class Contract(BaseModel):
    model_config = ConfigDict(use_enum_values=False, populate_by_name=True)


# --------------------------------------------------------------------------- messages


class Message(Contract):
    id: str
    sender: str
    initials: str
    content: str
    timestamp_label: str
    source: Literal["Google Messages", "WhatsApp"]
    category: Category
    priority: Priority
    unread: bool = True
    avatar_color: str = "#6750A4"


class ExtractedEntity(Contract):
    type: Literal["amount", "date_phrase", "deadline_phrase", "relative_date", "time_window", "url", "person"]
    value: str
    evidence: str = Field(description="Exact snippet from the original message")
    normalized: str | None = None
    certainty: Literal["explicit", "inferred", "unknown"] = "explicit"
    note: str | None = None


class UnderstandingItem(Contract):
    label: str
    value: str


class ScamCategory(StrEnum):
    NO_OBVIOUS_THREAT = "NO_OBVIOUS_THREAT"
    SUSPICIOUS = "SUSPICIOUS"
    POTENTIAL_SCAM = "POTENTIAL_SCAM"
    MALICIOUS_LINK = "MALICIOUS_LINK"
    UNABLE_TO_VERIFY = "UNABLE_TO_VERIFY"


class ContextSecurityFinding(Contract):
    risk: Literal["NO_OBVIOUS_THREAT", "SUSPICIOUS", "POTENTIAL_SCAM", "UNKNOWN"]
    evidence: str = Field(default="", max_length=300)


class MessageSecurityAssessment(Contract):
    category: ScamCategory
    title: str
    reasons: list[str] = Field(default_factory=list)
    precautions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    links: list[UrlSafetyAssessment] = Field(default_factory=list)
    contextual_status: str = "not_requested"
    contextual_finding: ContextSecurityFinding | None = None


class MessageAnalysis(Contract):
    message_id: str
    category: Category
    intent: str
    priority: Priority
    needs_action: bool
    needs_action_reason: str
    summary: str
    entities: list[ExtractedEntity] = Field(default_factory=list)
    urls: list[str] = Field(default_factory=list)
    unknowns: list[str] = Field(default_factory=list)
    understanding: list[UnderstandingItem] = Field(default_factory=list)
    details: list[str] = Field(default_factory=list)
    caution: str | None = None
    analyzed_by: str = "MessageUnderstandingAgent (deterministic rules)"
    security: MessageSecurityAssessment | None = None


class GeneratedText(Contract):
    text: str
    language: str
    requested_language: str
    translation_status: Literal["ok", "not_available_in_mock", "unsupported_language", "fallback", "validation_warning"] = "ok"
    provider: str
    model: str | None = None
    mock: bool = True
    notes: list[str] = Field(default_factory=list)


class ActionSuggestion(Contract):
    action_type: ActionType
    number: int | None = None
    label: str
    description: str
    enabled: bool = True
    disabled_reason: str | None = None
    primary: bool = False
    requires_approval: bool = False


class ActionResolution(Contract):
    action_type: ActionType | None = None
    matched_by: Literal["ui", "number", "keyword", "none"] = "none"
    confidence: float = 0.0
    clarification: str | None = None
    recipient_hint: str | None = None


# --------------------------------------------------------------------------- agents


class AgentRequest(Contract):
    agent: str
    workflow: str
    thread_id: str
    execution_id: str
    message_id: str | None = None
    language: str = "en"
    user_input: str | None = None
    input_channel: InputChannel = InputChannel.UI_ACTION


class AgentResult(Contract):
    agent: str
    status: Literal["success", "needs_clarification", "blocked", "failed"]
    summary: str
    output_type: str
    provider: str = "deterministic"
    mock: bool = False


# --------------------------------------------------------------------------- tools


class ToolRequest(Contract):
    tool_name: str
    arguments: dict[str, Any]
    thread_id: str
    execution_id: str
    caller: str
    approval_id: str | None = None


class ToolResult(Contract):
    tool_name: str
    status: Literal["success", "failed", "denied", "timeout"]
    output: dict[str, Any] | None = None
    error: str | None = None
    permission: Permission
    requires_approval: bool
    approval_id: str | None = None
    provider: str
    mock: bool
    duration_ms: int = 0
    record_id: str | None = None


# --------------------------------------------------------------------------- approvals


class ApprovalRequest(Contract):
    id: str
    thread_id: str
    execution_id: str
    action_type: str
    tool_name: str
    payload: dict[str, Any]
    payload_hash: str
    status: ApprovalStatus
    summary: str
    simulated: bool = True
    created_at: datetime
    expires_at: datetime
    decided_at: datetime | None = None
    decision_reason: str | None = None


# --------------------------------------------------------------------------- drafts


class ReminderDraft(Contract):
    message_id: str
    title: str
    date: Date | None = None
    time: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    due_phrase: str | None = None
    due_date: Date | None = None
    suggested_label: str | None = None
    speak_aloud: bool = True
    evidence: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    ambiguities: list[str] = Field(default_factory=list)
    needs_clarification: bool = False
    clarification_question: str | None = None
    validation_errors: list[str] = Field(default_factory=list)
    revision_note: str | None = None


class SavedReminder(Contract):
    id: str
    thread_id: str
    message_id: str
    title: str
    date: Date
    time: str
    speak_aloud: bool
    status: Literal["saved"] = "saved"
    approval_id: str
    created_at: datetime
    note: str = "Saved in the Sandesh Saathi database only. No phone/OS notification is scheduled."


class ReplyDraft(Contract):
    id: str
    thread_id: str
    message_id: str
    recipient: str
    language: str
    tone: Tone
    text: str
    version: int = 1
    status: Literal["draft", "pending_approval", "sent_simulated"] = "draft"
    edit_explanation: str | None = None
    provider: str
    mock: bool
    translation_status: str = "ok"
    updated_at: datetime | None = None


class Contact(Contract):
    id: str
    name: str
    initials: str


class ForwardDraft(Contract):
    message_id: str
    recipient_id: str | None = None
    recipient_name: str | None = None
    preview_text: str
    note: str | None = None
    simulated: bool = True
    available_contacts: list[Contact] = Field(default_factory=list)


# --------------------------------------------------------------------------- conversation


class ConversationTurn(Contract):
    id: str
    thread_id: str
    role: Literal["user", "assistant"]
    content: str
    language: str
    input_channel: InputChannel | None = None
    intent: str | None = None
    execution_id: str | None = None
    created_at: datetime


class ConversationInfo(Contract):
    thread_id: str
    message_id: str
    language: str
    status: str
    active_reply_draft_id: str | None = None
    reminder_draft: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime


# --------------------------------------------------------------------------- url safety


class UrlIndicator(Contract):
    code: str
    severity: Severity
    description: str


class ParsedUrl(Contract):
    original: str
    normalized: str | None = None
    scheme: str | None = None
    hostname: str | None = None
    registered_domain: str | None = None
    path: str | None = None
    valid: bool = True
    error: str | None = None


class ReputationVerdict(Contract):
    verdict: Literal["THREAT_FOUND", "NO_THREAT_FOUND", "VERIFIED_SAFE", "UNKNOWN"]
    provider: str
    mock: bool
    threat_types: list[str] = Field(default_factory=list)
    checked_at: datetime
    limitations: list[str] = Field(default_factory=list)
    cached: bool = False


class UrlSafetyAssessment(Contract):
    id: str
    message_id: str | None = None
    url: str
    normalized_url: str | None = None
    hostname: str | None = None
    status: UrlSafetyStatus
    provider: str
    provider_mock: bool
    provider_verdict: str | None = None
    checked_at: datetime
    indicators: list[UrlIndicator] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    recommendation: str


# --------------------------------------------------------------------------- guardrails


class GuardrailFinding(Contract):
    code: str
    severity: Severity
    reason: str
    action: Literal["allow", "warn", "mask", "block", "treat_as_data", "require_approval"]
    source: Literal["message", "user_input", "output", "tool", "url"]
    evidence: str | None = None


class GuardrailDecision(Contract):
    allowed: bool
    findings: list[GuardrailFinding] = Field(default_factory=list)
    sanitized_text: str | None = None
    user_warning: str | None = None


# --------------------------------------------------------------------------- execution


class WorkflowExecutionEvent(Contract):
    execution_id: str
    thread_id: str
    sequence: int
    event_type: str
    agent: str | None = None
    node: str | None = None
    workflow: str
    status: str
    summary: str
    timestamp: datetime
    data: dict[str, Any] | None = None


class ToolOutcome(Contract):
    tool_name: str
    status: str
    simulated: bool
    summary: str
    data: dict[str, Any] = Field(default_factory=dict)
