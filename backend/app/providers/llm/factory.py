from __future__ import annotations

from app.core.config import Settings
from app.core.logging import get_logger
from app.providers.llm.base import LLMProvider
from app.providers.llm.mock import MockLLMProvider

logger = get_logger(__name__)


def build_llm_provider(settings: Settings) -> LLMProvider:
    if settings.llm_provider == "gemini":
        if not settings.gemini_enabled:
            logger.warning("LLM_PROVIDER=gemini but GEMINI_API_KEY is missing; using the mock provider")
            return MockLLMProvider()
        from app.providers.llm.gemini import GeminiLLMProvider

        return GeminiLLMProvider(
            api_key=settings.gemini_api_key.get_secret_value(),  # type: ignore[union-attr]
            model=settings.gemini_model,
            timeout_seconds=settings.llm_timeout_seconds,
        )
    return MockLLMProvider()
