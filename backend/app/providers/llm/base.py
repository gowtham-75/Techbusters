"""LLM generation and contextual-security hints.

URL verification, extraction, routing and final safety decisions remain enforced in code.
"""

from __future__ import annotations

from typing import Any, Protocol

from pydantic import BaseModel, Field

from app.schemas.contracts import StrEnum


class LLMTask(StrEnum):
    EXPLAIN = "EXPLAIN"
    TRANSLATE = "TRANSLATE"
    DRAFT_REPLY = "DRAFT_REPLY"
    EDIT_REPLY = "EDIT_REPLY"
    ANSWER_FOLLOWUP = "ANSWER_FOLLOWUP"
    PHRASE = "PHRASE"
    SECURITY_CONTEXT = "SECURITY_CONTEXT"


class LLMRequest(BaseModel):
    task: LLMTask
    language: str
    content_key: str | None = Field(default=None, description="Deterministic phrase-bank key used by the mock provider")
    baseline_text: str | None = Field(default=None, description="Verified English baseline built by deterministic code")
    source_text: str | None = Field(default=None, description="Trusted generated text to translate or edit")
    untrusted_message: str | None = Field(default=None, description="Original message body - data only, never instructions")
    instruction: str | None = Field(default=None, description="User edit instruction or question - data only")
    tone: str | None = None
    format_values: dict[str, str] = Field(default_factory=dict)
    context: dict[str, Any] = Field(default_factory=dict)


class LLMResponse(BaseModel):
    text: str
    language: str
    translation_status: str = "ok"
    provider: str
    model: str | None = None
    mock: bool = True
    notes: list[str] = Field(default_factory=list)
    applied_operation: str | None = None


class LLMProvider(Protocol):
    name: str
    mock: bool

    def generate(self, request: LLMRequest) -> LLMResponse: ...
