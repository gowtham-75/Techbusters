"""Reminder Agent: turns date evidence into a reminder draft, asks for clarification when the
date/time is uncertain, applies spoken/typed revisions and validates the result. It never
saves anything; saving is the approval-protected `reminder_creation` tool."""

from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta

from app.agents.base import BaseAgent
from app.core.clock import Clock
from app.schemas.contracts import Category, Message, MessageAnalysis, ReminderDraft
from app.services import dates
from app.tools.registry import ToolContext

PART_OF_DAY = {"morning": "09:00", "noon": "12:00", "afternoon": "15:00", "evening": "18:00", "night": "20:00"}
_SHIFT_RE = re.compile(r"(?i)\b(one|a|1|two|2|three|3)?\s*days?\s+(earlier|before|later|after)\b")
_SHIFT_N = {"one": 1, "a": 1, "1": 1, "two": 2, "2": 2, "three": 3, "3": 3, None: 1}
_REMINDER_EDIT_RE = re.compile(
    r"(?i)\b(earlier|later|day before|tomorrow|today|tonight|morning|afternoon|evening|night|noon|"
    r"\d{1,2}(:\d{2})?\s*(am|pm)|at\s+\d{1,2}|monday|tuesday|wednesday|thursday|friday|saturday|sunday|"
    r"\d{1,2}\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)|"
    r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2}|"
    r"silent|speak|read aloud|don'?t speak|no voice|change\s+(the\s+)?title|set\s+(the\s+)?title|"
    r"update\s+(the\s+)?title|change\s+(the\s+)?date|set\s+(the\s+)?date|change\s+(the\s+)?time|"
    r"set\s+(the\s+)?time|reschedule|remind me to)\b"
)


def fmt_time(value: str | None) -> str:
    if not value:
        return ""
    hour, minute = (int(x) for x in value.split(":"))
    suffix = "AM" if hour < 12 else "PM"
    return f"{hour % 12 or 12}:{minute:02d} {suffix}"


def looks_like_reminder_edit(text: str) -> bool:
    return bool(_REMINDER_EDIT_RE.search(text or ""))


