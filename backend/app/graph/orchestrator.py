"""LangGraph orchestration for every Sandesh Saathi workflow.

One API request == one workflow execution == one LangGraph run, checkpointed under
`{thread_id}:{execution_id}`. Durable conversation context (language, drafts, turns, analysis)
lives in the database so any execution can rebuild it. Protected actions pause at
`await_approval` via `interrupt()` and resume only through `SandeshGraph.decide`, after the
backend has validated the approval record.
"""

from __future__ import annotations

import threading
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from app.agents.action_planning import ActionPlanningAgent
from app.agents.conversation import ConversationAgent
from app.agents.guardrails import GuardrailsAgent
from app.agents.language import LanguageAgent
from app.agents.message_understanding import MessageUnderstandingAgent
from app.agents.reminder import ReminderAgent, fmt_time
from app.agents.reply_generation import ReplyGenerationAgent
from app.agents.url_safety import UrlSafetyAgent
from app.core.errors import (
    AppError,
    ApprovalError,
    ApprovalExpiredError,
    ConflictError,
    NotFoundError,
    PolicyViolationError,
    ValidationFailedError,
    WorkflowFailedError,
)
from app.core.logging import get_logger
from app.core.security import mask_data, mask_sensitive, new_id
from app.providers.llm.phrasebank import LANGUAGE_NAMES
from app.repositories import Repositories
from app.schemas.contracts import (
    ActionSuggestion,
    ActionType,
    ApprovalStatus,
    Category,
    ForwardDraft,
    GeneratedText,
    Message,
    MessageAnalysis,
    ReminderDraft,
    ReplyDraft,
    ScamCategory,
    Severity,
    Tone,
    ToolOutcome,
    UrlSafetyAssessment,
    UrlSafetyStatus,
    WorkflowStatus,
)
from app.services.approvals import ApprovalService
from app.services.events import EventRecorder
from app.services.message_security import assess_message_security
from app.tools.registry import ToolContext, ToolRegistry, permissions_for

logger = get_logger(__name__)

APPROVAL_EXECUTOR = "ApprovalExecutor"
PROPOSAL_WORKFLOWS = ("reply_send", "reminder_create", "forward_create", "open_link")
DIRECT_ROUTES = {
    "understand": "understand",
    "language": "language",
    "reply_draft": "reply_draft",
    "reply_edit": "reply_edit",
    "reminder_draft": "reminder_draft",
    "forward_draft": "forward_draft",
    "url_safety": "url_safety",
    **{w: "propose" for w in PROPOSAL_WORKFLOWS},
}
ACTION_ROUTES = {
    ActionType.MORE_DETAILS: "details",
    ActionType.REPLY: "reply_draft",
    ActionType.SET_REMINDER: "reminder_draft",
    ActionType.FORWARD: "forward_draft",
    ActionType.ASK: "ask",
    ActionType.CHECK_LINK_SAFETY: "url_safety",
}
HANDLER_NODES = ("understand", "language", "details", "ask", "reply_draft", "reply_edit", "reminder_draft",
                 "reminder_revise", "forward_draft", "url_safety", "answer", "simple", "propose")


class GraphState(TypedDict, total=False):
    workflow: str
    thread_id: str
    execution_id: str
    request: dict[str, Any]
    language: str
    route: str
    route_args: dict[str, Any]
    response: dict[str, Any]
    proposal: dict[str, Any] | None
    approval: dict[str, Any] | None
    outcome: str | None
    status: str


@dataclass
class AgentSet:
    guardrails: GuardrailsAgent
    understanding: MessageUnderstandingAgent
    language: LanguageAgent
    planner: ActionPlanningAgent
    reply: ReplyGenerationAgent
    reminder: ReminderAgent
    url: UrlSafetyAgent
    conversation: ConversationAgent


def _gen(text: GeneratedText, intent: str | None = None) -> dict[str, Any]:
    data = text.model_dump(mode="json")
    data["intent"] = intent
    return data


def _plain(text: str, intent: str | None = None) -> dict[str, Any]:
    return _gen(GeneratedText(text=text, language="en", requested_language="en", provider="deterministic", mock=False), intent)


