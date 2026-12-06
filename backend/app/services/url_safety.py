"""URL safety: extraction, safe parsing, heuristic indicators, cached reputation lookup.

The service never fetches or opens URLs. Absence of indicators is never treated as proof of
safety: SAFE_VERIFIED requires a trusted provider's positive verdict.
"""

from __future__ import annotations

import ipaddress
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from urllib.parse import urlsplit, urlunsplit

from app.core.clock import Clock
from app.core.logging import get_logger
from app.core.security import new_id
from app.providers.url_reputation.base import UrlReputationProvider
from app.schemas.contracts import (
    ParsedUrl,
    ReputationVerdict,
    Severity,
    UrlIndicator,
    UrlSafetyAssessment,
    UrlSafetyStatus,
)

logger = get_logger(__name__)

_URL_RE = re.compile(
    r"(?i)\b(?:[a-z][a-z0-9+.-]*://|javascript:|data:|file:|www\.)[^\s<>\"'`]*"
    r"|(?<![@\w.])(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+(?:com|org|net|in|co|io|app|dev|bank|gov|uk|ly|xyz|info)"
    r"(?::\d+)?(?:[/?#][^\s<>\"'`]*)?(?![a-z0-9-]|\.[a-z0-9])"
)

SHORTENERS = {
    "bit.ly", "tinyurl.com", "t.co", "goo.gl", "is.gd", "cutt.ly", "rb.gy", "ow.ly", "shorturl.at",
    "buff.ly", "rebrand.ly", "t.ly", "tiny.cc", "s.id",
}
MULTI_PART_SUFFIXES = {"co.in", "gov.in", "ac.in", "org.in", "net.in", "nic.in", "co.uk", "org.uk", "com.au"}
RESERVED_DOMAINS = {"example.com", "example.net", "example.org"}
RESERVED_TLDS = {"test", "example", "invalid", "localhost"}
BRAND_DOMAINS: dict[str, set[str]] = {
    "sbi": {"sbi.co.in", "onlinesbi.sbi", "sbi.bank.in"},
    "hdfc": {"hdfcbank.com", "hdfc.com"},
    "icici": {"icicibank.com"},
    "axis": {"axisbank.com"},
    "kotak": {"kotak.com"},
    "paytm": {"paytm.com"},
    "phonepe": {"phonepe.com"},
    "amazon": {"amazon.in", "amazon.com"},
    "google": {"google.com", "google.co.in"},
    "uidai": {"uidai.gov.in"},
    "incometax": {"incometax.gov.in"},
    "npci": {"npci.org.in"},
}
CREDENTIAL_PATH_WORDS = ("login", "signin", "sign-in", "verify", "kyc", "otp", "password", "unlock", "reactivate",
                         "update-account", "confirm-account", "wallet")
LEET = str.maketrans({"0": "o", "1": "l", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a"})


def extract_urls(text: str) -> list[str]:
    found: list[str] = []
    for match in _URL_RE.findall(text or ""):
        url = match.rstrip(".,;:!?'\"")
        for opening, closing in (("(", ")"), ("[", "]"), ("{", "}")):
            while url.endswith(closing) and url.count(closing) > url.count(opening):
                url = url[:-1]
        if url and url not in found:
            found.append(url)
    return found


def registered_domain(host: str) -> str:
    labels = host.split(".")
    if len(labels) >= 3 and ".".join(labels[-2:]) in MULTI_PART_SUFFIXES:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:]) if len(labels) >= 2 else host


