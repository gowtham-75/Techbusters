"""Action Planning Agent: contextual action cards and resolution of typed, spoken or numbered
requests (English, Hindi, Tamil, Hinglish and Tanglish keywords)."""

from __future__ import annotations

import re

from app.agents.base import BaseAgent
from app.schemas.contracts import ActionResolution, ActionSuggestion, ActionType, Category, MessageAnalysis, UrlSafetyStatus
from app.tools.registry import ToolContext

NUMBER_WORDS: dict[str, int] = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5,
    "ek": 1, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5,
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5,
    "onnu": 1, "rendu": 2, "moonu": 3, "naalu": 4, "anju": 5,
    "ஒன்று": 1, "ஒன்னு": 1, "இரண்டு": 2, "ரெண்டு": 2, "மூன்று": 3, "மூணு": 3, "நான்கு": 4, "நாலு": 4, "ஐந்து": 5, "அஞ்சு": 5,
}
NUMBERED = {1: ActionType.MORE_DETAILS, 2: ActionType.REPLY, 3: ActionType.SET_REMINDER, 4: ActionType.FORWARD, 5: ActionType.ASK}

KEYWORDS: dict[ActionType, list[str]] = {
    ActionType.SET_REMINDER: [r"remind", r"\balarm\b", r"याद", r"रिमाइंडर", r"நினைவூட்ட", r"ninaivu", r"yaad"],
    ActionType.REPLY: [r"\brepl(y|ies)\b", r"\brespond\b", r"\bwrite back\b", r"जवाब", r"उत्तर", r"பதில்", r"jawab", r"bathil", r"badhil"],
    ActionType.FORWARD: [r"\bforward\b", r"\bshare (it|this) with\b", r"\bsend (it|this) to\b", r"फॉरवर्ड", r"भेज", r"அனுப்ப", r"anuppu"],
    ActionType.CHECK_LINK_SAFETY: [r"\blink\b", r"\burl\b", r"\bsafe to (open|click)\b", r"लिंक", r"இணைப்பு"],
    ActionType.MORE_DETAILS: [r"\bmore details?\b", r"\bdetails?\b", r"\bexplain more\b", r"\btell me more\b", r"विवरण", r"विस्तार",
                              r"விவரம்", r"vivaram"],
    ActionType.ASK: [r"\bask (something|a question)\b", r"\bi have a question\b", r"सवाल", r"கேள்வி", r"\bsawal\b"],
}
LABELS = {
    ActionType.MORE_DETAILS: ("More Details", "See everything the message says, and what it doesn't."),
    ActionType.REPLY: ("Reply to Message", "Draft a reply you can edit before sending."),
    ActionType.SET_REMINDER: ("Set Reminder", "Prepare a reminder for you to confirm."),
    ActionType.FORWARD: ("Forward Message", "Share this message with a family member."),
    ActionType.ASK: ("Ask Something Else", "Ask any question about this message."),
    ActionType.CHECK_LINK_SAFETY: ("Check Link Safety", "Check the link without opening it."),
}


