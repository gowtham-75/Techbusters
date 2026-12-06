"""Message Understanding Agent: deterministic classification and evidence-backed extraction.

Every extracted fact carries the exact snippet it came from; inferred values say so, and
missing information is listed as unknown instead of being invented.
"""

from __future__ import annotations

import re
from datetime import date

from app.agents.base import BaseAgent
from app.core.clock import Clock
from app.schemas.contracts import (
    Category,
    ExtractedEntity,
    GuardrailDecision,
    Message,
    MessageAnalysis,
    Priority,
    UnderstandingItem,
)
from app.services import dates
from app.tools.registry import ToolContext

CATEGORY_KEYWORDS: dict[Category, list[str]] = {
    Category.BILL_DUE: [r"\bbill\b", r"\bdue\b", r"\bpay(ment)?\b", r"₹|\brs\.?\s?\d|\binr\b", r"\binvoice\b", r"\brecharge\b"],
    Category.DEADLINE: [r"\bsubmit\b", r"\bdeadline\b", r"\blast date\b", r"\b(before|by)\s+(mon|tues|wednes|thurs|fri|satur|sun)day\b",
                        r"\bassignment\b", r"\breports?\b"],
    Category.BANK_NOTIFICATION: [r"\baccount\b", r"\bstatement\b", r"\bbank\b", r"\b(credited|debited)\b", r"\btransaction\b"],
    Category.DELIVERY: [r"\bparcel\b", r"\bdeliver(y|ed)?\b", r"\bcourier\b", r"\barriv(e|ing)\b", r"\bshipment\b", r"\bpackage\b"],
    Category.PERSONAL: [r"\bcall me\b", r"\bwhen you are free\b", r"\bmiss you\b", r"\bcome home\b", r"\bphone me\b"],
}
TIE_ORDER = [Category.BILL_DUE, Category.DEADLINE, Category.DELIVERY, Category.PERSONAL, Category.BANK_NOTIFICATION]
PRIORITY = {
    Category.BILL_DUE: Priority.HIGH,
    Category.DEADLINE: Priority.HIGH,
    Category.DELIVERY: Priority.MEDIUM,
    Category.PERSONAL: Priority.MEDIUM,
    Category.BANK_NOTIFICATION: Priority.LOW,
    Category.GENERAL: Priority.LOW,
}
AMOUNT_RE = re.compile(r"(?i)(₹|rs\.?|inr)\s?(\d[\d,]*(?:\.\d{1,2})?)")
DEADLINE_RE = re.compile(r"(?i)\b(before|by|until|till)\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b")
_SENTENCE = re.compile(r"[^.!?]+[.!?]?")


def _sentence_with(text: str, snippet: str) -> str:
    for sentence in _SENTENCE.findall(text):
        if snippet in sentence:
            return sentence.strip()
    return snippet


def _fmt_amount(symbol: str, digits: str) -> str:
    return f"₹{digits}" if symbol in ("₹",) or symbol.lower().startswith(("rs", "inr")) else f"{symbol}{digits}"


