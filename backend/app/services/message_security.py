"""Combine evidence-backed message rules, contextual AI hints and URL reputation.

AI may raise caution, but cannot verify a destination or override stronger evidence.
"""

from __future__ import annotations

import re

from app.schemas.contracts import (
    ContextSecurityFinding,
    MessageSecurityAssessment,
    ScamCategory,
    Severity,
    UrlSafetyAssessment,
    UrlSafetyStatus,
)
from app.services.policy import detect_suspicious_patterns

TITLES = {
    ScamCategory.NO_OBVIOUS_THREAT: "No Obvious Threat Detected",
    ScamCategory.SUSPICIOUS: "Suspicious Message",
    ScamCategory.POTENTIAL_SCAM: "Potential Scam / Phishing",
    ScamCategory.MALICIOUS_LINK: "Malicious Link Detected",
    ScamCategory.UNABLE_TO_VERIFY: "Unable to Verify",
}
PRECAUTIONS = [
    "Do not share an OTP, PIN, password, card details or personal information.",
    "Verify requests through the official app or a phone number you already trust, not details in this message.",
]
REASONS = {
    "CREDENTIAL_REQUEST": "The message requests credentials or sensitive information.",
    "URGENCY_PRESSURE": "The sender pressures you to act quickly.",
    "ACCOUNT_THREAT": "The message threatens to block or suspend an account.",
    "KYC_SCAM_PATTERN": "The message uses an account-verification or KYC pressure pattern.",
    "PRIZE_OR_REFUND_LURE": "The message uses a prize, reward or refund lure.",
    "DISCONNECTION_THREAT": "The message threatens an immediate service disconnection.",
}
PAYMENT_LURE = re.compile(
    r"(?i)\b(pay|transfer|deposit|send money|processing fee|advance fee)\b.{0,80}"
    r"\b(prize|reward|lottery|refund|job|gift|unlock)\b|"
    r"\b(prize|reward|lottery|refund|job|gift)\b.{0,80}\b(pay|fee|deposit|transfer)\b"
)
REMOTE_ACCESS = re.compile(r"(?i)\b(install|download|allow|enable)\b.{0,50}\b(anydesk|teamviewer|remote access|screen shar(?:e|ing))\b")
PAYMENT_REQUEST = re.compile(r"(?i)\b(transfer|send money|pay|deposit)\b")
IMPERSONATION = re.compile(r"(?i)\b(new number|lost my phone|police|arrest|government)\b")


def assess_message_security(
    text: str,
    links: list[UrlSafetyAssessment],
    contextual: ContextSecurityFinding | None = None,
    contextual_status: str = "not_requested",
) -> MessageSecurityAssessment:
    findings = detect_suspicious_patterns(text)
    codes = {f.code for f in findings}
    reasons = [reason for code, reason in REASONS.items() if code in codes]
    strong = "CREDENTIAL_REQUEST" in codes or bool(PAYMENT_LURE.search(text) or REMOTE_ACCESS.search(text))
    if PAYMENT_LURE.search(text):
        reasons.append("Payment is requested in connection with a prize, refund or other lure.")
    if REMOTE_ACCESS.search(text):
        reasons.append("The message requests remote access or screen sharing.")
    if PAYMENT_REQUEST.search(text) and IMPERSONATION.search(text):
        strong = True
        reasons.append("A payment request is combined with possible impersonation or an authority threat.")
    if any(f.severity in (Severity.HIGH, Severity.CRITICAL) and f.code != "CREDENTIAL_REQUEST" for f in findings):
        reasons.append("The message contains instruction-like text that is treated as untrusted data.")
    pressure = bool(codes & {"URGENCY_PRESSURE", "ACCOUNT_THREAT", "KYC_SCAM_PATTERN", "DISCONNECTION_THREAT"})
    lure = "PRIZE_OR_REFUND_LURE" in codes
    strong = strong or (pressure and (bool(links) or lure)) or (lure and bool(links))
    suspicious_links = [link for link in links if link.status == UrlSafetyStatus.POTENTIALLY_UNSAFE
                        or any(i.severity in (Severity.MEDIUM, Severity.HIGH, Severity.CRITICAL) for i in link.indicators)]
    for link in suspicious_links:
        reasons.extend(i.description for i in link.indicators
                       if i.severity in (Severity.MEDIUM, Severity.HIGH, Severity.CRITICAL))
    limitations = [
        "This assessment is not a guarantee of safety or proof of the sender's identity.",
        "Links are never opened; redirect destinations and page content are not inspected.",
    ]
    if contextual_status != "available":
        limitations.append("Contextual AI analysis is unavailable; local rules and available URL evidence were used.")
    ai_risk = "UNKNOWN"
    if contextual and contextual.evidence and contextual.evidence.casefold() in text.casefold():
        ai_risk = contextual.risk
        if ai_risk in ("SUSPICIOUS", "POTENTIAL_SCAM"):
            reasons.append("Contextual AI identified a possible social-engineering request; this is not a verified threat.")
    elif contextual and contextual.risk not in ("UNKNOWN", "NO_OBVIOUS_THREAT"):
        limitations.append("The AI finding was ignored because its evidence was not present in the message.")
    if contextual and contextual.risk == "UNKNOWN" and not reasons and not links:
        limitations.append("The contextual AI assessment was inconclusive.")
    if any(link.provider_verdict == "THREAT_FOUND" and not link.provider_mock for link in links):
        category = ScamCategory.MALICIOUS_LINK
        reasons.insert(0, "The reputation service identified a known threat destination.")
    elif strong or ai_risk == "POTENTIAL_SCAM":
        category = ScamCategory.POTENTIAL_SCAM
    elif reasons or suspicious_links or ai_risk == "SUSPICIOUS":
        category = ScamCategory.SUSPICIOUS
    elif not text.strip() or (contextual is not None and contextual.risk == "UNKNOWN") or any(
        link.status != UrlSafetyStatus.SAFE_VERIFIED for link in links
    ):
        category = ScamCategory.UNABLE_TO_VERIFY
        reasons.append("There is insufficient information or at least one link has not been verified.")
    else:
        category = ScamCategory.NO_OBVIOUS_THREAT
    precautions = (["Do not open the links, reply with sensitive details or make a payment based on this message."]
                   + PRECAUTIONS if category != ScamCategory.NO_OBVIOUS_THREAT else
                   ["Continue to verify unexpected requests independently."])
    return MessageSecurityAssessment(
        category=category, title=TITLES[category], reasons=list(dict.fromkeys(reasons)),
        precautions=precautions, limitations=limitations, links=links, contextual_status=contextual_status,
        contextual_finding=contextual,
    )
