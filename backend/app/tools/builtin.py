"""The 14 registered tools. Each tool has typed input/output, a permission class, an approval
flag, timeout behaviour (via the registry) and a provider/mock indicator."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date as Date
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.core.clock import Clock
from app.core.errors import NotFoundError, ValidationFailedError
from app.providers.llm.base import LLMProvider, LLMRequest, LLMTask
from app.repositories import Repositories
from app.schemas.contracts import (
    ConversationTurn,
    GuardrailDecision,
    GuardrailFinding,
    Message,
    ParsedUrl,
    Permission,
    SavedReminder,
    UrlSafetyAssessment,
)
from app.services import policy
from app.services.approvals import ApprovalService
from app.services.events import EventRecorder
from app.services.url_safety import UrlSafetyService, extract_urls, heuristic_indicators, parse_url
from app.tools.registry import ToolContext, ToolRegistry, ToolSpec

SIDE_EFFECT_TOOLS = ("simulated_send", "reminder_creation", "forwarding", "open_external_url")


# --------------------------------------------------------------------------- schemas
class MessageLookupIn(BaseModel):
    message_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,40}$")


class MessageLookupOut(BaseModel):
    message: Message


class HistoryIn(BaseModel):
    thread_id: str
    limit: int = Field(default=20, ge=1, le=100)


class HistoryOut(BaseModel):
    turns: list[ConversationTurn]


class GenerationIn(BaseModel):
    task: LLMTask
    language: str
    content_key: str | None = None
    baseline_text: str | None = Field(default=None, max_length=8000)
    source_text: str | None = Field(default=None, max_length=4000)
    untrusted_message: str | None = Field(default=None, max_length=4000)
    instruction: str | None = Field(default=None, max_length=1000)
    tone: str | None = None
    format_values: dict[str, str] = Field(default_factory=dict)
    context: dict[str, Any] = Field(default_factory=dict)


class GenerationOut(BaseModel):
    text: str
    language: str
    requested_language: str
    translation_status: str
    provider: str
    model: str | None = None
    mock: bool
    notes: list[str] = Field(default_factory=list)
    applied_operation: str | None = None


class ReplyGenerationIn(BaseModel):
    message_id: str
    message_text: str = Field(max_length=4000)
    language: str
    tone: str
    baseline_text: str = Field(max_length=2000)


class ReplyEditIn(BaseModel):
    message_id: str
    current_text: str = Field(max_length=2000)
    current_language: str
    target_language: str
    tone: str
    operation: Literal["tone", "translate", "shorten", "remove_last_sentence", "rewrite", "unknown"]
    instruction: str = Field(max_length=500)


class SendIn(BaseModel):
    draft_id: str
    message_id: str
    recipient: str = Field(max_length=120)
    text: str = Field(min_length=1, max_length=1000)
    language: str


class SendOut(BaseModel):
    sent_id: str
    recipient: str
    text: str
    status: Literal["sent_simulated"] = "sent_simulated"
    simulated: bool = True
    created_at: str
    note: str = "Simulated: the reply was stored in the local outbox. No real message was delivered."


class ReminderIn(BaseModel):
    message_id: str
    title: str = Field(min_length=1, max_length=120)
    date: Date
    time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    speak_aloud: bool = True
    evidence: list[str] = Field(default_factory=list)


class ForwardRecipient(BaseModel):
    recipient_id: str
    recipient_name: str


class ForwardIn(BaseModel):
    message_id: str
    recipient_id: str | None = None
    recipient_name: str | None = None
    recipients: list[ForwardRecipient] = Field(default_factory=list)
    note: str | None = Field(default=None, max_length=8000)


class ForwardOut(BaseModel):
    forward_id: str
    recipient_name: str
    forward_ids: list[str] = Field(default_factory=list)
    recipient_names: list[str] = Field(default_factory=list)
    simulated: bool = True
    created_at: str
    note: str = "Simulated: the forward was recorded locally. No real message was delivered."


class OpenUrlIn(BaseModel):
    message_id: str
    url: str = Field(max_length=2048)
    assessment_id: str
    assessment_status: str


class OpenUrlOut(BaseModel):
    record_id: str
    url: str
    opened_by_server: bool = False
    note: str = "The server never opens links. Your browser may open it in a new, isolated tab."


class TextIn(BaseModel):
    text: str = Field(max_length=8000)
    source: Literal["message", "user_input", "output", "tool", "url"] = "message"


class UrlExtractionOut(BaseModel):
    urls: list[str]
    parsed: list[ParsedUrl]


class UrlReputationIn(BaseModel):
    url: str = Field(max_length=8000)
    message_id: str | None = None
    check_reputation: bool = True


class FindingsOut(BaseModel):
    findings: list[GuardrailFinding]


class SensitiveOut(BaseModel):
    findings: list[GuardrailFinding]
    masked_text: str


class SafetyValidationIn(BaseModel):
    text: str = Field(max_length=8000)
    source_text: str = Field(default="", max_length=8000)
    url_status: str | None = None
    allow_sent_claims: bool = False


# --------------------------------------------------------------------------- deps
@dataclass
class ToolDeps:
    repos: Repositories
    llm: LLMProvider
    url_service: UrlSafetyService
    clock: Clock
    llm_timeout_seconds: float


def _generation_out(resp, requested: str) -> GenerationOut:
    return GenerationOut(
        text=resp.text,
        language=resp.language,
        requested_language=requested,
        translation_status=resp.translation_status,
        provider=resp.provider,
        model=resp.model,
        mock=resp.mock,
        notes=resp.notes,
        applied_operation=resp.applied_operation,
    )


def build_tools(deps: ToolDeps) -> list[ToolSpec]:
    repos, llm, url_service = deps.repos, deps.llm, deps.url_service
    llm_provider = lambda: (llm.name, llm.mock)  # noqa: E731
    url_provider = lambda: (getattr(url_service.provider, "name", "unknown"), bool(getattr(url_service.provider, "mock", True)))  # noqa: E731
    llm_timeout = deps.llm_timeout_seconds + 5

    # -- read-only data tools
    def message_lookup(args: MessageLookupIn, ctx: ToolContext) -> MessageLookupOut:
        msg = repos.messages.get(args.message_id)
        if msg is None:
            raise NotFoundError(f"Message {args.message_id} not found", code="MESSAGE_NOT_FOUND")
        return MessageLookupOut(message=msg)

    def conversation_history(args: HistoryIn, ctx: ToolContext) -> HistoryOut:
        if args.thread_id != ctx.thread_id:
            raise ValidationFailedError("History can only be read for the current conversation")
        return HistoryOut(turns=repos.conversations.list_turns(args.thread_id, args.limit))

    # -- language / generation tools
    def translation(args: GenerationIn, ctx: ToolContext) -> GenerationOut:
        resp = llm.generate(LLMRequest(**args.model_dump()))
        return _generation_out(resp, args.language)

    def reply_generation(args: ReplyGenerationIn, ctx: ToolContext) -> GenerationOut:
        resp = llm.generate(
            LLMRequest(
                task=LLMTask.DRAFT_REPLY,
                language=args.language,
                content_key=f"reply:{args.message_id}:{args.tone}",
                baseline_text=args.baseline_text,
                untrusted_message=args.message_text,
                tone=args.tone,
                context={"message_id": args.message_id},
            )
        )
        return _generation_out(resp, args.language)

    def reply_editing(args: ReplyEditIn, ctx: ToolContext) -> GenerationOut:
        resp = llm.generate(
            LLMRequest(
                task=LLMTask.EDIT_REPLY,
                language=args.target_language,
                source_text=args.current_text,
                instruction=args.instruction,
                tone=args.tone,
                context={"operation": args.operation, "message_id": args.message_id, "current_language": args.current_language},
            )
        )
        return _generation_out(resp, args.target_language)

    # -- protected side-effect tools (approval enforced by the registry)
    def simulated_send(args: SendIn, ctx: ToolContext) -> SendOut:
        draft = repos.replies.get(args.draft_id)
        if draft is None or draft.thread_id != ctx.thread_id:
            raise NotFoundError("Reply draft not found for this conversation")
        record = repos.outbox.add_sent(
            thread_id=ctx.thread_id, message_id=args.message_id, draft_id=args.draft_id, recipient=args.recipient,
            text=args.text, language=args.language, approval_id=ctx.approval_id,
        )
        repos.replies.update(args.draft_id, status="sent_simulated")
        return SendOut(sent_id=record["id"], recipient=args.recipient, text=args.text, created_at=record["created_at"])

    def reminder_creation(args: ReminderIn, ctx: ToolContext) -> SavedReminder:
        return repos.reminders.create(
            thread_id=ctx.thread_id, message_id=args.message_id, title=args.title, date=args.date.isoformat(),
            time=args.time, speak_aloud=args.speak_aloud, evidence=args.evidence, approval_id=ctx.approval_id,
        )

    def forwarding(args: ForwardIn, ctx: ToolContext) -> ForwardOut:
        recipients = args.recipients
        if not recipients and args.recipient_id and args.recipient_name:
            recipients = [ForwardRecipient(recipient_id=args.recipient_id, recipient_name=args.recipient_name)]
        if not recipients:
            raise ValidationFailedError("Choose at least one known contact")
        for recipient in recipients:
            contact = repos.contacts.get(recipient.recipient_id)
            if contact is None or contact.name != recipient.recipient_name:
                raise ValidationFailedError("Recipient is not a known contact")
        records = repos.outbox.add_forward_many(
            [{"recipient_id": recipient.recipient_id, "recipient_name": recipient.recipient_name}
             for recipient in recipients],
            thread_id=ctx.thread_id, message_id=args.message_id, note=args.note, approval_id=ctx.approval_id,
        )
        names = [record["recipient_name"] for record in records]
        return ForwardOut(
            forward_id=records[0]["id"], recipient_name=", ".join(names),
            forward_ids=[record["id"] for record in records], recipient_names=names,
            created_at=records[0]["created_at"],
        )

    def open_external_url(args: OpenUrlIn, ctx: ToolContext) -> OpenUrlOut:
        if args.assessment_status == "POTENTIALLY_UNSAFE":
            raise ValidationFailedError("Opening a potentially unsafe link is blocked")
        record = repos.outbox.add_url_open(
            thread_id=ctx.thread_id, message_id=args.message_id, url=args.url,
            assessment_status=args.assessment_status, approval_id=ctx.approval_id,
        )
        return OpenUrlOut(record_id=record["id"], url=args.url)

    # -- URL tools
    def url_extraction(args: TextIn, ctx: ToolContext) -> UrlExtractionOut:
        urls = extract_urls(args.text)
        return UrlExtractionOut(urls=urls, parsed=[parse_url(u) for u in urls])

    def url_reputation(args: UrlReputationIn, ctx: ToolContext) -> UrlSafetyAssessment:
        parsed = parse_url(args.url)
        indicators = heuristic_indicators(args.url, parsed)
        verdict, error = (None, parsed.error or "Invalid URL")
        if parsed.valid and parsed.normalized:
            if args.check_reputation:
                verdict, error = url_service.lookup(parsed.normalized, parsed.hostname)
            else:
                error = "Only the first five links receive reputation lookups per request; this link is locally assessed but unverified"
        return url_service.combine(url=args.url, parsed=parsed, indicators=indicators, verdict=verdict, error=error,
                                   message_id=args.message_id)

    # -- guardrail tools
    def suspicious_pattern_detection(args: TextIn, ctx: ToolContext) -> FindingsOut:
        return FindingsOut(findings=policy.detect_suspicious_patterns(args.text, source=args.source))

    def sensitive_data_detection(args: TextIn, ctx: ToolContext) -> SensitiveOut:
        findings, masked = policy.detect_sensitive_data(args.text, source=args.source)
        return SensitiveOut(findings=findings, masked_text=masked)

    def safety_validation(args: SafetyValidationIn, ctx: ToolContext) -> GuardrailDecision:
        return policy.validate_output(args.text, source_text=args.source_text, url_status=args.url_status,
                                      allow_sent_claims=args.allow_sent_claims)

    internal = lambda: ("internal", False)  # noqa: E731
    return [
        ToolSpec("message_lookup", "Fetch a canonical message by id", MessageLookupIn, MessageLookupOut,
                 Permission.READ_ONLY, False, message_lookup, internal),
        ToolSpec("conversation_history", "Read turns of the current conversation", HistoryIn, HistoryOut,
                 Permission.READ_ONLY, False, conversation_history, internal),
        ToolSpec("translation", "Generate or translate explanations and assistant phrases", GenerationIn, GenerationOut,
                 Permission.READ_ONLY, False, translation, llm_provider, llm_timeout),
        ToolSpec("reply_generation", "Draft a reply in a language and tone", ReplyGenerationIn, GenerationOut,
                 Permission.READ_ONLY, False, reply_generation, llm_provider, llm_timeout),
        ToolSpec("reply_editing", "Revise a reply draft from an instruction", ReplyEditIn, GenerationOut,
                 Permission.READ_ONLY, False, reply_editing, llm_provider, llm_timeout),
        ToolSpec("simulated_send", "Store an approved reply in the simulated outbox", SendIn, SendOut,
                 Permission.EXTERNAL_SIDE_EFFECT, True, simulated_send, lambda: ("local-outbox", True),
                 allowed_callers=frozenset({"ApprovalExecutor"})),
        ToolSpec("reminder_creation", "Save an approved reminder in the local database", ReminderIn, SavedReminder,
                 Permission.LOCAL_WRITE, True, reminder_creation, lambda: ("local-database", False),
                 allowed_callers=frozenset({"ApprovalExecutor"})),
        ToolSpec("forwarding", "Record an approved simulated forward to a contact", ForwardIn, ForwardOut,
                 Permission.EXTERNAL_SIDE_EFFECT, True, forwarding, lambda: ("local-outbox", True),
                 allowed_callers=frozenset({"ApprovalExecutor"})),
        ToolSpec("open_external_url", "Record an approved request to open a link (never fetched by the server)", OpenUrlIn,
                 OpenUrlOut, Permission.EXTERNAL_SIDE_EFFECT, True, open_external_url, lambda: ("browser-handoff", True),
                 allowed_callers=frozenset({"ApprovalExecutor"})),
        ToolSpec("url_extraction", "Extract and safely parse URLs from text", TextIn, UrlExtractionOut,
                 Permission.READ_ONLY, False, url_extraction, internal),
        ToolSpec("url_reputation", "Heuristics plus reputation-provider lookup for a URL", UrlReputationIn,
                 UrlSafetyAssessment, Permission.READ_ONLY, False, url_reputation, url_provider),
        ToolSpec("suspicious_pattern_detection", "Detect prompt injection, credential requests and scam patterns", TextIn,
                 FindingsOut, Permission.READ_ONLY, False, suspicious_pattern_detection, internal),
        ToolSpec("sensitive_data_detection", "Detect and mask OTPs, PINs, passwords, card numbers and tokens", TextIn,
                 SensitiveOut, Permission.READ_ONLY, False, sensitive_data_detection, internal),
        ToolSpec("safety_validation", "Validate generated output for unsupported claims and leakage", SafetyValidationIn,
                 GuardrailDecision, Permission.READ_ONLY, False, safety_validation, internal),
    ]


def build_tool_registry(deps: ToolDeps, events: EventRecorder, approvals: ApprovalService, default_timeout: float) -> ToolRegistry:
    registry = ToolRegistry(deps.repos, events, approvals, default_timeout)
    for spec in build_tools(deps):
        registry.register(spec)
    return registry