def parse_url(raw: str) -> ParsedUrl:
    candidate = raw.strip()
    if len(candidate) > 2048 or re.search(r"[\x00-\x20\x7f\\]", candidate):
        return ParsedUrl(original=raw, valid=False, error="The link is too long or contains ambiguous whitespace or backslashes")
    if (candidate.lower().startswith("www.")
            or re.match(r"(?i)^[a-z0-9.-]+\.[a-z]{2,}(?::\d+)?(?:[/?#]|$)", candidate)
            or not re.match(r"(?i)^[a-z][a-z0-9+.-]*:", candidate)):
        candidate = "https://" + candidate
    try:
        parts = urlsplit(candidate)
        scheme = (parts.scheme or "").lower()
        if scheme not in {"http", "https"}:
            return ParsedUrl(original=raw, valid=False, error="Only http and https links are supported")
        host = (parts.hostname or "").lower().rstrip(".")
        if not host:
            return ParsedUrl(original=raw, valid=False, error="The link has no hostname")
        if parts.username is not None or parts.password is not None:
            return ParsedUrl(original=raw, valid=False, error="The link contains user information that can hide its destination")
        host = host.encode("idna").decode("ascii")
        if "%" in host:
            return ParsedUrl(original=raw, valid=False, error="Encoded hostnames cannot be verified")
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
            if len(host) > 253 or not re.fullmatch(r"(?i)[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?", host) or any(
                not label or len(label) > 63 or label.startswith("-") or label.endswith("-") for label in host.split(".")
            ):
                return ParsedUrl(original=raw, valid=False, error="The hostname is invalid")
        port = parts.port
        if port == 0:
            return ParsedUrl(original=raw, valid=False, error="Port zero is not a supported HTTP destination")
        netloc_host = f"[{host}]" if address and address.version == 6 else host
        if port and not ((scheme == "http" and port == 80) or (scheme == "https" and port == 443)):
            netloc_host = f"{netloc_host}:{port}"
        normalized = urlunsplit((scheme, netloc_host, parts.path or "/", parts.query, ""))
        return ParsedUrl(
            original=raw,
            normalized=normalized,
            scheme=scheme,
            hostname=host,
            registered_domain=registered_domain(host),
            path=parts.path or "/",
        )
    except (ValueError, UnicodeError) as exc:
        return ParsedUrl(original=raw, valid=False, error=f"Could not parse the link: {exc}")


def heuristic_indicators(raw: str, parsed: ParsedUrl) -> list[UrlIndicator]:
    indicators: list[UrlIndicator] = []
    if not parsed.valid or not parsed.hostname:
        code = "USERINFO_IN_URL" if "user information" in (parsed.error or "") else "INVALID_URL"
        return [UrlIndicator(code=code, severity=Severity.HIGH if code == "USERINFO_IN_URL" else Severity.INFO,
                             description=parsed.error or "Invalid link")]
    host = parsed.hostname
    reg = parsed.registered_domain or host
    try:
        split = urlsplit(raw if "://" in raw else "http://" + raw)
    except ValueError:
        split = None

    if parsed.scheme == "http":
        indicators.append(UrlIndicator(code="NO_HTTPS", severity=Severity.MEDIUM,
                                       description="The link does not use HTTPS, so the connection is not encrypted."))
    else:
        indicators.append(UrlIndicator(code="HTTPS_PRESENT", severity=Severity.INFO,
                                       description="The link uses HTTPS. This encrypts the connection but does not prove the website is genuine."))
    try:
        ipaddress.ip_address(host.strip("[]"))
        indicators.append(UrlIndicator(code="IP_ADDRESS_HOST", severity=Severity.HIGH,
                                       description="The link points to a raw IP address instead of a named website."))
    except ValueError:
        pass
    if split is not None and "@" in (split.netloc or ""):
        indicators.append(UrlIndicator(code="USERINFO_IN_URL", severity=Severity.HIGH,
                                       description="The link contains '@', which can hide the real destination."))
    if any(label.startswith("xn--") for label in host.split(".")):
        indicators.append(UrlIndicator(code="PUNYCODE_HOST", severity=Severity.HIGH,
                                       description="The hostname uses encoded international characters that can imitate other sites."))
    if reg in SHORTENERS or host in SHORTENERS:
        indicators.append(UrlIndicator(code="URL_SHORTENER", severity=Severity.MEDIUM,
                                       description="The link uses a URL shortener, which hides the real destination."))
    if split is not None and split.port and split.port not in (80, 443):
        indicators.append(UrlIndicator(code="NON_STANDARD_PORT", severity=Severity.MEDIUM,
                                       description=f"The link uses an unusual port ({split.port})."))
    sub_labels = host[: -len(reg)].strip(".").split(".") if host != reg else []
    if len([s for s in sub_labels if s]) >= 3:
        indicators.append(UrlIndicator(code="MANY_SUBDOMAINS", severity=Severity.MEDIUM,
                                       description="The hostname has many sub-parts, a pattern often used to look like a trusted site."))
    folded = host.translate(LEET).replace("-", "")
    for brand, official in BRAND_DOMAINS.items():
        if brand in folded and reg not in official:
            indicators.append(UrlIndicator(code="BRAND_LOOKALIKE", severity=Severity.HIGH,
                                           description=f"The hostname mentions '{brand}' but is not its official domain."))
            break
    path = (parsed.path or "").lower()
    hits = [w for w in CREDENTIAL_PATH_WORDS if w in path]
    if hits:
        indicators.append(UrlIndicator(code="CREDENTIAL_KEYWORDS", severity=Severity.MEDIUM,
                                       description=f"The link path contains words often used in login/verification scams ({', '.join(hits)})."))
    if "%" in host:
        indicators.append(UrlIndicator(code="ENCODED_HOST", severity=Severity.HIGH,
                                       description="The hostname contains encoded characters."))
    if len(raw) > 120:
        indicators.append(UrlIndicator(code="LONG_URL", severity=Severity.LOW, description="The link is unusually long."))
    tld = host.rsplit(".", 1)[-1]
    if reg in RESERVED_DOMAINS or tld in RESERVED_TLDS:
        indicators.append(UrlIndicator(code="RESERVED_DEMO_DOMAIN", severity=Severity.INFO,
                                       description=f"{reg} is a reserved demonstration domain, not a real bank website."))
    return indicators


