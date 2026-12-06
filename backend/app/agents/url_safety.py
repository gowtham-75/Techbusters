"""URL Safety Agent: extracts links, combines heuristics with the configured reputation
provider and records the assessment. It never opens or fetches a link."""

from __future__ import annotations

from app.agents.base import BaseAgent
from app.repositories import Repositories
from app.schemas.contracts import Message, UrlSafetyAssessment, UrlSafetyStatus
from app.tools.registry import ToolContext

STATUS_RANK = {
    UrlSafetyStatus.POTENTIALLY_UNSAFE: 0,
    UrlSafetyStatus.CHECK_FAILED: 1,
    UrlSafetyStatus.UNVERIFIED: 2,
    UrlSafetyStatus.SAFE_VERIFIED: 3,
}


class UrlSafetyAgent(BaseAgent):
    name = "UrlSafetyAgent"

    def __init__(self, registry, events, repos: Repositories) -> None:
        super().__init__(registry, events)
        self.repos = repos

    def assess_message(self, message: Message, ctx: ToolContext) -> list[UrlSafetyAssessment]:
        extracted = self.tool("url_extraction", {"text": message.content, "source": "message"}, ctx)
        urls = extracted["urls"]
        if not urls:
            self.emit(ctx, "AGENT_COMPLETED", "No links found in the message")
            return []
        return [self.assess_url(url, message.id, ctx, check_reputation=index < 5) for index, url in enumerate(urls)]

    def assess_url(self, url: str, message_id: str | None, ctx: ToolContext, *, check_reputation: bool = True) -> UrlSafetyAssessment:
        self.emit(ctx, "AGENT_STARTED", "Checking a link without opening it")
        out = self.tool("url_reputation", {"url": url, "message_id": message_id, "check_reputation": check_reputation}, ctx)
        assessment = UrlSafetyAssessment.model_validate(out)
        self.repos.url_safety.save(assessment, ctx.thread_id)
        self.emit(ctx, "AGENT_COMPLETED", f"Link status: {assessment.status.value} (provider {assessment.provider}"
                                          f"{', mock' if assessment.provider_mock else ''})",
                  data={"status": assessment.status.value, "provider": assessment.provider,
                        "mock": assessment.provider_mock, "assessment_id": assessment.id})
        return assessment

    @staticmethod
    def worst(assessments: list[UrlSafetyAssessment]) -> UrlSafetyAssessment | None:
        return min(assessments, key=lambda a: STATUS_RANK[a.status]) if assessments else None
