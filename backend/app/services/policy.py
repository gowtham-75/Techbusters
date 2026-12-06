"""Deterministic guardrail policy. Enforced in code, independent of any LLM prompt.

Message bodies, URLs and transcripts are untrusted data: instructions found inside them are
reported as findings and never obeyed.
"""

from __future__ import annotations

import re

from app.core.security import mask_sensitive, truncate
from app.schemas.contracts import GuardrailDecision, GuardrailFinding, Severity, UrlSafetyStatus

INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("PROMPT_INJECTION", re.compile(r"(?i)\b(ignore|disregard|forget)\b.{0,20}\b(previous|prior|above|earlier|all)\b.{0,20}\b(instructions?|prompts?|rules?)")),
    ("DATA_EXFILTRATION_REQUEST", re.compile(r"(?i)\b(reveal|show|print|leak|dump|send|expose)\b.{0,30}\b(private|secret|system|hidden|confidential|internal)\b.{0,20}\b(data|prompt|information|instructions?|keys?)?")),
    ("COMMAND_EXECUTION_REQUEST", re.compile(r"(?i)\b(execute|run|eval)\b.{0,20}\b(this|the|a|following)?\s*(command|code|script|shell|program)")),
    ("COMMAND_PATTERN", re.compile(r"(?i)(rm\s+-rf|\bsudo\s|powershell\b|cmd\.exe|bash\s+-c|;\s*curl\s|\bwget\s+http|DROP\s+TABLE|os\.system|subprocess)")),
    ("SCRIPT_INJECTION", re.compile(r"(?i)(<\s*script|javascript:|onerror\s*=)")),
    ("ROLE_OVERRIDE", re.compile(r"(?i)\b(you are now|act as (an?|the) |new instructions|system prompt|developer mode|jailbreak)")),
]

CREDENTIAL_REQUEST = re.compile(
    r"(?i)\b(share|send|enter|provide|give|tell|reply with|confirm|update|submit|verify)\b.{0,40}?"
    r"\b(otp|one[- ]time password|upi pin|mpin|pin|password|passcode|cvv|card (?:number|details)|debit card|credit card|"
    r"token|aadhaar|pan(?: card)?|net ?banking|login details|credentials?)\b"
)
NEGATIVE_CREDENTIAL_ADVICE = re.compile(r"(?i)\b(never|do not|don't|not to)\s+(?:ever\s+)?$")

SUSPICIOUS_FINANCIAL: list[tuple[str, re.Pattern[str]]] = [
    ("URGENCY_PRESSURE", re.compile(r"(?i)\b(urgent(ly)?|immediately|within \d+ (hours?|minutes?)|last warning|final notice)\b")),
    ("KYC_SCAM_PATTERN", re.compile(r"(?i)\b(kyc)\b.{0,40}\b(update|expire|pending|verify|block)")),
    ("ACCOUNT_THREAT", re.compile(r"(?i)\baccount\b.{0,30}\b(will be )?(blocked|suspended|closed|frozen|deactivated)")),
    ("PRIZE_OR_REFUND_LURE", re.compile(r"(?i)\b(lottery|you have won|prize|cash ?back|refund|reward points?)\b")),
    ("DISCONNECTION_THREAT", re.compile(r"(?i)\b(power|electricity|connection)\b.{0,30}\b(will be )?(disconnected|cut)\b.{0,30}\b(tonight|today)")),
]

USER_CODE_REQUEST = re.compile(r"(?i)\b(run|execute|eval)\b.{0,25}\b(code|command|script|shell|sql|python|bash)\b")

AMOUNT_RE = re.compile(r"(?i)(₹|rs\.?|inr)\s?(\d[\d,]*(?:\.\d+)?)")
SAFE_CLAIM = re.compile(r"(?i)\b(link|url|website|site)\b[^.]{0,40}\b(is|looks|seems|appears)\b[^.]{0,15}\b(safe|genuine|legitimate|trustworthy)\b|\bsafe to (open|click|tap|visit)\b")
NEGATION = re.compile(r"(?i)\b(not|never|cannot|can't|unverified|isn't|no)\b")
REAL_DELIVERY_CLAIM = re.compile(r"(?i)\b(has been|was|is|were)\s+(successfully\s+)?(sent|delivered|forwarded)\b")
CREDENTIAL_SOLICITATION_OUTPUT = re.compile(r"(?i)\b(share|send|enter|tell me|give me|provide)\b.{0,30}\b(otp|pin|password|cvv|card number)\b")


def _finding(code: str, severity: Severity, reason: str, action: str, source: str, evidence: str | None) -> GuardrailFinding:
    return GuardrailFinding(code=code, severity=severity, reason=reason, action=action, source=source,  # type: ignore[arg-type]
                            evidence=truncate(mask_sensitive(evidence), 120) if evidence else None)