class SandeshGraph:
    def __init__(self, *, repos: Repositories, events: EventRecorder, approvals: ApprovalService, registry: ToolRegistry,
                 agents: AgentSet, checkpointer: Any, providers: dict[str, Any]) -> None:
        self.repos = repos
        self.events = events
        self.approvals = approvals
        self.registry = registry
        self.agents = agents
        self.providers = providers
        self.checkpointer = checkpointer
        self.graph = self._build().compile(checkpointer=checkpointer)
        self._locks: dict[str, threading.RLock] = defaultdict(threading.RLock)
        self._locks_guard = threading.Lock()

    # ================================================================== public API
    def run(self, workflow: str, thread_id: str, request: dict[str, Any] | None = None) -> dict[str, Any]:
        if self.repos.conversations.get(thread_id) is None:
            raise NotFoundError("Conversation not found", code="THREAD_NOT_FOUND")
        request = dict(request or {})
        execution_id = new_id("exec")
        with self._lock(thread_id):
            self.repos.executions.start(execution_id, thread_id, workflow, mask_data(request))
            self._event(thread_id, execution_id, workflow, "WORKFLOW_STARTED", f"Workflow '{workflow}' started",
                        status="started", node="start")
            config = self._config(thread_id, execution_id)
            initial: GraphState = {"workflow": workflow, "thread_id": thread_id, "execution_id": execution_id,
                                   "request": request, "response": {}, "proposal": None, "approval": None,
                                   "outcome": None, "route_args": {}}
            self._invoke(initial, config, thread_id, execution_id, workflow)
            return self._result(config, thread_id, execution_id, workflow)

    def decide(self, approval_id: str, *, decision: str, thread_id: str, payload_hash: str,
               reason: str | None = None) -> dict[str, Any]:
        approval = self.approvals.get(approval_id)
        with self._lock(approval.thread_id):
            expired = False
            try:
                self.approvals.validate_decision(approval_id, thread_id=thread_id, payload_hash_value=payload_hash)
            except ApprovalExpiredError:
                expired = True
            config = self._config(approval.thread_id, approval.execution_id)
            snapshot = self.graph.get_state(config)
            if not snapshot.next:
                raise ConflictError("This workflow is not waiting for approval", code="WORKFLOW_NOT_PAUSED")
            workflow = snapshot.values.get("workflow", "unknown")
            if not expired:
                approve = decision == "approve"
                if not self.approvals.decide(approval_id, approve, reason=reason or ("Approved by user" if approve else "Rejected by user")):
                    raise ApprovalError("Approval was already decided", code="APPROVAL_NOT_PENDING")
                self._event(approval.thread_id, approval.execution_id, workflow,
                            "APPROVAL_ACCEPTED" if approve else "APPROVAL_REJECTED",
                            f"User {'approved' if approve else 'rejected'}: {approval.summary}",
                            status="approved" if approve else "rejected", node="decision")
                if approve:
                    self.repos.executions.set_status(approval.execution_id, WorkflowStatus.EXECUTING.value)
            else:
                self._event(approval.thread_id, approval.execution_id, workflow, "APPROVAL_EXPIRED",
                            "Approval expired before a decision was made", status="expired", node="decision")
            resume = {"approval_id": approval_id, "decision": "expired" if expired else decision}
            self._invoke(Command(resume=resume), config, approval.thread_id, approval.execution_id, workflow)
            result = self._result(config, approval.thread_id, approval.execution_id, workflow)
            if expired:
                raise ApprovalExpiredError("This approval request has expired. Please start the action again.",
                                           code="APPROVAL_EXPIRED", details={"execution_id": approval.execution_id})
            return result

    def execution_snapshot(self, execution_id: str) -> dict[str, Any]:
        record = self.repos.executions.get(execution_id)
        if record is None:
            raise NotFoundError("Execution not found", code="EXECUTION_NOT_FOUND")
        config = self._config(record["thread_id"], execution_id)
        snapshot = self.graph.get_state(config)
        record["next_nodes"] = list(snapshot.next) if snapshot else []
        record["checkpoint_available"] = bool(snapshot and snapshot.values)
        return record

    def clear_checkpoints(self) -> int:
        """Delete all LangGraph checkpoints (used by the privacy 'clear my data' action)."""
        saver = self.checkpointer
        conn = getattr(saver, "conn", None)
        if conn is not None:
            lock = getattr(saver, "lock", None) or threading.Lock()
            with lock:
                cur = conn.cursor()
                total = 0
                for table in ("writes", "checkpoints"):
                    try:
                        total += cur.execute(f"DELETE FROM {table}").rowcount or 0  # noqa: S608 - fixed table names
                    except Exception:  # noqa: BLE001 - table may not exist yet
                        pass
                conn.commit()
                return total
        total = 0
        for attr in ("storage", "writes", "blobs"):
            store = getattr(saver, attr, None)
            if hasattr(store, "clear"):
                total += len(store)
                store.clear()
        return total

    # ================================================================== graph wiring
    def _build(self) -> StateGraph:
        g = StateGraph(GraphState)
        g.add_node("guard_input", self._wrap("guard_input", self.n_guard_input))
        g.add_node("load_context", self._wrap("load_context", self.n_load_context))
        for name in HANDLER_NODES:
            g.add_node(name, self._wrap(name, getattr(self, f"n_{name}")))
        g.add_node("request_approval", self._wrap("request_approval", self.n_request_approval))
        g.add_node("await_approval", self.n_await_approval)
        g.add_node("execute_approved", self._wrap("execute_approved", self.n_execute_approved))
        g.add_node("approval_closed", self._wrap("approval_closed", self.n_approval_closed))
        g.add_node("finalize", self.n_finalize)

        g.add_edge(START, "guard_input")
        g.add_conditional_edges("guard_input", lambda s: "finalize" if s.get("route") == "blocked" else "load_context",
                                {"finalize": "finalize", "load_context": "load_context"})
        g.add_conditional_edges("load_context", lambda s: s["route"], {n: n for n in HANDLER_NODES})
        for name in HANDLER_NODES:
            if name != "propose":
                g.add_edge(name, "finalize")
        g.add_conditional_edges("propose", lambda s: "request_approval" if s.get("proposal") else "finalize",
                                {"request_approval": "request_approval", "finalize": "finalize"})
        g.add_edge("request_approval", "await_approval")
        g.add_conditional_edges("await_approval", lambda s: "execute_approved" if s.get("outcome") == "approved" else "approval_closed",
                                {"execute_approved": "execute_approved", "approval_closed": "approval_closed"})
        g.add_edge("execute_approved", "finalize")
        g.add_edge("approval_closed", "finalize")
        g.add_edge("finalize", END)
        return g

    def _wrap(self, node: str, fn: Callable[[GraphState], dict[str, Any]]) -> Callable[[GraphState], dict[str, Any]]:
        def runner(state: GraphState) -> dict[str, Any]:
            self._event(state["thread_id"], state["execution_id"], state["workflow"], "NODE_STARTED",
                        f"Node '{node}' started", status="started", node=node)
            update = fn(state) or {}
            self._event(state["thread_id"], state["execution_id"], state["workflow"], "NODE_COMPLETED",
                        f"Node '{node}' completed", node=node)
            return update
        return runner

    # ================================================================== nodes
    def n_guard_input(self, state: GraphState) -> dict[str, Any]:
        text = (state["request"].get("text") or "").strip()
        if not text:
            return {}
        decision = self.agents.guardrails.check_user_input(text, self._ctx(state))
        if decision.allowed:
            return {"request": {**state["request"], "text": decision.sanitized_text or text}}
        conv = self.repos.conversations.get(state["thread_id"])
        language = conv.language if conv else "en"
        reply = self.agents.language.phrase("phrase:blocked", language, self._ctx(state))
        response = {**state["response"], "assistant": _gen(reply, "blocked"),
                    "guardrail_findings": [f.model_dump(mode="json") for f in decision.findings],
                    "user_warning": decision.user_warning}
        return {"route": "blocked", "response": response, "language": language,
                "request": {**state["request"], "text": decision.sanitized_text or text}}

    def n_load_context(self, state: GraphState) -> dict[str, Any]:
        workflow, request = state["workflow"], state["request"]
        conv = self.repos.conversations.get(state["thread_id"])
        language = self.agents.language.normalize(request.get("language") if workflow in ("understand", "language") else conv.language)
        update: dict[str, Any] = {"language": language}
        if workflow in DIRECT_ROUTES:
            update["route"] = DIRECT_ROUTES[workflow]
            return update
        message = self._message(state)
        analysis = self._analysis(state, message)
        actions = self.agents.planner.plan(analysis, self._ctx(state))
        if workflow == "action":
            resolution = self.agents.planner.resolve(request.get("text"), actions, self._ctx(state),
                                                     ui_action=request.get("action_type"))
            if resolution.action_type is None:
                update.update(route="simple", route_args={"kind": "clarify" if resolution.clarification else "unclear",
                                                          "clarification": resolution.clarification})
                return update
            update.update(self._route_action(resolution.action_type, actions, resolution.recipient_hint))
            return update
        if workflow == "turn":
            interp = self.agents.conversation.interpret(
                request.get("text") or "", self._ctx(state), actions=actions,
                has_reply_draft=self._active_draft(conv) is not None,
                has_reminder_draft=bool(conv.reminder_draft), has_urls=bool(analysis.urls), focus=request.get("focus"))
            if interp.intent == "action" and interp.action_type:
                update.update(self._route_action(interp.action_type, actions, interp.recipient_hint))
            elif interp.intent == "language_change":
                update.update(route="language", language=interp.language, route_args={"announce": True})
            elif interp.intent == "link_safety":
                update.update(route="url_safety")
            elif interp.intent == "reply_edit":
                update.update(route="reply_edit", route_args={"instruction": request.get("text")})
            elif interp.intent == "reminder_revise":
                update.update(route="reminder_revise", route_args={"instruction": request.get("text")})
            elif interp.intent == "question":
                update.update(route="answer", route_args={"kind": interp.question_kind})
            else:
                update.update(route="simple", route_args={"kind": interp.intent, "clarification": interp.clarification})
            return update
        raise ValidationFailedError(f"Unknown workflow '{workflow}'", code="UNKNOWN_WORKFLOW")

    def _route_action(self, action: ActionType, actions: list[ActionSuggestion], recipient_hint: str | None) -> dict[str, Any]:
        card = next((a for a in actions if a.action_type == action), None)
        if card is None or not card.enabled:
            reason = card.disabled_reason if card else "it does not apply to this message."
            return {"route": "simple", "route_args": {"kind": "unavailable", "action": action.value,
                                                      "label": card.label if card else action.value, "reason": reason}}
        return {"route": ACTION_ROUTES[action], "route_args": {"recipient_hint": recipient_hint, "action": action.value},
                "response": {"selected_action": action.value}}

    # ------------------------------------------------------------------ handlers
    def n_understand(self, state: GraphState) -> dict[str, Any]:
        ctx, language = self._ctx(state), state["language"]
        message = self._message(state)
        guard = self.agents.guardrails.check_message(message.content, ctx)
        analysis = self.agents.understanding.analyze(message, ctx, guard)
        assessments = self.agents.url.assess_message(message, ctx) if analysis.urls else []
        self._secure_analysis(state, message, analysis, assessments)
        worst = UrlSafetyAgent.worst(assessments)
        actions = self.agents.planner.plan(analysis, ctx, url_status=worst.status.value if worst else None)
        explanation = self.agents.language.explain(message, analysis, language, ctx)
        self.repos.conversations.update(state["thread_id"], language=language)
        self.repos.messages.mark_read(message.id)
        return {"response": {
            **self._base(state, message, analysis),
            "explanation": explanation.model_dump(mode="json"),
            "assistant": _gen(explanation, "understand"),
            "actions": [a.model_dump(mode="json") for a in actions],
            "url_safety": [a.model_dump(mode="json") for a in assessments],
            "guardrail_findings": [f.model_dump(mode="json") for f in guard.findings],
            "next_screen": "understand",
        }}

    def n_language(self, state: GraphState) -> dict[str, Any]:
        ctx, language = self._ctx(state), state["language"]
        message = self._message(state)
        analysis = self._analysis(state, message)
        self.repos.conversations.update(state["thread_id"], language=language)
        explanation = self.agents.language.explain(message, analysis, language, ctx)
        assistant = explanation
        if state.get("route_args", {}).get("announce"):
            note = self.agents.language.phrase("phrase:language_changed", language, ctx,
                                               {"language_name": LANGUAGE_NAMES.get(language, language)})
            assistant = explanation.model_copy(update={"text": f"{note.text} {explanation.text}"})
        self._event_ctx(state, "LANGUAGE_CHANGED", f"Conversation language set to {LANGUAGE_NAMES.get(language, language)}")
        return {"response": {**state["response"], **self._base(state, message, analysis),
                             "explanation": explanation.model_dump(mode="json"),
                             "assistant": _gen(assistant, "language_change"), "next_screen": "understand"}}

    def n_details(self, state: GraphState) -> dict[str, Any]:
        message = self._message(state)
        analysis = self._analysis(state, message)
        intro = self.agents.language.phrase("phrase:details_intro", state["language"], self._ctx(state))
        return {"response": {**state["response"], **self._base(state, message, analysis),
                             "assistant": _gen(intro, "details"), "next_screen": "details"}}

    def n_ask(self, state: GraphState) -> dict[str, Any]:
        prompt = self.agents.language.phrase("phrase:ask_prompt", state["language"], self._ctx(state))
        return {"response": {**state["response"], "assistant": _gen(prompt, "ask"), "next_screen": "voice"}}

    def n_reply_draft(self, state: GraphState) -> dict[str, Any]:
        ctx = self._ctx(state)
        message = self._message(state)
        analysis = self._analysis(state, message)
        if analysis.category in (Category.BANK_NOTIFICATION, Category.DELIVERY):
            raise PolicyViolationError("Replies are not available for automated notifications.", code="ACTION_UNAVAILABLE")
        tone = self._tone(state["request"].get("tone"))
        language = self.agents.language.normalize(state["request"].get("language") or state["language"])
        draft = self.agents.reply.draft(message, language, tone, ctx)
        draft = self.repos.replies.create(draft)
        self.repos.conversations.update(state["thread_id"], active_reply_draft_id=draft.id)
        self.approvals.supersede_open(state["thread_id"], tool_name="simulated_send", reason="A new reply draft was created")
        ready = self.agents.language.phrase("phrase:reply_ready", state["language"], ctx)
        return {"response": {**state["response"], "reply_draft": draft.model_dump(mode="json"),
                             "assistant": _gen(ready, "reply_draft"), "next_screen": "reply"}}

    def n_reply_edit(self, state: GraphState) -> dict[str, Any]:
        ctx, request = self._ctx(state), state["request"]
        message = self._message(state)
        draft = self._draft_for_edit(state)
        if state["workflow"] == "reply_edit" and request.get("text") is not None and not request.get("instruction"):
            fields, explanation = self.agents.reply.manual_edit(draft, message, request["text"], ctx)
            understood = True
        else:
            instruction = request.get("instruction") or state.get("route_args", {}).get("instruction") or ""
            if state["workflow"] == "turn":
                instruction = request.get("text") or instruction
            tone = self._tone(request["tone"]) if request.get("tone") else None
            language = request.get("target_language")
            if not (instruction or tone or language):
                raise ValidationFailedError("Provide new text, an instruction, a tone or a language", code="EMPTY_EDIT")
            fields, explanation, understood = self.agents.reply.edit(draft, message, instruction, ctx,
                                                                     tone_override=tone, language_override=language)
        if understood:
            draft = self.repos.replies.update(draft.id, **fields)
            self.approvals.supersede_open(state["thread_id"], tool_name="simulated_send", reason="The reply draft changed")
            said = self.agents.language.phrase("phrase:reply_updated", state["language"], ctx, {"explanation": explanation})
            assistant = _gen(said, "reply_edit")
        else:
            assistant = _plain("I couldn't tell how to change the reply. Try \"make it shorter\", \"more professional\", "
                               "\"translate to Tamil\" or \"remove the last sentence\".", "reply_edit")
        return {"response": {**state["response"], "reply_draft": draft.model_dump(mode="json"),
                             "assistant": assistant, "edit_understood": understood, "next_screen": "reply"}}

    def n_reminder_draft(self, state: GraphState) -> dict[str, Any]:
        ctx = self._ctx(state)
        message = self._message(state)
        analysis = self._analysis(state, message)
        if not analysis.needs_action:
            raise PolicyViolationError("This message does not ask you to do anything by a date.", code="ACTION_UNAVAILABLE")
        draft = self.agents.reminder.draft(message, analysis, ctx)
        self.repos.conversations.update(state["thread_id"], reminder_draft=draft.model_dump(mode="json"))
        self.approvals.supersede_open(state["thread_id"], tool_name="reminder_creation", reason="A new reminder draft was created")
        return {"response": {**state["response"], "reminder_draft": draft.model_dump(mode="json"),
                             "assistant": self._reminder_said(draft, state), "clarification": draft.clarification_question,
                             "next_screen": "reminder"}}

    def n_reminder_revise(self, state: GraphState) -> dict[str, Any]:
        conv = self.repos.conversations.get(state["thread_id"])
        if not conv.reminder_draft:
            raise ConflictError("There is no reminder draft to change", code="NO_REMINDER_DRAFT")
        draft = ReminderDraft.model_validate(conv.reminder_draft)
        instruction = state["route_args"].get("instruction") or state["request"].get("text") or ""
        revised, understood = self.agents.reminder.revise(draft, instruction, self._ctx(state))
        self.repos.conversations.update(state["thread_id"], reminder_draft=revised.model_dump(mode="json"))
        self.approvals.supersede_open(state["thread_id"], tool_name="reminder_creation", reason="The reminder draft changed")
        assistant = self._reminder_said(revised, state) if understood else _plain(
            "I couldn't understand that change. You can say \"one day earlier\", \"at 6 PM\" or \"tomorrow morning\".",
            "reminder_revise")
        return {"response": {**state["response"], "reminder_draft": revised.model_dump(mode="json"),
                             "assistant": assistant, "edit_understood": understood, "next_screen": "reminder"}}

    def n_forward_draft(self, state: GraphState) -> dict[str, Any]:
        ctx = self._ctx(state)
        message = self._message(state)
        guard = self.agents.guardrails.check_message(message.content, ctx)
        contacts = self.repos.contacts.list()
        hint = state["request"].get("recipient_id") or state.get("route_args", {}).get("recipient_hint")
        chosen = next((c for c in contacts if c.id == hint), None)
        serious = [f for f in guard.findings if f.severity in (Severity.HIGH, Severity.CRITICAL)]
        draft = ForwardDraft(message_id=message.id, recipient_id=chosen.id if chosen else None,
                             recipient_name=chosen.name if chosen else None, preview_text=message.content,
                             note="Warning: this message shows scam warning signs. Forwarding may spread it." if serious else None,
                             available_contacts=contacts)
        ready = self.agents.language.phrase("phrase:forward_ready", state["language"], ctx)
        return {"response": {**state["response"], "forward_draft": draft.model_dump(mode="json"),
                             "assistant": _gen(ready, "forward_draft"),
                             "guardrail_findings": [f.model_dump(mode="json") for f in guard.findings],
                             "next_screen": "forward"}}

    def n_url_safety(self, state: GraphState) -> dict[str, Any]:
        ctx = self._ctx(state)
        message = self._message(state)
        guard = self.agents.guardrails.check_message(message.content, ctx)
        assessments = self.agents.url.assess_message(message, ctx)
        analysis = self._analysis(state, message, assessments)
        self._secure_analysis(state, message, analysis, assessments)
        worst = UrlSafetyAgent.worst(assessments)
        if worst is None:
            said = self.agents.language.phrase("phrase:action_unavailable", state["language"], ctx,
                                               {"action": "Check Link Safety", "reason": "the message contains no links."})
        else:
            said = self.agents.language.phrase("phrase:link_checked", state["language"], ctx,
                                               {"status": worst.status.value, "recommendation": worst.recommendation})
        said = self.agents.language.with_security_warning(said, analysis)
        explanation = self.agents.language.explain(message, analysis, state["language"], ctx)
        return {"response": {**state["response"], **self._base(state, message, analysis),
                             "explanation": explanation.model_dump(mode="json"),
                             "url_safety": [a.model_dump(mode="json") for a in assessments],
                             "assistant": _gen(said, "link_safety"),
                             "guardrail_findings": [f.model_dump(mode="json") for f in guard.findings],
                             "next_screen": "link"}}

    def n_answer(self, state: GraphState) -> dict[str, Any]:
        ctx, language = self._ctx(state), state["language"]
        message = self._message(state)
        analysis = self._analysis(state, message)
        kind = state["route_args"].get("kind")
        question = state["request"].get("text") or ""
        ent = {e.type: e for e in analysis.entities}
        lang = self.agents.language
        not_in = lambda: lang.answer("phrase:not_in_message", language, ctx, message=message,  # noqa: E731
                                     values={"content": message.content}, question=question)
        if kind == "amount":
            out = lang.answer("phrase:fact_amount", language, ctx, message=message, values={"value": ent["amount"].value},
                              question=question) if "amount" in ent else not_in()
        elif kind == "who":
            out = lang.answer("phrase:fact_who", language, ctx, message=message, values={"value": message.sender}, question=question)
        elif kind == "when":
            value, note = None, ""
            if "date_phrase" in ent:
                value, note = f"due on {ent['date_phrase'].value}", ent["date_phrase"].note or ""
            elif "deadline_phrase" in ent:
                value, note = ent["deadline_phrase"].value, ent["deadline_phrase"].note or ""
            elif "relative_date" in ent:
                window = ent.get("time_window")
                value = ent["relative_date"].value + (f" between {window.value}" if window else "")
                note = ent["relative_date"].note or ""
            out = lang.answer("phrase:fact_when", language, ctx, message=message, values={"value": value, "note": note},
                              question=question) if value else not_in()
        elif kind in ("consequence", "how"):
            out = lang.answer(f"faq:{kind}:{message.id}", language, ctx, message=message, question=question)
        elif kind == "safety":
            guard = self.agents.guardrails.check_message(message.content, ctx)
            serious = [f for f in guard.findings if f.severity in (Severity.MEDIUM, Severity.HIGH, Severity.CRITICAL)]
            if serious:
                out = lang.answer("faq:safety:warning", language, ctx, message=message,
                                  values={"reasons": ", ".join(sorted({f.code.replace('_', ' ').lower() for f in serious}))},
                                  question=question)
            elif analysis.urls:
                out = lang.answer("faq:safety:link", language, ctx, message=message, question=question)
            else:
                out = lang.answer("faq:safety:general", language, ctx, message=message, question=question)
        elif kind == "no_link":
            out = lang.phrase("phrase:action_unavailable", language, ctx,
                              {"action": "Check Link Safety", "reason": "the message contains no links."})
        else:
            out = not_in()
        if analysis.security and (kind == "safety" or analysis.security.category in (
            ScamCategory.SUSPICIOUS, ScamCategory.POTENTIAL_SCAM, ScamCategory.MALICIOUS_LINK,
        )):
            out = lang.with_security_warning(out, analysis)
        return {"response": {**state["response"], "assistant": _gen(out, f"question:{kind}"), "next_screen": "voice"}}

    def n_simple(self, state: GraphState) -> dict[str, Any]:
        ctx, language = self._ctx(state), state["language"]
        args = state.get("route_args", {})
        kind = args.get("kind")
        lang = self.agents.language
        update: dict[str, Any] = {}
        if kind == "cancel":
            superseded = self.approvals.supersede_open(state["thread_id"], reason="Cancelled by the user")
            for aid in superseded:
                self._event_ctx(state, "APPROVAL_REJECTED", "Pending approval cancelled by the user", status="rejected",
                                data={"approval_id": aid})
            out = _gen(lang.phrase("phrase:cancelled", language, ctx), "cancel")
        elif kind == "confirm_yes":
            out = _gen(lang.phrase("phrase:confirm_needed", language, ctx), "confirm_yes")
        elif kind == "unavailable":
            out = _gen(lang.phrase("phrase:action_unavailable", language, ctx,
                                   {"action": args.get("label", ""), "reason": args.get("reason", "")}), "unavailable")
        elif kind == "clarify" and args.get("clarification"):
            out = _plain(args["clarification"], "clarify")
            update["status"] = WorkflowStatus.AWAITING_USER_INPUT.value
        else:
            out = _gen(lang.phrase("phrase:unclear", language, ctx), "unclear")
            update["status"] = WorkflowStatus.AWAITING_USER_INPUT.value
        return {**update, "response": {**state["response"], "assistant": out,
                                       "clarification": out["text"] if kind in ("clarify", "unclear", None) else None}}

    # ------------------------------------------------------------------ approval path
    def n_propose(self, state: GraphState) -> dict[str, Any]:
        workflow, request, ctx = state["workflow"], state["request"], self._ctx(state)
        message = self._message(state)
        response = dict(state["response"])
        if workflow == "reply_send":
            draft = self._draft_for_edit(state)
            decision = self.agents.guardrails.validate_output(draft.text, ctx, source_text=message.content)
            if not decision.allowed:
                raise PolicyViolationError(decision.user_warning or "The reply failed a safety check", code="REPLY_BLOCKED")
            args = {"draft_id": draft.id, "message_id": message.id, "recipient": draft.recipient, "text": draft.text,
                    "language": draft.language}
            draft = self.repos.replies.update(draft.id, status="pending_approval")
            response["reply_draft"] = draft.model_dump(mode="json")
            proposal = {"tool": "simulated_send", "action_type": "REPLY", "args": args,
                        "summary": f"Send this reply to {draft.recipient} (simulated – stored locally, not delivered): "
                                   f"\"{draft.text}\""}
            response["next_screen"] = "reply"
        elif workflow == "reminder_create":
            conv = self.repos.conversations.get(state["thread_id"])
            if conv.reminder_draft:
                draft = ReminderDraft.model_validate(conv.reminder_draft)
            else:
                draft = self.agents.reminder.draft(message, self._analysis(state, message), ctx)
            date_value = date.fromisoformat(request["date"]) if request.get("date") else None
            draft = self.agents.reminder.apply_fields(draft, title=request.get("title"), date_value=date_value,
                                                      time_value=request.get("time"), speak_aloud=request.get("speak_aloud"))
            self.repos.conversations.update(state["thread_id"], reminder_draft=draft.model_dump(mode="json"))
            response["reminder_draft"] = draft.model_dump(mode="json")
            if draft.validation_errors:
                raise ValidationFailedError(" ".join(draft.validation_errors), code="REMINDER_INVALID",
                                            details={"errors": draft.validation_errors})
            args = {"message_id": message.id, "title": draft.title, "date": draft.date.isoformat(), "time": draft.time,
                    "speak_aloud": draft.speak_aloud, "evidence": draft.evidence}
            proposal = {"tool": "reminder_creation", "action_type": "SET_REMINDER", "args": args,
                        "summary": f"Save reminder \"{draft.title}\" for {draft.suggested_label} "
                                   "(stored in Sandesh Saathi only; no phone alarm)."}
            response["next_screen"] = "reminder"
        elif workflow == "forward_create":
            recipient_ids = request.get("recipient_ids") or ([request.get("recipient_id")] if request.get("recipient_id") else [])
            if not recipient_ids:
                raise ValidationFailedError("Please choose at least one contact to forward to", code="RECIPIENT_REQUIRED")
            if len(set(recipient_ids)) != len(recipient_ids):
                raise ValidationFailedError("A contact can only be selected once", code="DUPLICATE_RECIPIENT")
            contacts = [self.repos.contacts.get(recipient_id) for recipient_id in recipient_ids]
            if any(contact is None for contact in contacts):
                raise ValidationFailedError("Please choose known contacts to forward to", code="RECIPIENT_REQUIRED")
            note = request.get("note")
            if note:
                decision = self.agents.guardrails.validate_output(note, ctx, source_text=message.content)
                if not decision.allowed:
                    raise PolicyViolationError(decision.user_warning or "The note failed a safety check", code="NOTE_BLOCKED")
                note = decision.sanitized_text or note
            final_message = f"{note.strip()}\n\n{message.content}" if note and note.strip() else message.content
            recipients = [{"recipient_id": contact.id, "recipient_name": contact.name} for contact in contacts if contact]
            args = {"message_id": message.id, "recipients": recipients, "note": final_message}
            proposal = {"tool": "forwarding", "action_type": "FORWARD", "args": args,
                        "summary": f"Forward the message from {message.sender} to {', '.join(c.name for c in contacts if c)} "
                                   "(simulated – recorded locally, not delivered)."}
            response["next_screen"] = "forward"
        elif workflow == "open_link":
            assessment = self.repos.url_safety.get(request.get("assessment_id") or "")
            if assessment is None or assessment.message_id != message.id:
                raise NotFoundError("Link check not found for this message. Check the link first.", code="ASSESSMENT_NOT_FOUND")
            if assessment.status == UrlSafetyStatus.POTENTIALLY_UNSAFE:
                raise PolicyViolationError("This link showed warning signs, so opening it is blocked.", code="UNSAFE_LINK_BLOCKED")
            args = {"message_id": message.id, "url": assessment.url, "assessment_id": assessment.id,
                    "assessment_status": assessment.status.value}
            proposal = {"tool": "open_external_url", "action_type": "OPEN_LINK", "args": args,
                        "summary": f"Open {assessment.hostname or assessment.url} in a new browser tab? "
                                   f"Status: {assessment.status.value} – this is not a safety guarantee."}
            response["url_safety"] = [assessment.model_dump(mode="json")]
            response["next_screen"] = "link"
        else:
            raise ValidationFailedError(f"Workflow '{workflow}' has no protected action", code="UNKNOWN_WORKFLOW")
        return {"proposal": proposal, "response": response}

    def n_request_approval(self, state: GraphState) -> dict[str, Any]:
        proposal = state["proposal"]
        payload = self.registry.canonical_payload(proposal["tool"], proposal["args"])
        approval = self.approvals.create(thread_id=state["thread_id"], execution_id=state["execution_id"],
                                         action_type=proposal["action_type"], tool_name=proposal["tool"],
                                         payload=payload, summary=proposal["summary"])
        self._event_ctx(state, "APPROVAL_REQUESTED", f"Approval requested: {proposal['summary']}", status="pending",
                        data={"approval_id": approval.id, "tool": proposal["tool"]})
        approval_json = approval.model_dump(mode="json")
        return {"approval": approval_json, "proposal": {**proposal, "args": payload},
                "response": {**state["response"], "approval": approval_json}}

    def n_await_approval(self, state: GraphState) -> dict[str, Any]:
        approval_id = state["approval"]["id"]
        resume = interrupt({"approval_id": approval_id, "summary": state["approval"]["summary"]})
        record = self.approvals.get(approval_id)
        if not isinstance(resume, dict) or resume.get("approval_id") != approval_id:
            outcome = "rejected"
        elif resume.get("decision") == "expired" or record.status == ApprovalStatus.EXPIRED:
            outcome = "expired"
        elif resume.get("decision") == "approve" and record.status == ApprovalStatus.APPROVED:
            outcome = "approved"
        else:
            outcome = "rejected"
        return {"outcome": outcome, "approval": record.model_dump(mode="json")}

    def n_execute_approved(self, state: GraphState) -> dict[str, Any]:
        proposal, approval = state["proposal"], state["approval"]
        ctx = ToolContext(thread_id=state["thread_id"], execution_id=state["execution_id"], workflow=state["workflow"],
                          caller=APPROVAL_EXECUTOR, allowed_permissions=permissions_for(state["workflow"]),
                          approval_id=approval["id"])
        result = self.registry.execute(proposal["tool"], proposal["args"], ctx)
        response = {**state["response"], "approval": self.approvals.get(approval["id"]).model_dump(mode="json")}
        if result.status != "success":
            response["error"] = {"code": "TOOL_" + result.status.upper(), "message": result.error}
            response["assistant"] = _plain(f"The action could not be completed: {result.error}", "execute")
            if proposal["tool"] == "simulated_send":
                self.repos.replies.update(proposal["args"]["draft_id"], status="draft")
            return {"status": WorkflowStatus.FAILED.value, "response": response}
        out = result.output or {}
        tool = proposal["tool"]
        if tool == "simulated_send":
            text = f"Reply stored in the simulated outbox for {out['recipient']}. It was not actually delivered."
            draft = self.repos.replies.get(proposal["args"]["draft_id"])
            response["reply_draft"] = draft.model_dump(mode="json") if draft else None
        elif tool == "reminder_creation":
            self.repos.conversations.update(state["thread_id"], reminder_draft=None)
            text = (f"Reminder saved for {out['date']} at {fmt_time(out['time'])}. It is stored in Sandesh Saathi only; "
                    "no phone alarm was scheduled.")
        elif tool == "forwarding":
            text = f"Forward to {', '.join(out.get('recipient_names', [out['recipient_name']]))} recorded (simulated). No real message was delivered."
        else:
            text = "Approved. Your browser will open the link in a new tab; the server never opened it."
        response["result"] = ToolOutcome(tool_name=tool, status="success", simulated=tool != "reminder_creation",
                                         summary=text, data=out).model_dump(mode="json")
        response["assistant"] = _plain(text, "execute")
        return {"status": WorkflowStatus.COMPLETED.value, "response": response}

    def n_approval_closed(self, state: GraphState) -> dict[str, Any]:
        proposal, outcome = state["proposal"], state.get("outcome")
        response = {**state["response"], "approval": self.approvals.get(state["approval"]["id"]).model_dump(mode="json")}
        if proposal["tool"] == "simulated_send":
            draft = self.repos.replies.update(proposal["args"]["draft_id"], status="draft")
            response["reply_draft"] = draft.model_dump(mode="json")
        if outcome == "expired":
            response["error"] = {"code": "APPROVAL_EXPIRED", "message": "The approval request expired. Nothing was done."}
            response["assistant"] = _plain("The approval request expired, so nothing was done.", "approval_expired")
        else:
            said = self.agents.language.phrase("phrase:cancelled", state.get("language") or "en", self._ctx(state))
            response["assistant"] = _gen(said, "approval_rejected")
        return {"status": WorkflowStatus.CANCELLED.value, "response": response}

    def n_finalize(self, state: GraphState) -> dict[str, Any]:
        status = state.get("status") or WorkflowStatus.COMPLETED.value
        response = state.get("response") or {}
        text = (state["request"].get("text") or "").strip()
        channel = state["request"].get("input_channel") or ("text" if text else "ui_action")
        language = state.get("language") or "en"
        assistant = response.get("assistant")
        if state["workflow"] in ("turn", "action") and text:
            self.repos.conversations.add_turn(state["thread_id"], "user", mask_sensitive(text), language, channel,
                                              state.get("route"), state["execution_id"])
        if assistant and state["workflow"] in ("turn", "action", "understand", "language"):
            self.repos.conversations.add_turn(state["thread_id"], "assistant", assistant["text"], assistant.get("language", language),
                                              None, assistant.get("intent"), state["execution_id"])
        self.repos.conversations.update(state["thread_id"], status=status)
        summary = (assistant or {}).get("text", "")[:120] or status
        self.repos.executions.set_status(state["execution_id"], status, summary=summary,
                                         error=(response.get("error") or {}).get("message"), completed=True)
        event = {"COMPLETED": "WORKFLOW_COMPLETED", "FAILED": "WORKFLOW_FAILED", "CANCELLED": "WORKFLOW_CANCELLED"}.get(
            status, "WORKFLOW_COMPLETED")
        self._event_ctx(state, event, f"Workflow finished with status {status}", status=status.lower(), node="finalize")
        return {"status": status}

    # ================================================================== helpers
    def _invoke(self, payload: Any, config: dict, thread_id: str, execution_id: str, workflow: str) -> None:
        try:
            self.graph.invoke(payload, config)
        except AppError as exc:
            self._fail(thread_id, execution_id, workflow, exc.message, exc.code)
            raise
        except Exception as exc:  # noqa: BLE001 - graph boundary
            logger.exception("Workflow crashed", extra={"execution_id": execution_id, "workflow": workflow})
            self._fail(thread_id, execution_id, workflow, f"Internal error ({type(exc).__name__})", "WORKFLOW_ERROR")
            raise WorkflowFailedError("The workflow failed unexpectedly. Please try again.",
                                      details={"execution_id": execution_id}) from exc

    def _fail(self, thread_id: str, execution_id: str, workflow: str, message: str, code: str) -> None:
        self.repos.executions.set_status(execution_id, WorkflowStatus.FAILED.value, error=message, completed=True)
        self._event(thread_id, execution_id, workflow, "WORKFLOW_FAILED", f"Workflow failed: {message}", status="failed",
                    data={"code": code})

    def _result(self, config: dict, thread_id: str, execution_id: str, workflow: str) -> dict[str, Any]:
        snapshot = self.graph.get_state(config)
        values = snapshot.values
        response = dict(values.get("response") or {})
        if snapshot.next:
            status = WorkflowStatus.AWAITING_APPROVAL.value
            self.repos.executions.set_status(execution_id, status, summary=(values.get("approval") or {}).get("summary"))
            self._event(thread_id, execution_id, workflow, "WORKFLOW_PAUSED", "Waiting for the user's approval",
                        status="paused", node="await_approval")
        else:
            status = values.get("status") or WorkflowStatus.COMPLETED.value
        conv = self.repos.conversations.get(thread_id)
        response.update({
            "thread_id": thread_id,
            "execution_id": execution_id,
            "workflow": workflow,
            "status": status,
            "language": conv.language if conv else values.get("language"),
            "events": [e.model_dump(mode="json") for e in self.repos.executions.list_events(execution_id)],
            "providers": self.providers,
        })
        return response

    def _config(self, thread_id: str, execution_id: str) -> dict[str, Any]:
        return {"configurable": {"thread_id": f"{thread_id}:{execution_id}"}}

    def _lock(self, thread_id: str) -> threading.RLock:
        with self._locks_guard:
            return self._locks[thread_id]

    def _ctx(self, state: GraphState) -> ToolContext:
        return ToolContext(thread_id=state["thread_id"], execution_id=state["execution_id"], workflow=state["workflow"],
                           caller="Orchestrator")

    def _event(self, thread_id: str, execution_id: str, workflow: str, event_type: str, summary: str, *,
               status: str = "success", node: str | None = None, data: dict | None = None) -> None:
        self.events.record(execution_id=execution_id, thread_id=thread_id, workflow=workflow, event_type=event_type,
                           summary=summary, status=status, agent="Orchestrator", node=node, data=data)

    def _event_ctx(self, state: GraphState, event_type: str, summary: str, *, status: str = "success",
                   node: str | None = None, data: dict | None = None) -> None:
        self._event(state["thread_id"], state["execution_id"], state["workflow"], event_type, summary, status=status,
                    node=node, data=data)

    def _message(self, state: GraphState) -> Message:
        conv = self.repos.conversations.get(state["thread_id"])
        return self.agents.understanding.load(conv.message_id, self._ctx(state))

    def _analysis(self, state: GraphState, message: Message,
                  assessments: list[UrlSafetyAssessment] | None = None) -> MessageAnalysis:
        analysis = self.repos.analyses.latest_for_thread(state["thread_id"])
        if analysis is None:
            ctx = self._ctx(state)
            guard = self.agents.guardrails.check_message(message.content, ctx)
            analysis = self.agents.understanding.analyze(message, ctx, guard)
        if analysis.security is None:
            self._secure_analysis(state, message, analysis, assessments)
        return analysis

    def _secure_analysis(self, state: GraphState, message: Message, analysis: MessageAnalysis,
                         assessments: list[UrlSafetyAssessment] | None = None) -> None:
        ctx = self._ctx(state)
        if assessments is None:
            assessments = self.agents.url.assess_message(message, ctx)
        if analysis.security:
            contextual, contextual_status = analysis.security.contextual_finding, analysis.security.contextual_status
        else:
            contextual, contextual_status = self.agents.language.security_context(message, ctx)
        analysis.security = assess_message_security(message.content, assessments, contextual, contextual_status)
        if analysis.security.category in (ScamCategory.SUSPICIOUS, ScamCategory.POTENTIAL_SCAM, ScamCategory.MALICIOUS_LINK):
            analysis.caution = " ".join(analysis.security.precautions)
            for item in analysis.understanding:
                if item.label == "Required action":
                    item.value = "Verify independently before acting; do not follow suspicious requests."
        self.repos.analyses.save(analysis, state["thread_id"], state["execution_id"])

    def _base(self, state: GraphState, message: Message, analysis: MessageAnalysis) -> dict[str, Any]:
        return {"message": message.model_dump(mode="json"), "analysis": analysis.model_dump(mode="json")}

    def _active_draft(self, conv) -> ReplyDraft | None:
        if not conv or not conv.active_reply_draft_id:
            return None
        draft = self.repos.replies.get(conv.active_reply_draft_id)
        return draft if draft and draft.status != "sent_simulated" else None

    def _draft_for_edit(self, state: GraphState) -> ReplyDraft:
        conv = self.repos.conversations.get(state["thread_id"])
        draft_id = state["request"].get("draft_id") or conv.active_reply_draft_id
        draft = self.repos.replies.get(draft_id) if draft_id else None
        if draft is None or draft.thread_id != state["thread_id"]:
            raise NotFoundError("Reply draft not found for this conversation", code="DRAFT_NOT_FOUND")
        if draft.status == "sent_simulated":
            raise ConflictError("This reply was already sent (simulated). Start a new draft to send again.",
                                code="DRAFT_ALREADY_SENT")
        return draft

    @staticmethod
    def _tone(value: str | None) -> Tone:
        try:
            return Tone(value) if value else Tone.POLITE
        except ValueError as exc:
            raise ValidationFailedError(f"Unknown tone '{value}'", code="INVALID_TONE") from exc

    def _reminder_said(self, draft: ReminderDraft, state: GraphState) -> dict[str, Any]:
        ctx, language = self._ctx(state), state["language"]
        if draft.needs_clarification and draft.clarification_question:
            out = self.agents.language.phrase("phrase:reminder_clarify", language, ctx, {"question": draft.clarification_question})
        elif draft.validation_errors:
            return _plain(" ".join(draft.validation_errors), "reminder")
        else:
            from app.services.dates import date_label

            out = self.agents.language.phrase("phrase:reminder_ready", language, ctx,
                                              {"date_label": date_label(draft.date), "time": fmt_time(draft.time)})
        return _gen(out, "reminder")
