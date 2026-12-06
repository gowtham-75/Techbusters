"""URL reputation provider interface and mock implementation."""

from __future__ import annotations

from typing import Protocol

from app.core.clock import Clock
from app.schemas.contracts import ReputationVerdict

# Google's official Safe Browsing test host. Using it lets the POTENTIALLY_UNSAFE path be
# demonstrated without touching a real malicious site.
TEST_THREAT_HOSTS = {"testsafebrowsing.appspot.com"}


class UrlReputationProvider(Protocol):
    name: str
    mock: bool

    def check(self, url: str, hostname: str | None) -> ReputationVerdict: ...


class MockUrlReputationProvider:
    """Deterministic, offline reputation provider. It never claims a URL is safe."""

    name = "mock-url-reputation"
    mock = True

    def __init__(self, clock: Clock) -> None:
        self._clock = clock

    def check(self, url: str, hostname: str | None) -> ReputationVerdict:
        host = (hostname or "").lower()
        limitations = [
            "Mock reputation provider: no real threat database was queried.",
            "The mock can only return UNKNOWN (or a threat for Google's official test host); it never verifies a URL as safe.",
        ]
        if host in TEST_THREAT_HOSTS:
            return ReputationVerdict(
                verdict="THREAT_FOUND",
                provider=self.name,
                mock=True,
                threat_types=["SOCIAL_ENGINEERING"],
                checked_at=self._clock.now(),
                limitations=limitations,
            )
        return ReputationVerdict(
            verdict="UNKNOWN",
            provider=self.name,
            mock=True,
            checked_at=self._clock.now(),
            limitations=limitations,
        )
