"""Versioned REST API (/api/v1). Thin layer: validation here, all agent logic runs in the LangGraph workflow."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, ConfigDict

from app.api.schemas import (
    ActionRequest,
    AnalyzeRequest,
    CreateConversationRequest,
    DecisionRequest,
    ForwardCreateRequest,
    ForwardDraftRequest,
    LanguageRequest,
    OpenLinkRequest,
    ReminderCreateRequest,
    ReplyDraftRequest,
    ReplyEditRequest,
    TurnRequest,
    UrlCheckRequest,
)
from app.core.errors import NotFoundError, ValidationFailedError
from app.schemas.contracts import (
    SUPPORTED_LANGUAGES,
    ApprovalRequest,
    Contact,
    ConversationInfo,
    ConversationTurn,
    Message,
    SavedReminder,
    UrlSafetyAssessment,
    WorkflowExecutionEvent,
)
from app.services.container import Container

router = APIRouter(prefix="/api/v1")

LANGUAGES = [
    {"code": "en", "name": "English", "native": "English", "speech_locale": "en-IN"},
    {"code": "ta", "name": "Tamil", "native": "தமிழ்", "speech_locale": "ta-IN"},
    {"code": "hi", "name": "Hindi", "native": "हिन्दी", "speech_locale": "hi-IN"},
    {"code": "te", "name": "Telugu", "native": "తెలుగు", "speech_locale": "te-IN"},
    {"code": "kn", "name": "Kannada", "native": "ಕನ್ನಡ", "speech_locale": "kn-IN"},
    {"code": "ml", "name": "Malayalam", "native": "മലയാളം", "speech_locale": "ml-IN"},
    {"code": "hinglish", "name": "Hinglish", "native": "Hinglish", "speech_locale": "hi-IN"},
    {"code": "tanglish", "name": "Tanglish", "native": "Tanglish", "speech_locale": "ta-IN"},
]
assert [lang["code"] for lang in LANGUAGES] == list(SUPPORTED_LANGUAGES)


class WorkflowResponse(BaseModel):
    """Result of one workflow execution. Optional sections are present when the workflow produced them."""

    model_config = ConfigDict(extra="allow")

    thread_id: str
    execution_id: str
    workflow: str
    status: str
    language: str | None = None
    next_screen: str | None = None
    assistant: dict[str, Any] | None = None
    approval: dict[str, Any] | None = None
    result: dict[str, Any] | None = None
    events: list[dict[str, Any]] = []
    providers: dict[str, Any] = {}


def get_container(request: Request) -> Container:
    return request.app.state.container


def _message_or_404(c: Container, message_id: str) -> Message:
    message = c.repos.messages.get(message_id)
    if message is None:
        raise NotFoundError("Message not found", code="MESSAGE_NOT_FOUND")
    return message


def _conversation_or_404(c: Container, thread_id: str) -> ConversationInfo:
    conv = c.repos.conversations.get(thread_id)
    if conv is None:
        raise NotFoundError("Conversation not found", code="THREAD_NOT_FOUND")
    return conv


def _thread_for_message(c: Container, message_id: str, thread_id: str | None, language: str = "en") -> str:
    _message_or_404(c, message_id)
    if thread_id:
        conv = _conversation_or_404(c, thread_id)
        if conv.message_id != message_id:
            raise ValidationFailedError("This conversation belongs to a different message", code="THREAD_MESSAGE_MISMATCH")
        return thread_id
    return c.repos.conversations.create(message_id, language).thread_id


# ------------------------------------------------------------------ health & configuration
@router.get("/health", tags=["system"])
def health(c: Container = Depends(get_container)) -> dict[str, Any]:
    return {"status": "ok", "version": c.settings.app_version, "environment": c.settings.environment,
            "messages_seeded": c.repos.messages.count()}


@router.get("/config/capabilities", tags=["system"])
def capabilities(c: Container = Depends(get_container)) -> dict[str, Any]:
    return {
        "app": {"name": c.settings.app_name, "version": c.settings.app_version},
        "languages": LANGUAGES,
        "providers": c.providers,
        "demo_now": c.demo_clock.now().isoformat(),
        "approval_ttl_seconds": c.settings.approval_ttl_seconds,
        "voice": {"speech_synthesis": "browser", "speech_recognition": "browser (where supported)",
                  "server_audio_processing": False},
        "simulated_side_effects": {
            "reply_send": "Stored in a local outbox; nothing is delivered.",
            "forward": "Stored in a local outbox; nothing is delivered.",
            "reminder": "Saved in the Sandesh Saathi database; no phone alarm.",
            "open_link": "Recorded; your browser opens the link after approval. The server never fetches it.",
        },
        "tools": c.registry.describe(),
        "limits": {"max_request_bytes": c.settings.max_request_bytes,
                   "rate_limit_per_minute": c.settings.rate_limit_per_minute},
    }


# ------------------------------------------------------------------ messages
@router.get("/messages", response_model=list[Message], tags=["messages"])
def list_messages(c: Container = Depends(get_container)) -> list[Message]:
    return c.repos.messages.list()


@router.get("/messages/{message_id}", response_model=Message, tags=["messages"])
def get_message(message_id: str, c: Container = Depends(get_container)) -> Message:
    return _message_or_404(c, message_id)


@router.post("/messages/{message_id}/analyze", response_model=WorkflowResponse, tags=["messages"])
def analyze_message(message_id: str, body: AnalyzeRequest | None = None,
                    c: Container = Depends(get_container)) -> dict[str, Any]:
    body = body or AnalyzeRequest()
    thread_id = _thread_for_message(c, message_id, body.thread_id, body.language)
    return c.graph.run("understand", thread_id, {"language": body.language})


@router.post("/messages/{message_id}/url-safety-check", response_model=WorkflowResponse, tags=["url-safety"])
def url_safety_check(message_id: str, body: UrlCheckRequest | None = None,
                     c: Container = Depends(get_container)) -> dict[str, Any]:
    body = body or UrlCheckRequest()
    thread_id = _thread_for_message(c, message_id, body.thread_id)
    return c.graph.run("url_safety", thread_id, {})


@router.get("/url-safety/{assessment_id}", response_model=UrlSafetyAssessment, tags=["url-safety"])
def get_url_assessment(assessment_id: str, c: Container = Depends(get_container)) -> UrlSafetyAssessment:
    assessment = c.repos.url_safety.get(assessment_id)
    if assessment is None:
        raise NotFoundError("URL safety assessment not found", code="ASSESSMENT_NOT_FOUND")
    return assessment


@router.get("/contacts", response_model=list[Contact], tags=["messages"])
def list_contacts(c: Container = Depends(get_container)) -> list[Contact]:
    return c.repos.contacts.list()


# ------------------------------------------------------------------ conversations
@router.post("/conversations", response_model=ConversationInfo, status_code=status.HTTP_201_CREATED,
             tags=["conversations"])
def create_conversation(body: CreateConversationRequest, c: Container = Depends(get_container)) -> ConversationInfo:
    _message_or_404(c, body.message_id)
    return c.repos.conversations.create(body.message_id, body.language)


@router.get("/conversations/{thread_id}", tags=["conversations"])
def get_conversation(thread_id: str, c: Container = Depends(get_container)) -> dict[str, Any]:
    conv = _conversation_or_404(c, thread_id)
    draft = c.repos.replies.get(conv.active_reply_draft_id) if conv.active_reply_draft_id else None
    return {
        **conv.model_dump(mode="json"),
        "reply_draft": draft.model_dump(mode="json") if draft else None,
        "turns": [t.model_dump(mode="json") for t in c.repos.conversations.list_turns(thread_id)],
        "open_approvals": [a.model_dump(mode="json") for a in c.repos.approvals.open_for_thread(thread_id)],
    }


@router.post("/conversations/{thread_id}/turns", response_model=WorkflowResponse, tags=["conversations"])
def add_turn(thread_id: str, body: TurnRequest, c: Container = Depends(get_container)) -> dict[str, Any]:
    return c.graph.run("turn", thread_id, body.model_dump(mode="json"))


@router.get("/conversations/{thread_id}/turns", response_model=list[ConversationTurn], tags=["conversations"])
def list_turns(thread_id: str, c: Container = Depends(get_container)) -> list[ConversationTurn]:
    _conversation_or_404(c, thread_id)
    return c.repos.conversations.list_turns(thread_id)


@router.get("/conversations/{thread_id}/events", response_model=list[WorkflowExecutionEvent], tags=["conversations"])
def conversation_events(thread_id: str, c: Container = Depends(get_container)) -> list[WorkflowExecutionEvent]:
    _conversation_or_404(c, thread_id)
    return c.repos.executions.list_thread_events(thread_id)


@router.post("/conversations/{thread_id}/language", response_model=WorkflowResponse, tags=["conversations"])
def change_language(thread_id: str, body: LanguageRequest, c: Container = Depends(get_container)) -> dict[str, Any]:
    return c.graph.run("language", thread_id, {"language": body.language})


@router.post("/conversations/{thread_id}/actions", response_model=WorkflowResponse, tags=["conversations"])
def select_action(thread_id: str, body: ActionRequest, c: Container = Depends(get_container)) -> dict[str, Any]:
    if body.action_type is None and not body.text:
        raise ValidationFailedError("Provide an action_type or text", code="EMPTY_ACTION")
    return c.graph.run("action", thread_id, body.model_dump(mode="json", exclude_none=True))


# ------------------------------------------------------------------ replies
@router.post("/conversations/{thread_id}/replies/draft", response_model=WorkflowResponse, tags=["replies"])
def draft_reply(thread_id: str, body: ReplyDraftRequest | None = None,
                c: Container = Depends(get_container)) -> dict[str, Any]:
    body = body or ReplyDraftRequest()
    return c.graph.run("reply_draft", thread_id, body.model_dump(mode="json", exclude_none=True))


@router.patch("/conversations/{thread_id}/replies/{draft_id}", response_model=WorkflowResponse, tags=["replies"])
def edit_reply(thread_id: str, draft_id: str, body: ReplyEditRequest, c: Container = Depends(get_container)) -> dict[str, Any]:
    if not (body.text or body.instruction or body.tone or body.target_language):
        raise ValidationFailedError("Provide text, an instruction, a tone or a target language", code="EMPTY_EDIT")
    return c.graph.run("reply_edit", thread_id, {"draft_id": draft_id, **body.model_dump(mode="json", exclude_none=True)})


@router.post("/conversations/{thread_id}/replies/{draft_id}/send", response_model=WorkflowResponse, tags=["replies"])
def send_reply(thread_id: str, draft_id: str, c: Container = Depends(get_container)) -> dict[str, Any]:
    return c.graph.run("reply_send", thread_id, {"draft_id": draft_id})


# ------------------------------------------------------------------ reminders
@router.post("/conversations/{thread_id}/reminders/draft", response_model=WorkflowResponse, tags=["reminders"])
def draft_reminder(thread_id: str, c: Container = Depends(get_container)) -> dict[str, Any]:
    return c.graph.run("reminder_draft", thread_id, {})


@router.post("/conversations/{thread_id}/reminders", response_model=WorkflowResponse, tags=["reminders"])
def create_reminder(thread_id: str, body: ReminderCreateRequest | None = None,
                    c: Container = Depends(get_container)) -> dict[str, Any]:
    body = body or ReminderCreateRequest()
    return c.graph.run("reminder_create", thread_id, body.model_dump(mode="json", exclude_none=True))


@router.get("/reminders", response_model=list[SavedReminder], tags=["reminders"])
def list_reminders(c: Container = Depends(get_container)) -> list[SavedReminder]:
    return c.repos.reminders.list()


# ------------------------------------------------------------------ forwards & links
@router.post("/conversations/{thread_id}/forwards/draft", response_model=WorkflowResponse, tags=["forwards"])
def draft_forward(thread_id: str, body: ForwardDraftRequest | None = None,
                  c: Container = Depends(get_container)) -> dict[str, Any]:
    body = body or ForwardDraftRequest()
    return c.graph.run("forward_draft", thread_id, body.model_dump(mode="json", exclude_none=True))


@router.post("/conversations/{thread_id}/forwards", response_model=WorkflowResponse, tags=["forwards"])
def create_forward(thread_id: str, body: ForwardCreateRequest, c: Container = Depends(get_container)) -> dict[str, Any]:
    return c.graph.run("forward_create", thread_id, body.model_dump(mode="json", exclude_none=True))


@router.post("/conversations/{thread_id}/links/open", response_model=WorkflowResponse, tags=["url-safety"])
def open_link(thread_id: str, body: OpenLinkRequest, c: Container = Depends(get_container)) -> dict[str, Any]:
    return c.graph.run("open_link", thread_id, {"assessment_id": body.assessment_id})


# ------------------------------------------------------------------ approvals
@router.get("/approvals/{approval_id}", response_model=ApprovalRequest, tags=["approvals"])
def get_approval(approval_id: str, c: Container = Depends(get_container)) -> ApprovalRequest:
    approval = c.approvals.get(approval_id)
    if approval.status.value == "PENDING" and c.approvals.is_expired(approval):
        approval = approval.model_copy(update={"status": "EXPIRED"})
    return approval


@router.post("/approvals/{approval_id}/decision", response_model=WorkflowResponse, tags=["approvals"])
def decide_approval(approval_id: str, body: DecisionRequest, c: Container = Depends(get_container)) -> dict[str, Any]:
    return c.graph.decide(approval_id, decision=body.decision, thread_id=body.thread_id,
                          payload_hash=body.payload_hash, reason=body.reason)


# ------------------------------------------------------------------ executions
@router.get("/executions/{execution_id}", tags=["executions"])
def get_execution(execution_id: str, c: Container = Depends(get_container)) -> dict[str, Any]:
    snapshot = c.graph.execution_snapshot(execution_id)
    snapshot["tool_runs"] = c.repos.tool_runs.list_for_execution(execution_id)
    return snapshot


@router.get("/executions/{execution_id}/events", response_model=list[WorkflowExecutionEvent], tags=["executions"])
def execution_events(execution_id: str, c: Container = Depends(get_container)) -> list[WorkflowExecutionEvent]:
    if c.repos.executions.get(execution_id) is None:
        raise NotFoundError("Execution not found", code="EXECUTION_NOT_FOUND")
    return c.repos.executions.list_events(execution_id)


# ------------------------------------------------------------------ privacy
@router.post("/privacy/clear", tags=["system"])
def clear_user_data(c: Container = Depends(get_container)) -> dict[str, Any]:
    counts = c.repos.privacy.clear_user_data()
    checkpoints = c.graph.clear_checkpoints()
    c.url_service.clear_cache()
    return {"cleared": counts, "checkpoints_cleared": checkpoints,
            "note": "Conversations, drafts, reminders, approvals, outbox records and logs were deleted. Sample messages were kept."}
