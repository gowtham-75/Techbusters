"""HTTP request/response models. Strict validation: unknown fields are rejected."""

from __future__ import annotations

from datetime import date as Date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.contracts import ActionType, InputChannel, Tone

LanguageCode = Literal["en", "ta", "hi", "te", "kn", "ml", "hinglish", "tanglish"]
IdStr = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_\-]+$")


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class CreateConversationRequest(StrictModel):
    message_id: str = IdStr
    language: LanguageCode = "en"


class AnalyzeRequest(StrictModel):
    language: LanguageCode = "en"
    thread_id: str | None = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9_\-]+$")


class LanguageRequest(StrictModel):
    language: LanguageCode


class TurnRequest(StrictModel):
    text: str = Field(min_length=1, max_length=1000)
    input_channel: InputChannel = InputChannel.TEXT
    focus: Literal["reply", "reminder", "forward", "link", "understand"] | None = None


class ActionRequest(StrictModel):
    action_type: ActionType | None = None
    text: str | None = Field(default=None, max_length=500)

    @field_validator("text")
    @classmethod
    def _blank_to_none(cls, value: str | None) -> str | None:
        return value or None


class ReplyDraftRequest(StrictModel):
    tone: Tone = Tone.POLITE
    language: LanguageCode | None = None


class ReplyEditRequest(StrictModel):
    text: str | None = Field(default=None, min_length=1, max_length=1000)
    instruction: str | None = Field(default=None, min_length=1, max_length=300)
    tone: Tone | None = None
    target_language: LanguageCode | None = None


class ReminderDraftRequest(StrictModel):
    pass


class ReminderCreateRequest(StrictModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    date: Date | None = None
    time: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    speak_aloud: bool | None = None


class ForwardDraftRequest(StrictModel):
    recipient_id: str | None = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9_\-]+$")


class ForwardCreateRequest(StrictModel):
    recipient_id: str | None = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9_\-]+$")
    recipient_ids: list[str] | None = Field(default=None, min_length=1, max_length=20)
    note: str | None = Field(default=None, max_length=300)


class UrlCheckRequest(StrictModel):
    thread_id: str | None = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9_\-]+$")


class OpenLinkRequest(StrictModel):
    assessment_id: str = IdStr


class DecisionRequest(StrictModel):
    decision: Literal["approve", "reject"]
    thread_id: str = IdStr
    payload_hash: str = Field(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$")
    reason: str | None = Field(default=None, max_length=200)


class ErrorBody(BaseModel):
    code: str
    message: str
    details: Any = None


class ErrorEnvelope(BaseModel):
    error: ErrorBody
    request_id: str | None = None