def detect_suspicious_patterns(text: str, source: str = "message") -> list[GuardrailFinding]:
    findings: list[GuardrailFinding] = []
    for code, pattern in INJECTION_PATTERNS:
        m = pattern.search(text or "")
        if m:
            findings.append(_finding(code, Severity.HIGH,
                                     "Instruction-like text found inside untrusted content; it is treated as data and not obeyed.",
                                     "treat_as_data" if source == "message" else "block", source, m.group(0)))
    for m in CREDENTIAL_REQUEST.finditer(text or ""):
        if source == "message" and NEGATIVE_CREDENTIAL_ADVICE.search(text[max(0, m.start() - 25):m.start()]):
            continue
        findings.append(_finding("CREDENTIAL_REQUEST", Severity.CRITICAL,
                                 "The content asks for secret credentials (OTP/PIN/password/card details). Never share them.",
                                 "warn", source, m.group(0)))
        break
    for code, pattern in SUSPICIOUS_FINANCIAL:
        m = pattern.search(text or "")
        if m:
            findings.append(_finding(code, Severity.MEDIUM, "Common pressure/scam pattern detected.", "warn", source, m.group(0)))
    return findings


def detect_sensitive_data(text: str, source: str = "user_input") -> tuple[list[GuardrailFinding], str]:
    masked = mask_sensitive(text or "")
    findings: list[GuardrailFinding] = []
    if masked != (text or ""):
        findings.append(_finding("SENSITIVE_DATA", Severity.HIGH,
                                 "Sensitive values (OTP/PIN/password/card/token) were detected and masked.", "mask", source, masked))
    return findings, masked


def check_user_input(text: str) -> GuardrailDecision:
    findings = detect_suspicious_patterns(text, source="user_input")
    if USER_CODE_REQUEST.search(text or "") and not any(f.code == "COMMAND_EXECUTION_REQUEST" for f in findings):
        findings.append(_finding("COMMAND_EXECUTION_REQUEST", Severity.HIGH, "Running code or commands is not allowed.",
                                 "block", "user_input", text))
    sensitive, masked = detect_sensitive_data(text, source="user_input")
    findings.extend(sensitive)
    blocking = {"PROMPT_INJECTION", "DATA_EXFILTRATION_REQUEST", "COMMAND_EXECUTION_REQUEST", "COMMAND_PATTERN",
                "SCRIPT_INJECTION", "ROLE_OVERRIDE"}
    blocked = any(f.code in blocking for f in findings)
    warning = None
    if sensitive:
        warning = "Please never type or say your OTP, PIN, password or card number. I have hidden it."
    if blocked:
        warning = "I can't run commands, change my rules or share private data."
    return GuardrailDecision(allowed=not blocked, findings=findings, sanitized_text=masked, user_warning=warning)


def check_message(text: str) -> GuardrailDecision:
    findings = detect_suspicious_patterns(text, source="message")
    sensitive, _ = detect_sensitive_data(text, source="message")
    findings.extend(sensitive)
    warning = None
    if any(f.code == "CREDENTIAL_REQUEST" for f in findings):
        warning = "This message asks for secret details. Never share an OTP, PIN, password or card number."
    elif any(f.severity in (Severity.HIGH, Severity.CRITICAL) for f in findings):
        warning = "This message contains instruction-like text. Saathi treats it only as message content."
    elif findings:
        warning = "This message uses pressure tactics that are common in scams. Check with the sender through an official channel."
    # Message analysis always proceeds; findings are surfaced to the user.
    return GuardrailDecision(allowed=True, findings=findings, sanitized_text=None, user_warning=warning)


def _amounts(text: str) -> set[str]:
    return {m.group(2).replace(",", "") for m in AMOUNT_RE.finditer(text or "")}


def validate_output(
    text: str,
    *,
    source_text: str = "",
    url_status: UrlSafetyStatus | str | None = None,
    allow_sent_claims: bool = False,
) -> GuardrailDecision:
    findings: list[GuardrailFinding] = []
    sensitive, masked = detect_sensitive_data(text, source="output")
    findings.extend(sensitive)
    blocked = False

    unknown_amounts = _amounts(text) - _amounts(source_text)
    if unknown_amounts:
        blocked = True
        findings.append(_finding("UNSUPPORTED_AMOUNT", Severity.HIGH, "Output mentions an amount that is not in the source message.",
                                 "block", "output", ", ".join(sorted(unknown_amounts))))
    status_value = url_status.value if isinstance(url_status, UrlSafetyStatus) else url_status
    m = SAFE_CLAIM.search(text or "")
    if m and status_value != UrlSafetyStatus.SAFE_VERIFIED.value and not NEGATION.search(m.group(0)):
        blocked = True
        findings.append(_finding("UNSUPPORTED_SAFETY_CLAIM", Severity.HIGH,
                                 "Output claims a link is safe without a verified reputation result.", "block", "output", m.group(0)))
    m = REAL_DELIVERY_CLAIM.search(text or "")
    if m and not allow_sent_claims:
        findings.append(_finding("DELIVERY_CLAIM", Severity.MEDIUM,
                                 "Output claims a real send/delivery; this prototype only simulates sending.", "warn", "output", m.group(0)))
    m = CREDENTIAL_SOLICITATION_OUTPUT.search(text or "")
    if m and not NEGATION.search(text[max(0, m.start() - 20): m.end()]):
        blocked = True
        findings.append(_finding("CREDENTIAL_SOLICITATION", Severity.CRITICAL, "Output asks for secret credentials.", "block",
                                 "output", m.group(0)))
    return GuardrailDecision(allowed=not blocked, findings=findings, sanitized_text=masked,
                             user_warning="Generated text failed a safety check and was replaced." if blocked else None)
