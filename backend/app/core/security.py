"""Security helpers: sensitive-value masking, payload hashing, identifiers."""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from typing import Any

_MASK = "[REDACTED]"

_SECRET_WORDS = r"otp|one[- ]time password|upi pin|mpin|pin|cvv|cvc|password|passcode|pwd"

# Order matters: most specific patterns first. Values must follow an explicit separator or
# contain a digit, so safety advice such as "never share your PIN with anyone" stays readable.
_SENSITIVE_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(rf"(?i)\b({_SECRET_WORDS})\b(\s*[:=]\s*)(\S{{3,}})"), r"\1\2" + _MASK),
    (
        re.compile(rf"(?i)\b({_SECRET_WORDS})\b(\s*(?:is|-)?\s*)((?=[A-Za-z@#$%^&*!_\-]*\d)[A-Za-z0-9@#$%^&*!_\-]{{3,}})"),
        r"\1\2" + _MASK,
    ),
    (re.compile(r"\b(?:\d[ -]?){12,18}\d\b"), _MASK),
    (re.compile(r"(?i)\b(bearer|token|api[_-]?key|secret)\b(\s*[:=]?\s*)([A-Za-z0-9._\-]{8,})"), r"\1\2" + _MASK),
    (re.compile(r"\b[A-Za-z0-9_\-]{32,}\b"), _MASK),
    (re.compile(r"(?i)\b(code)\b(\s*(?:is|:)?\s*)(\d{4,8})\b"), r"\1\2" + _MASK),
]


def mask_sensitive(text: str | None) -> str:
    """Mask OTPs, PINs, passwords, card numbers and tokens. Safe for logs and API responses."""
    if not text:
        return text or ""
    masked = text
    for pattern, repl in _SENSITIVE_PATTERNS:
        masked = pattern.sub(repl, masked)
    return masked


def mask_data(value: Any) -> Any:
    if isinstance(value, str):
        return mask_sensitive(value)
    if isinstance(value, dict):
        return {k: mask_data(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [mask_data(v) for v in value]
    return value


def canonical_json(payload: Any) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def payload_hash(payload: Any) -> str:
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:16]}"


def truncate(text: str, limit: int = 160) -> str:
    text = text or ""
    return text if len(text) <= limit else text[: limit - 1] + "…"
