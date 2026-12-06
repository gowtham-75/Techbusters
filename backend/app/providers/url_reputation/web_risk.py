"""Google Web Risk Lookup API adapter (optional).

Only the URL is sent to Google; the API key stays on the server. An empty response means
"no match in the threat lists", which is NOT proof of safety, so it maps to NO_THREAT_FOUND
(reported to users as UNVERIFIED).
"""

from __future__ import annotations

import httpx

from app.core.clock import Clock
from app.schemas.contracts import ReputationVerdict

WEB_RISK_ENDPOINT = "https://webrisk.googleapis.com/v1/uris:search"
THREAT_TYPES = ("MALWARE", "SOCIAL_ENGINEERING", "UNWANTED_SOFTWARE")


class GoogleWebRiskProvider:
    name = "google-web-risk"
    mock = False

    def __init__(self, api_key: str, timeout_seconds: float, clock: Clock, client: httpx.Client | None = None) -> None:
        self._api_key = api_key
        self._timeout = timeout_seconds
        self._clock = clock
        self._client = client or httpx.Client(timeout=timeout_seconds, follow_redirects=False)

    def check(self, url: str, hostname: str | None) -> ReputationVerdict:
        params: list[tuple[str, str]] = [("threatTypes", t) for t in THREAT_TYPES]
        params += [("uri", url)]
        response = self._client.get(WEB_RISK_ENDPOINT, params=params, headers={"X-Goog-Api-Key": self._api_key},
                                    timeout=self._timeout)
        response.raise_for_status()
        body = response.json()
        if not isinstance(body, dict):
            raise ValueError("Web Risk returned an invalid response")
        threat = body.get("threat")
        if threat is not None and (
            not isinstance(threat, dict) or not isinstance(threat.get("threatTypes"), list)
            or not threat["threatTypes"] or any(t not in THREAT_TYPES for t in threat["threatTypes"])
        ):
            raise ValueError("Web Risk returned invalid threat data")
        limitations = [
            "Google Web Risk checks known threat lists only; a URL not on a list is not proven safe.",
            "The page content behind the link was not fetched or inspected.",
        ]
        if threat:
            return ReputationVerdict(
                verdict="THREAT_FOUND",
                provider=self.name,
                mock=False,
                threat_types=list(threat.get("threatTypes", [])),
                checked_at=self._clock.now(),
                limitations=limitations,
            )

        return ReputationVerdict(
            verdict="NO_THREAT_FOUND",
            provider=self.name,
            mock=False,
            checked_at=self._clock.now(),
            limitations=limitations,
        )

    def close(self) -> None:
        self._client.close()