class ActionPlanningAgent(BaseAgent):
    name = "ActionPlanningAgent"

    def plan(self, analysis: MessageAnalysis, ctx: ToolContext, url_status: str | None = None) -> list[ActionSuggestion]:
        cat = analysis.category
        reply_reason = None
        if cat == Category.BANK_NOTIFICATION:
            reply_reason = "This is an automated bank notification; it does not ask for a reply."
        elif cat == Category.DELIVERY:
            reply_reason = "This is an automated delivery notification; it does not ask for a reply."
        reminder_reason = None if analysis.needs_action else "This message does not ask you to do anything by a date."
        primary = {
            Category.BILL_DUE: ActionType.SET_REMINDER, Category.DEADLINE: ActionType.SET_REMINDER,
            Category.DELIVERY: ActionType.SET_REMINDER, Category.PERSONAL: ActionType.REPLY,
            Category.BANK_NOTIFICATION: ActionType.CHECK_LINK_SAFETY if analysis.urls else ActionType.MORE_DETAILS,
        }.get(cat, ActionType.MORE_DETAILS)

        def card(action: ActionType, number: int | None, disabled: str | None = None, approval: bool = False) -> ActionSuggestion:
            label, desc = LABELS[action]
            return ActionSuggestion(action_type=action, number=number, label=label, description=desc, enabled=disabled is None,
                                    disabled_reason=disabled, primary=action == primary and disabled is None,
                                    requires_approval=approval)

        actions = [
            card(ActionType.MORE_DETAILS, 1),
            card(ActionType.REPLY, 2, reply_reason, approval=True),
            card(ActionType.SET_REMINDER, 3, reminder_reason, approval=True),
            card(ActionType.FORWARD, 4, approval=True),
            card(ActionType.ASK, 5),
        ]
        if analysis.urls:
            link = card(ActionType.CHECK_LINK_SAFETY, None)
            if url_status == UrlSafetyStatus.POTENTIALLY_UNSAFE.value:
                link.description = "Warning signs found. Do not open this link."
            actions.append(link)
        enabled = [a.action_type.value for a in actions if a.enabled]
        self.emit(ctx, "AGENT_COMPLETED", f"Planned {len(enabled)} available actions: {', '.join(enabled)}",
                  data={"enabled": enabled, "primary": primary.value})
        return actions

    @staticmethod
    def extract_number(text: str) -> int | None:
        cleaned = (text or "").strip().lower()
        m = re.fullmatch(r"(?:option|number|no\.?|choice|नंबर|எண்)?\s*([1-6])\s*[.)]?\s*(?:please|pls)?", cleaned)
        if m:
            return int(m.group(1))
        m = re.search(r"\b(?:option|number|choice)\s+([1-6])\b", cleaned)
        if m:
            return int(m.group(1))
        filler = {"option", "number", "choice", "please", "pls", "the", "no", "नंबर", "எண்", "select", "choose"}
        tokens = [t for t in re.findall(r"[\w\u0900-\u097F\u0B80-\u0BFF]+", cleaned) if t not in filler]
        if len(tokens) == 1 and tokens[0] in NUMBER_WORDS:
            return NUMBER_WORDS[tokens[0]]
        return None

    @staticmethod
    def keyword_matches(text: str) -> list[ActionType]:
        found = [action for action, pats in KEYWORDS.items() if any(re.search(p, text or "", re.IGNORECASE) for p in pats)]
        return found

    def resolve(self, text: str | None, actions: list[ActionSuggestion], ctx: ToolContext,
                ui_action: str | None = None) -> ActionResolution:
        if ui_action:
            try:
                action = ActionType(ui_action)
            except ValueError:
                return ActionResolution(matched_by="none", clarification="That action is not recognised.")
            return ActionResolution(action_type=action, matched_by="ui", confidence=1.0)
        number = self.extract_number(text or "")
        if number is not None:
            numbered = {a.number: a.action_type for a in actions if a.number}
            if number in numbered:
                return ActionResolution(action_type=numbered[number], matched_by="number", confidence=0.95)
            return ActionResolution(matched_by="none", clarification=f"There is no option {number}. Please choose 1 to 5.")
        matches = self.keyword_matches(text or "")
        if ActionType.CHECK_LINK_SAFETY in matches and len(matches) > 1:
            matches.remove(ActionType.CHECK_LINK_SAFETY)  # "send the link to Ravi" is a forward
        if len(matches) == 1:
            return ActionResolution(action_type=matches[0], matched_by="keyword", confidence=0.8,
                                    recipient_hint=self._recipient_hint(text or ""))
        if len(matches) > 1:
            names = " or ".join(LABELS[m][0] for m in matches[:3])
            return ActionResolution(matched_by="none", confidence=0.3, clarification=f"Did you mean {names}?")
        return ActionResolution(matched_by="none", confidence=0.0)

    @staticmethod
    def _recipient_hint(text: str) -> str | None:
        m = re.search(r"(?i)\b(ravi|priya|selvi|son|daughter|neighbou?r)\b", text)
        if not m:
            return None
        return {"son": "ravi", "daughter": "priya", "neighbour": "selvi", "neighbor": "selvi"}.get(m.group(1).lower(), m.group(1).lower())
