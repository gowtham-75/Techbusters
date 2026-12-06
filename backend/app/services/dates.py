"""Date reasoning anchored to an injectable clock. Never invents certainty: every inferred
value carries a note explaining the assumption."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta

MONTHS = {
    m: i
    for i, m in enumerate(
        ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"],
        start=1,
    )
}
MONTH_ABBR = {k[:3]: v for k, v in MONTHS.items()}
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
WEEKDAY_ABBR = {d[:3]: i for i, d in enumerate(WEEKDAYS)}

DAY_MONTH_RE = re.compile(r"(?i)\b(\d{1,2})(?:st|nd|rd|th)?\s+(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b(?:,?\s+(\d{4}))?")
MONTH_DAY_RE = re.compile(r"(?i)\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+(\d{1,2})(?:st|nd|rd|th)?\b(?:,?\s+(\d{4}))?")
WEEKDAY_RE = re.compile(r"(?i)\b(by|before|on|until|till|next|this)?\s*(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b")
RELATIVE_RE = re.compile(r"(?i)\b(today|tonight|tomorrow|day after tomorrow|yesterday)\b")
TIME_RE = re.compile(r"(?i)\b(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)")
TIME_WINDOW_RE = re.compile(
    r"(?i)\bbetween\s+(\d{1,2}(?::\d{2})?\s*(?:am|pm))\s+(?:and|to|-|–)\s+(\d{1,2}(?::\d{2})?\s*(?:am|pm))"
)
CLOCK_LABEL_RE = re.compile(r"(?i)^\s*\d{1,2}:\d{2}\s*(am|pm)?\s*$")


def month_number(token: str) -> int:
    return MONTH_ABBR[token.lower()[:3]]


def receipt_date(timestamp_label: str, now: datetime) -> date:
    """Resolve a display label (\"10:42 AM\", \"Yesterday\", \"Monday\") to the date it was received."""
    today = now.date()
    label = (timestamp_label or "").strip().lower()
    if not label or CLOCK_LABEL_RE.match(label) or label == "today":
        return today
    if label == "yesterday":
        return today - timedelta(days=1)
    key = label[:3]
    if key in WEEKDAY_ABBR:
        delta = (today.weekday() - WEEKDAY_ABBR[key]) % 7 or 7
        return today - timedelta(days=delta)
    return today


def next_day_month(day: int, month: int, reference: date) -> date:
    candidate = date(reference.year, month, day)
    if candidate < reference:
        candidate = date(reference.year + 1, month, day)
    return candidate


def next_weekday(weekday: int, reference: date) -> date:
    delta = (weekday - reference.weekday()) % 7 or 7
    return reference + timedelta(days=delta)


def parse_clock(text: str) -> str | None:
    m = TIME_RE.search(text or "")
    if not m:
        return None
    hour = int(m.group(1)) % 12
    minute = int(m.group(2) or 0)
    if m.group(3).lower().startswith("p"):
        hour += 12
    if hour > 23 or minute > 59:
        return None
    return f"{hour:02d}:{minute:02d}"


def parse_24h(text: str) -> str | None:
    m = re.search(r"\b([01]?\d|2[0-3])[:.]([0-5]\d)\b", text or "")
    if m:
        return f"{int(m.group(1)):02d}:{m.group(2)}"
    return parse_clock(text)


def date_label(value: date) -> str:
    return value.strftime("%a, %d %b %Y").replace(" 0", " ")


def short_date(value: date) -> str:
    return f"{value.day} {value.strftime('%B')}"