def has_strong_indicators(indicators: list[UrlIndicator]) -> bool:
    high = sum(1 for i in indicators if i.severity in (Severity.HIGH, Severity.CRITICAL))
    medium = sum(1 for i in indicators if i.severity == Severity.MEDIUM)
    return high >= 1 or medium >= 2


RECOMMENDATIONS = {
    UrlSafetyStatus.SAFE_VERIFIED: "A trusted reputation provider reported this link as safe within its scope. Still never share OTPs or PINs.",
    UrlSafetyStatus.POTENTIALLY_UNSAFE: "Do not open this link. If you need the service, open the official app or type the official address yourself.",
    UrlSafetyStatus.UNVERIFIED: "This link has not been verified. It is safer to open your official app or type the official website yourself instead of tapping the link.",
    UrlSafetyStatus.CHECK_FAILED: "The safety check could not be completed. Do not open the link until it can be checked; use the official app instead.",
}


class UrlSafetyService:
    def __init__(self, provider: UrlReputationProvider, clock: Clock, timeout_seconds: float, cache_ttl_seconds: int) -> None:
        self.provider = provider
        self._clock = clock
        self._timeout = timeout_seconds
        self._ttl = cache_ttl_seconds
        self._cache: dict[str, tuple[float, ReputationVerdict]] = {}
        self._lock = threading.Lock()
        self._pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="url-reputation")
        self._slots = threading.BoundedSemaphore(4)

    # -------------------------------------------------------------- reputation
    def lookup(self, normalized_url: str, hostname: str | None) -> tuple[ReputationVerdict | None, str | None]:
        """Return (verdict, error). Cached per normalized URL; enforced timeout."""
        parts = urlsplit(normalized_url)
        host = (hostname or "").lower()
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
        if (not host or "." not in host or host.endswith((".localhost", ".local", ".internal"))
                or host.rsplit(".", 1)[-1] in RESERVED_TLDS
                or (address is not None and not address.is_global)
                or re.fullmatch(r"(?:0x[0-9a-f]+|\d+)(?:\.(?:0x[0-9a-f]+|\d+))*", host)):
            return None, "Local, private or ambiguous destinations are not submitted to reputation services"
        if not self.provider.mock and parts.query:
            return None, "Reputation lookup was skipped to avoid sharing query parameters that may contain private data"
        now = time.monotonic()
        with self._lock:
            cached = self._cache.get(normalized_url)
            if cached and cached[0] > now:
                return cached[1].model_copy(update={"cached": True}), None
        if not self._slots.acquire(blocking=False):
            logger.warning("URL reputation capacity exceeded")
            return None, "Reputation service is busy; verification is inconclusive"
        future = self._pool.submit(self.provider.check, normalized_url, hostname)
        future.add_done_callback(lambda _: self._slots.release())
        try:
            verdict = future.result(timeout=self._timeout)
        except FutureTimeout:
            future.cancel()
            logger.warning("URL reputation check timed out")
            return None, f"Reputation check timed out after {self._timeout:g}s"
        except Exception as exc:  # noqa: BLE001 - provider boundary
            logger.warning("URL reputation provider failed", extra={"error_type": type(exc).__name__})
            return None, f"Reputation provider error ({type(exc).__name__})"
        with self._lock:
            if len(self._cache) >= 1024:
                self._cache.clear()
            self._cache[normalized_url] = (now + self._ttl, verdict)
        return verdict, None

    def clear_cache(self) -> None:
        with self._lock:
            self._cache.clear()

    def close(self) -> None:
        self._pool.shutdown(wait=True, cancel_futures=True)
        close = getattr(self.provider, "close", None)
        if close:
            close()

    # -------------------------------------------------------------- combine
    def combine(
        self,
        *,
        url: str,
        parsed: ParsedUrl,
        indicators: list[UrlIndicator],
        verdict: ReputationVerdict | None,
        error: str | None,
        message_id: str | None,
    ) -> UrlSafetyAssessment:
        strong = has_strong_indicators(indicators)
        evidence: list[str] = []
        limitations: list[str] = ["The link was not opened or fetched; only the address and reputation data were checked."]
        provider = verdict.provider if verdict else getattr(self.provider, "name", "unknown")
        provider_mock = verdict.mock if verdict else bool(getattr(self.provider, "mock", True))

        if verdict is not None:
            limitations.extend(verdict.limitations)
            evidence.append(f"Reputation provider '{verdict.provider}' returned {verdict.verdict}"
                            + (" (cached)" if verdict.cached else "") + ".")
            if verdict.threat_types:
                evidence.append("Threat types: " + ", ".join(verdict.threat_types))
        if error:
            evidence.append(error)
        for ind in indicators:
            if ind.severity != Severity.INFO:
                evidence.append(f"{ind.code}: {ind.description}")

        if verdict is not None and verdict.verdict == "THREAT_FOUND":
            status = UrlSafetyStatus.POTENTIALLY_UNSAFE
        elif strong:
            status = UrlSafetyStatus.POTENTIALLY_UNSAFE
        elif error or not parsed.valid:
            status = UrlSafetyStatus.CHECK_FAILED
        elif verdict is not None and verdict.verdict == "VERIFIED_SAFE" and not provider_mock:
            if any(i.severity in (Severity.MEDIUM, Severity.HIGH, Severity.CRITICAL) for i in indicators):
                status = UrlSafetyStatus.UNVERIFIED
                limitations.append("The provider result conflicts with local suspicious indicators; verification is inconclusive.")
            else:
                status = UrlSafetyStatus.SAFE_VERIFIED
        else:
            status = UrlSafetyStatus.UNVERIFIED
            if verdict is not None and verdict.verdict == "NO_THREAT_FOUND":
                limitations.append("No threat match was found, but that is not a positive safety verification.")

        return UrlSafetyAssessment(
            id=new_id("urlcheck"),
            message_id=message_id,
            url=url,
            normalized_url=parsed.normalized,
            hostname=parsed.hostname,
            status=status,
            provider=provider,
            provider_mock=provider_mock,
            provider_verdict=verdict.verdict if verdict else None,
            checked_at=verdict.checked_at if verdict else self._clock.now(),
            indicators=indicators,
            evidence=evidence,
            limitations=limitations,
            recommendation=RECOMMENDATIONS[status],
        )
