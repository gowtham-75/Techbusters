"""Conversation Agent: classifies a free-text or voice turn into an intent so the graph can
route it. It decides *what* the user wants; specialised agents do the work."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.agents.action_planning import ActionPlanningAgent
from app.agents.base import BaseAgent
from app.agents.language import detect_language_request
from app.agents.reminder import looks_like_reminder_edit
from app.agents.reply_generation import looks_like_reply_edit, parse_edit_instruction
from app.schemas.contracts import ActionSuggestion, ActionType
from app.tools.registry import ToolContext

CANCEL_RE = re.compile(r"(?i)^\s*(no|nope|cancel|stop|never ?mind|don'?t|do not|nahi|nahin|नहीं|रद्द|வேண்டாம்|இல்லை|venda)\b")
YES_RE = re.compile(r"(?i)^\s*(yes|yeah|yep|ok|okay|sure|confirm|go ahead|send it|save it|do it|haan|han|हाँ|हां|ठीक है|ஆம்|சரி|aama|seri)\b")
LANGUAGE_SWITCH_RE = re.compile(r"(?i)\b(explain|speak|talk|tell|switch|change|say|language|bhasha|भाषा|மொழி|in|into|me)\b")
LINK_RE = re.compile(r"(?i)\b(link|url|website)\b|लिंक|இணைப்பு")
SAFETY_RE = re.compile(r"(?i)\b(safe|genuine|real|fake|scam|fraud|trust|legit)\b|सुरक्षित|असली|नकली|பாதுகாப்பான|உண்மையா|மோசடி")
AMOUNT_RE = re.compile(r"(?i)\b(how much|amount|kitna|kitne|evvalavu)\b|कितना|कितने|எவ்வளவு")
WHEN_RE = re.compile(r"(?i)\b(when|what date|which date|due date|deadline|what time|kab|eppo|eppodhu)\b|कब|எப்போது")
WHO_RE = re.compile(r"(?i)\b(who (sent|is)|from whom|sender|kisne)\b|किसने|யார்")
CONSEQUENCE_RE = re.compile(r"(?i)\b(what (happens|if)|if i (don'?t|do not|miss)|late fee|penalty|miss(ed)? (it|the))\b|क्या होगा|என்ன ஆகும்")
HOW_RE = re.compile(r"(?i)\b(how (do|can|should) i|how to|where (do|can) i)\b|कैसे|எப்படி")
QUESTION_RE = re.compile(r"(?i)(\?|^\s*(what|why|which|where|who|how|is|are|can|does|do|will|kya|enna)\b)")


@dataclass
class Interpretation:
    intent: str
    action_type: ActionType | None = None
    language: str | None = None
    question_kind: str | None = None
    recipient_hint: str | None = None
    clarification: str | None = None
    confidence: float = 0.0
    details: dict = field(default_factory=dict)


class ConversationAgent(BaseAgent):
    name = "ConversationAgent"

    def __init__(self, registry, events, planner: ActionPlanningAgent) -> None:
        super().__init__(registry, events)
        self.planner = planner

    def interpret(self, text: str, ctx: ToolContext, *, actions: list[ActionSuggestion], has_reply_draft: bool,
                  has_reminder_draft: bool, has_urls: bool, focus: str | None = None) -> Interpretation:
        result = self._classify(text or "", actions, ctx, has_reply_draft, has_reminder_draft, has_urls, focus)
        self.emit(ctx, "INTENT_DETECTED", f"Intent: {result.intent}"
                  + (f" ({result.action_type.value})" if result.action_type else "")
                  + (f" → {result.language}" if result.language else ""),
                  data={"intent": result.intent, "action": result.action_type.value if result.action_type else None,
                        "confidence": result.confidence, "focus": focus})
        return result

    def _classify(self, text: str, actions: list[ActionSuggestion], ctx: ToolContext, has_reply: bool,
                  has_reminder: bool, has_urls: bool, focus: str | None) -> Interpretation:
        stripped = text.strip()
        words = stripped.split()
        if not stripped:
            return Interpretation("unclear")
        if CANCEL_RE.match(stripped) and len(words) <= 4:
            return Interpretation("cancel", confidence=0.9)
        if YES_RE.match(stripped) and len(words) <= 4:
            return Interpretation("confirm_yes", confidence=0.9)

        # Draft-focused edits take precedence when the user is looking at that draft.
        if focus == "reply" and has_reply and looks_like_reply_edit(stripped) and not self._is_action_request(stripped):
            return Interpretation("reply_edit", confidence=0.85)
        if focus == "reminder" and has_reminder and looks_like_reminder_edit(stripped):
            return Interpretation("reminder_revise", confidence=0.85)

        lang = detect_language_request(stripped)
        if lang and (len(words) <= 2 or LANGUAGE_SWITCH_RE.search(stripped)):
            if has_reply and focus != "explain" and parse_edit_instruction(stripped).operation == "translate" \
                    and re.search(r"(?i)\b(reply|translate|draft|it)\b", stripped):
                return Interpretation("reply_edit", confidence=0.75)
            return Interpretation("language_change", language=lang, confidence=0.9)

        if has_reminder and focus != "reply" and looks_like_reminder_edit(stripped) and not self.planner.keyword_matches(stripped):
            return Interpretation("reminder_revise", confidence=0.7)
        if has_reply and focus != "reminder" and parse_edit_instruction(stripped).operation != "unknown" \
                and not self._is_action_request(stripped):
            return Interpretation("reply_edit", confidence=0.7)

        if LINK_RE.search(stripped) and (SAFETY_RE.search(stripped) or re.search(r"(?i)\bcheck\b", stripped)):
            if has_urls:
                return Interpretation("link_safety", action_type=ActionType.CHECK_LINK_SAFETY, confidence=0.9)
            return Interpretation("question", question_kind="no_link", confidence=0.8)
        if SAFETY_RE.search(stripped) and QUESTION_RE.search(stripped):
            return Interpretation("question", question_kind="safety", confidence=0.8)
        if CONSEQUENCE_RE.search(stripped):
            return Interpretation("question", question_kind="consequence", confidence=0.8)
        if AMOUNT_RE.search(stripped):
            return Interpretation("question", question_kind="amount", confidence=0.85)
        if WHO_RE.search(stripped):
            return Interpretation("question", question_kind="who", confidence=0.8)
        if WHEN_RE.search(stripped) and not self.planner.keyword_matches(stripped):
            return Interpretation("question", question_kind="when", confidence=0.8)
        if HOW_RE.search(stripped) and not self.planner.keyword_matches(stripped):
            return Interpretation("question", question_kind="how", confidence=0.75)

        resolution = self.planner.resolve(stripped, actions, ctx)
        if resolution.action_type is not None:
            if resolution.action_type == ActionType.CHECK_LINK_SAFETY and not has_urls:
                return Interpretation("question", question_kind="no_link", confidence=0.7)
            return Interpretation("action", action_type=resolution.action_type, recipient_hint=resolution.recipient_hint,
                                  confidence=resolution.confidence)
        if resolution.clarification:
            return Interpretation("clarify", clarification=resolution.clarification, confidence=resolution.confidence)
        if QUESTION_RE.search(stripped):
            return Interpretation("question", question_kind="not_in_message", confidence=0.5)
        return Interpretation("unclear")

    def _is_action_request(self, text: str) -> bool:
        matches = self.planner.keyword_matches(text)
        return any(m in (ActionType.SET_REMINDER, ActionType.FORWARD) for m in matches)