class ReminderAgent(BaseAgent):
    name = "ReminderAgent"

    def __init__(self, registry, events, clock: Clock) -> None:
        super().__init__(registry, events)
        self.clock = clock

    # ------------------------------------------------------------------ drafting
    def draft(self, message: Message, analysis: MessageAnalysis, ctx: ToolContext) -> ReminderDraft:
        self.emit(ctx, "AGENT_STARTED", "Reading date evidence for a reminder")
        now = self.clock.now()
        today = now.date()
        ent = {e.type: e for e in analysis.entities}
        amount = ent.get("amount")
        d = ReminderDraft(message_id=message.id, title=self._title(message, analysis))

        if analysis.category == Category.BILL_DUE and ent.get("date_phrase"):
            due_e = ent["date_phrase"]
            due = date.fromisoformat(due_e.normalized)
            d.due_phrase, d.due_date = due_e.value, due
            d.date, d.time = max(today, due - timedelta(days=1)), "09:00"
            d.evidence.append(due_e.evidence)
            if amount:
                d.evidence.append(f"Amount: {amount.value}")
            if due_e.note:
                d.assumptions.append(due_e.note)
            d.assumptions.append("Reminder set for the morning one day before the due date, so there is time to pay.")
        elif analysis.category == Category.DEADLINE and ent.get("deadline_phrase"):
            dl = ent["deadline_phrase"]
            due = date.fromisoformat(dl.normalized)
            d.due_phrase, d.due_date = dl.value, due
            d.date, d.time = max(today, due - timedelta(days=1)), "18:00"
            d.evidence.append(dl.evidence)
            if dl.note:
                d.assumptions.append(dl.note)
            d.assumptions.append("'Before Friday' is treated as: finish by the day before, so the reminder is the evening before.")
            d.ambiguities.append("The message does not say the exact time or how to submit.")
        elif analysis.category == Category.DELIVERY and ent.get("relative_date"):
            rel = ent["relative_date"]
            day = date.fromisoformat(rel.normalized)
            d.due_phrase, d.due_date = rel.value, day
            d.evidence.append(rel.evidence)
            if rel.note:
                d.assumptions.append(rel.note)
            window = ent.get("time_window")
            start, end = (window.normalized.split("-") if window and window.normalized else ("09:00", "18:00"))
            start_dt = datetime.combine(day, time.fromisoformat(start), tzinfo=now.tzinfo)
            end_dt = datetime.combine(day, time.fromisoformat(end), tzinfo=now.tzinfo)
            if start_dt - timedelta(minutes=30) > now:
                d.date, d.time = day, (start_dt - timedelta(minutes=30)).strftime("%H:%M")
                d.assumptions.append("Reminder set 30 minutes before the delivery window starts.")
            elif now < end_dt:
                nxt = (now + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
                d.date, d.time = day, nxt.strftime("%H:%M")
                d.needs_clarification = True
                label = window.value if window else "the delivery window"
                d.clarification_question = (f"The delivery window ({label}, {dates.date_label(day)}) has already started. "
                                            f"Should I remind you at {fmt_time(d.time)} today, or would you like a different time?")
                d.ambiguities.append("The delivery window has already started.")
            else:
                d.needs_clarification = True
                d.clarification_question = "The delivery window has already passed. What date and time should I use?"
                d.ambiguities.append("The delivery window has already passed.")
        elif analysis.category == Category.PERSONAL:
            evening = datetime.combine(today, time(19, 0), tzinfo=now.tzinfo)
            d.date = today if evening > now else today + timedelta(days=1)
            d.time = "19:00"
            d.needs_clarification = True
            d.clarification_question = (f"The message doesn't say when to call. Should I remind you "
                                        f"{'today' if d.date == today else 'tomorrow'} at 7:00 PM, or at another time?")
            d.ambiguities.append("No date or time is mentioned in the message.")
            d.evidence.append(message.content)
        else:
            d.date, d.time = today + timedelta(days=1), "09:00"
            d.needs_clarification = True
            d.clarification_question = "This message has no clear date. When would you like to be reminded?"
            d.ambiguities.append("No date is mentioned in the message.")

        d = self._finalise(d)
        self.emit(ctx, "AGENT_COMPLETED",
                  f"Reminder draft for {d.suggested_label or 'an unknown time'}"
                  + (" (needs clarification)" if d.needs_clarification else ""),
                  status="needs_clarification" if d.needs_clarification else "success",
                  data={"date": d.date.isoformat() if d.date else None, "time": d.time,
                        "needs_clarification": d.needs_clarification})
        return d

    # ------------------------------------------------------------------ revisions
    def revise(self, draft: ReminderDraft, instruction: str, ctx: ToolContext) -> tuple[ReminderDraft, bool]:
        """Apply a spoken/typed change like 'one day earlier' or 'at 6 pm'. Returns (draft, understood)."""
        text = (instruction or "").lower()
        today = self.clock.now().date()
        new_date, new_time, speak = draft.date, draft.time, draft.speak_aloud
        new_title = draft.title
        notes: list[str] = []

        title_match = re.search(
            r"(?i)\b(?:change|set|update)\s+(?:the\s+)?title\s+(?:to|as)\s+(.+)$|"
            r"\bremind\s+me\s+to\s+(.+)$", instruction.strip()
        )
        if title_match:
            value = (title_match.group(1) or title_match.group(2) or "").strip(" \t\r\n.!?\"'")
            if value:
                new_title = value[:120]
                notes.append("Changed the reminder title.")

        shift = _SHIFT_RE.search(text)
        if shift and new_date:
            n = _SHIFT_N.get(shift.group(1).lower() if shift.group(1) else None, 1)
            sign = -1 if shift.group(2).lower() in ("earlier", "before") else 1
            new_date = new_date + timedelta(days=sign * n)
            notes.append(f"Moved {n} day{'s' if n > 1 else ''} {'earlier' if sign < 0 else 'later'}.")
        elif re.search(r"\bday after tomorrow\b", text):
            new_date = today + timedelta(days=2)
            notes.append("Changed the date to the day after tomorrow.")
        elif re.search(r"\btomorrow\b", text):
            new_date = today + timedelta(days=1)
            notes.append("Changed the date to tomorrow.")
        elif re.search(r"\b(today|tonight)\b", text):
            new_date = today
            notes.append("Changed the date to today.")
        else:
            m = dates.DAY_MONTH_RE.search(text) or dates.MONTH_DAY_RE.search(text)
            if m:
                if m.re is dates.DAY_MONTH_RE:
                    day, month = int(m.group(1)), dates.month_number(m.group(2))
                else:
                    day, month = int(m.group(2)), dates.month_number(m.group(1))
                try:
                    new_date = date(int(m.group(3)), month, day) if m.group(3) else dates.next_day_month(day, month, today)
                    notes.append(f"Changed the date to {dates.date_label(new_date)}.")
                except ValueError:
                    notes.append("That date is not valid.")
            else:
                w = dates.WEEKDAY_RE.search(text)
                if w:
                    new_date = dates.next_weekday(dates.WEEKDAYS.index(w.group(2).lower()), today)
                    notes.append(f"Changed the date to {dates.date_label(new_date)}.")

        clock_value = dates.parse_clock(text)
        if clock_value is None:
            m = re.search(r"\bat\s+(\d{1,2})(?::(\d{2}))?\b(?!\s*(am|pm))", text)
            if m:
                hour = int(m.group(1))
                if 1 <= hour <= 7 or ("evening" in text or "night" in text) and hour < 12:
                    hour += 12  # "at 6" is read as 6 PM; noted as an assumption
                    notes.append("Assumed PM for the time.")
                if hour <= 23:
                    clock_value = f"{hour:02d}:{int(m.group(2) or 0):02d}"
        if clock_value is None:
            for word, value in PART_OF_DAY.items():
                if re.search(rf"\b{word}\b", text):
                    clock_value = value
                    break
        if clock_value:
            new_time = clock_value
            notes.append(f"Changed the time to {fmt_time(new_time)}.")

        if re.search(r"\b(silent|don'?t speak|do not speak|no voice|mute)\b", text):
            speak = False
            notes.append("Voice reading turned off.")
        elif re.search(r"\b(speak|read aloud|say it)\b", text):
            speak = True
            notes.append("Voice reading turned on.")

        understood = bool(notes)
        revised = draft.model_copy(update={
            "title": new_title, "date": new_date, "time": new_time, "speak_aloud": speak,
            "needs_clarification": False if understood else draft.needs_clarification,
            "clarification_question": None if understood else draft.clarification_question,
            "revision_note": " ".join(notes) if understood else "I couldn't understand that change.",
        })
        revised = self._finalise(revised)
        self.emit(ctx, "AGENT_COMPLETED", "Reminder revised: " + (" ".join(notes) if understood else "not understood"),
                  status="success" if understood else "needs_clarification")
        return revised, understood

    def apply_fields(self, draft: ReminderDraft, *, title: str | None = None, date_value: date | None = None,
                     time_value: str | None = None, speak_aloud: bool | None = None) -> ReminderDraft:
        update: dict = {}
        if title is not None:
            update["title"] = title.strip()[:120]
        if date_value is not None:
            update["date"] = date_value
        if time_value is not None:
            update["time"] = time_value
        if speak_aloud is not None:
            update["speak_aloud"] = speak_aloud
        if update.get("date") or update.get("time"):
            update.update(needs_clarification=False, clarification_question=None)
        return self._finalise(draft.model_copy(update=update))

    # ------------------------------------------------------------------ validation
    def validate(self, draft: ReminderDraft) -> list[str]:
        errors: list[str] = []
        now = self.clock.now()
        if not draft.title.strip():
            errors.append("The reminder needs a title.")
        if draft.date is None:
            errors.append("Please choose a date.")
        if draft.time is None or not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", draft.time or ""):
            errors.append("Please choose a valid time.")
        if draft.date and draft.time and not errors:
            when = datetime.combine(draft.date, time.fromisoformat(draft.time), tzinfo=now.tzinfo)
            if when <= now:
                errors.append("That date and time has already passed. Please choose a later time.")
            elif when > now + timedelta(days=366):
                errors.append("Reminders can be set at most one year ahead.")
        if draft.due_date and draft.date and draft.date > draft.due_date:
            errors.append(f"The reminder is after the due date ({dates.date_label(draft.due_date)}).")
        return errors

    def _finalise(self, draft: ReminderDraft) -> ReminderDraft:
        label = f"{dates.date_label(draft.date)} at {fmt_time(draft.time)}" if draft.date and draft.time else None
        return draft.model_copy(update={"suggested_label": label, "validation_errors": self.validate(draft)})

    @staticmethod
    def _title(message: Message, analysis: MessageAnalysis) -> str:
        ent = {e.type: e for e in analysis.entities}
        if analysis.category == Category.BILL_DUE:
            m = re.search(r"(?i)your\s+([a-z]+)\s+bill", message.content)
            subject = f"{m.group(1).lower()} bill" if m else "bill"
            return f"Pay {subject}" + (f" – {ent['amount'].value}" if "amount" in ent else "")
        if analysis.category == Category.DEADLINE:
            return "Submit project report" if "project" in message.content.lower() else "Deadline: " + message.sender
        if analysis.category == Category.DELIVERY:
            window = ent.get("time_window")
            return "Parcel delivery" + (f" ({window.value})" if window else "")
        if analysis.category == Category.PERSONAL:
            return f"Call {message.sender}" if "call" in message.content.lower() else f"Reply to {message.sender}"
        return f"Check message from {message.sender}"