class MessageUnderstandingAgent(BaseAgent):
    name = "MessageUnderstandingAgent"

    def __init__(self, registry, events, clock: Clock) -> None:
        super().__init__(registry, events)
        self.clock = clock

    # ------------------------------------------------------------------ public
    def load(self, message_id: str, ctx: ToolContext) -> Message:
        return Message.model_validate(self.tool("message_lookup", {"message_id": message_id}, ctx)["message"])

    def analyze(self, message: Message, ctx: ToolContext, guardrail: GuardrailDecision | None = None) -> MessageAnalysis:
        self.emit(ctx, "AGENT_STARTED", f"Analysing message {message.id}")
        text = message.content
        now = self.clock.now()
        received = dates.receipt_date(message.timestamp_label, now)
        category = self.classify(text)
        entities = self.extract_entities(text, received)
        url_out = self.tool("url_extraction", {"text": text, "source": "message"}, ctx)
        urls: list[str] = url_out["urls"]
        for url in urls:
            entities.append(ExtractedEntity(type="url", value=url, evidence=url, normalized=None, certainty="explicit"))

        analysis = MessageAnalysis(
            message_id=message.id,
            category=category,
            intent=self.intent(category, text),
            priority=PRIORITY[category],
            needs_action=category not in (Category.BANK_NOTIFICATION, Category.GENERAL),
            needs_action_reason="",
            summary="",
            entities=entities,
            urls=urls,
        )
        self._describe(message, analysis, received)
        if guardrail and guardrail.findings:
            serious = [f for f in guardrail.findings if f.severity.value in ("high", "critical")]
            if serious:
                analysis.priority = Priority.HIGH
                analysis.caution = guardrail.user_warning
                analysis.unknowns.append("Whether the sender is genuine")
        found = ", ".join(f"{e.type}={e.value}" for e in entities) or "no entities"
        self.emit(ctx, "AGENT_COMPLETED", f"Detected {analysis.intent.lower()} ({category.value}); extracted {found}",
                  data={"category": category.value, "priority": analysis.priority.value, "needs_action": analysis.needs_action,
                        "entities": len(entities)})
        return analysis

    # ------------------------------------------------------------------ rules
    @staticmethod
    def classify(text: str) -> Category:
        scores = {cat: sum(1 for p in pats if re.search(p, text, re.IGNORECASE)) for cat, pats in CATEGORY_KEYWORDS.items()}
        best = max(scores.values())
        if best == 0:
            return Category.GENERAL
        for cat in TIE_ORDER:
            if scores[cat] == best:
                return cat
        return Category.GENERAL

    @staticmethod
    def intent(category: Category, text: str) -> str:
        lower = text.lower()
        if category == Category.BILL_DUE:
            return "Payment reminder"
        if category == Category.DEADLINE:
            return "Project submission deadline" if "project" in lower and "submit" in lower else "Deadline reminder"
        if category == Category.BANK_NOTIFICATION:
            return "Banking information"
        if category == Category.DELIVERY:
            return "Delivery notification"
        if category == Category.PERSONAL:
            return "Request to call" if "call" in lower else "Personal message"
        return "General message"

    def extract_entities(self, text: str, received: date) -> list[ExtractedEntity]:
        entities: list[ExtractedEntity] = []
        for m in AMOUNT_RE.finditer(text):
            entities.append(ExtractedEntity(type="amount", value=_fmt_amount(m.group(1), m.group(2)),
                                            evidence=_sentence_with(text, m.group(0)),
                                            normalized=m.group(2).replace(",", ""), certainty="explicit"))
        for regex, day_group, month_group in ((dates.DAY_MONTH_RE, 1, 2), (dates.MONTH_DAY_RE, 2, 1)):
            for m in regex.finditer(text):
                day, month = int(m.group(day_group)), dates.month_number(m.group(month_group))
                year = m.group(3)
                try:
                    resolved = date(int(year), month, day) if year else dates.next_day_month(day, month, received)
                except ValueError:
                    continue
                entities.append(ExtractedEntity(
                    type="date_phrase", value=m.group(0).strip(), evidence=_sentence_with(text, m.group(0)),
                    normalized=resolved.isoformat(), certainty="explicit" if year else "inferred",
                    note=None if year else f"The year is not stated; assumed {resolved.year} (the next {dates.short_date(resolved)} after the message date).",
                ))
        for m in DEADLINE_RE.finditer(text):
            weekday = dates.WEEKDAYS.index(m.group(2).lower())
            resolved = dates.next_weekday(weekday, received)
            entities.append(ExtractedEntity(
                type="deadline_phrase", value=m.group(0), evidence=_sentence_with(text, m.group(0)),
                normalized=resolved.isoformat(), certainty="inferred",
                note=f"{m.group(2).title()} taken as {dates.date_label(resolved)}, the next {m.group(2).title()} after the message was received. "
                     "The exact time is not stated.",
            ))
        for m in dates.RELATIVE_RE.finditer(text):
            word = m.group(1).lower()
            offset = {"today": 0, "tonight": 0, "tomorrow": 1, "day after tomorrow": 2, "yesterday": -1}[word]
            resolved = date.fromordinal(received.toordinal() + offset)
            today = self.clock.now().date()
            note = f"Relative to the day the message was received ({dates.date_label(received)})."
            if received != today and resolved == today:
                note = (f"The message was received on {dates.date_label(received)}, so '{word}' most likely means today, "
                        f"{dates.date_label(resolved)}.")
            entities.append(ExtractedEntity(type="relative_date", value=word, evidence=_sentence_with(text, m.group(0)),
                                            normalized=resolved.isoformat(), certainty="inferred", note=note))
        for m in dates.TIME_WINDOW_RE.finditer(text):
            start, end = dates.parse_clock(m.group(1)), dates.parse_clock(m.group(2))
            entities.append(ExtractedEntity(
                type="time_window", value=f"{m.group(1).upper()}–{m.group(2).upper()}", evidence=m.group(0),
                normalized=f"{start}-{end}" if start and end else None, certainty="explicit",
            ))
        return entities

    # ------------------------------------------------------------------ narrative
    def _describe(self, message: Message, a: MessageAnalysis, received: date) -> None:
        ent = {e.type: e for e in a.entities}
        amount, due, deadline = ent.get("amount"), ent.get("date_phrase"), ent.get("deadline_phrase")
        rel, window = ent.get("relative_date"), ent.get("time_window")
        items: list[UnderstandingItem] = [UnderstandingItem(label="Main intent", value=a.intent)]
        details = [f"From: {message.sender} via {message.source}, received {message.timestamp_label}."]
        unknowns: list[str] = []

        if a.category == Category.BILL_DUE:
            subject = "bill"
            m = re.search(r"(?i)your\s+([a-z]+\s+bill)", message.content)
            if m:
                subject = m.group(1).lower()
            a.summary = f"{message.sender}: {subject} of {amount.value if amount else 'an unstated amount'}" + (
                f" is due on {due.value}." if due else ".")
            a.needs_action_reason = "Payment is requested before the due date."
            if amount:
                items.append(UnderstandingItem(label="Amount", value=amount.value))
                details.append(f"Amount: {amount.value} — from \"{amount.evidence}\"")
            else:
                unknowns.append("Amount")
            if due:
                items.append(UnderstandingItem(label="Due date", value=f"{due.value} (year not stated)" if due.certainty == "inferred" else due.value))
                details.append(f"Due date: {due.value}. {due.note or ''}".strip())
            else:
                unknowns.append("Due date")
            items.append(UnderstandingItem(label="Required action", value="Pay before the due date"))
            unknowns += ["Year of the due date" if due and due.certainty == "inferred" else None, "Late fee or penalty",
                         "Payment method"]
        elif a.category == Category.DEADLINE:
            what = "project report" if "project report" in message.content.lower() else "the requested work"
            a.summary = f"{message.sender}: submit {what} {deadline.value if deadline else 'by the stated deadline'}."
            a.needs_action_reason = "Something must be submitted before a deadline."
            if deadline:
                items.append(UnderstandingItem(label="Due date", value=f"{deadline.value.capitalize()} ({dates.date_label(date.fromisoformat(deadline.normalized))})"))
                details.append(f"Deadline: \"{deadline.value}\". {deadline.note}")
            items.append(UnderstandingItem(label="Required action", value=f"Submit {what}"))
            unknowns += ["Exact time of the deadline", "Where or how to submit", "Whether it applies to you specifically"]
        elif a.category == Category.BANK_NOTIFICATION:
            a.summary = f"{message.sender}: your account statement is available" + (" with a link." if a.urls else ".")
            a.needs_action_reason = "Information only; the message does not ask you to do anything."
            if a.urls:
                items.append(UnderstandingItem(label="Link", value=a.urls[0]))
                details.append(f"Link in message: {a.urls[0]} — not opened; see the link safety check.")
            items.append(UnderstandingItem(label="Required action", value="None — information only"))
            unknowns += ["Whether the link is genuine (not verified)", "Which bank sent it"]
            a.caution = "Open statements in your official bank app. Never share an OTP or PIN."
        elif a.category == Category.DELIVERY:
            when = " ".join(x for x in [rel.value.capitalize() if rel else None, window.value if window else None] if x)
            a.summary = f"{message.sender}: parcel arriving {rel.value if rel else 'soon'}" + (f" between {window.value}." if window else ".")
            a.needs_action_reason = "Be available to receive the parcel."
            if when:
                items.append(UnderstandingItem(label="When", value=when))
            if rel:
                details.append(f"Date: \"{rel.value}\". {rel.note}")
            if window:
                details.append(f"Time window: {window.value} — from \"{window.evidence}\"")
            items.append(UnderstandingItem(label="Required action", value="Be available to receive the parcel"))
            unknowns += ["Courier or tracking number", "Exact time within the window"]
        elif a.category == Category.PERSONAL:
            a.summary = f"{message.sender} asked you to call when you are free."
            a.needs_action_reason = "The sender asked you to call."
            items.append(UnderstandingItem(label="Required action", value="Call them back when you are free"))
            unknowns += ["Reason for the call", "How urgent it is"]
        else:
            a.summary = f"Message from {message.sender}."
            a.needs_action_reason = "No specific request was detected."
            items.append(UnderstandingItem(label="Required action", value="None detected"))

        items.append(UnderstandingItem(label="Urgency", value=a.priority.value.capitalize()))
        a.unknowns = [u for u in unknowns if u]
        if a.unknowns:
            details.append("Not mentioned in the message: " + "; ".join(u.lower() for u in a.unknowns) + ".")
        a.understanding = items
        a.details = details
