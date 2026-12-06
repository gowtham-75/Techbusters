"""Deterministic mock LLM provider backed by the phrase bank.

The mock never pretends to translate: if a phrase is missing for the requested language
it returns English and labels the result `not_available_in_mock`.
"""

from __future__ import annotations

import re

from app.providers.llm.base import LLMRequest, LLMResponse, LLMTask
from app.providers.llm.phrasebank import LANGUAGE_NAMES, PHRASES

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?।])\s+")
TONES = ("polite", "professional", "friendly", "casual", "short")


class _SafeDict(dict):
    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def format_phrase(text: str, values: dict[str, str]) -> str:
    return text.format_map(_SafeDict(values)) if values else text


def split_sentences(text: str) -> list[str]:
    return [s for s in _SENTENCE_SPLIT.split(text.strip()) if s]


def lookup_phrase(key: str | None, language: str) -> tuple[str | None, str]:
    """Return (text, status). Status is ok | not_available_in_mock | missing."""
    if not key or key not in PHRASES:
        return None, "missing"
    entry = PHRASES[key]
    if language in entry:
        return entry[language], "ok"
    if "en" in entry:
        return entry["en"], "not_available_in_mock"
    return None, "missing"


class MockLLMProvider:
    mock = True

    def __init__(self, name: str = "mock") -> None:
        self.name = name

    # ------------------------------------------------------------------ public
    def generate(self, request: LLMRequest) -> LLMResponse:
        if request.task == LLMTask.SECURITY_CONTEXT:
            return self._response('{"risk":"UNKNOWN","evidence":""}', "en", "not_available_in_mock")
        if request.task == LLMTask.EDIT_REPLY:
            return self._edit(request)
        text, status = lookup_phrase(request.content_key, request.language)
        if text is None:
            text = request.source_text or request.baseline_text or ""
            source_language = request.context.get("source_language", "en")
            status = "ok" if request.language == source_language else "not_available_in_mock"
        return self._response(format_phrase(text, request.format_values), request.language, status)

    # ------------------------------------------------------------------ edits
    def _edit(self, req: LLMRequest) -> LLMResponse:
        op = req.context.get("operation", "unknown")
        message_id = req.context.get("message_id", "")
        tone = req.tone or "polite"
        current = (req.source_text or "").strip()
        lang = req.language

        if op in {"tone", "translate"}:
            text, status = lookup_phrase(f"reply:{message_id}:{tone}", lang)
            if status != "ok" and op == "translate":
                alt, alt_status = lookup_phrase(f"reply:{message_id}:polite", lang)
                if alt_status == "ok":
                    return self._response(alt, lang, "ok", op, [f"No {tone} variant in {LANGUAGE_NAMES.get(lang, lang)}; used the polite variant."])
            if text is None:
                return self._response(current, req.context.get("current_language", lang), "not_available_in_mock", op,
                                      ["The mock provider has no text for this change; the draft is unchanged."])
            return self._response(text, lang, status, op)

        if op == "shorten":
            text, status = lookup_phrase(f"reply:{message_id}:short", lang)
            if status == "ok" and text != current:
                return self._response(text, lang, "ok", op)
            sentences = split_sentences(current)
            if len(sentences) > 1:
                return self._response(sentences[0], req.context.get("current_language", lang), "ok", op)
            return self._response(current, req.context.get("current_language", lang), "ok", op, ["The reply is already short."])

        if op == "remove_last_sentence":
            sentences = split_sentences(current)
            if len(sentences) > 1:
                return self._response(" ".join(sentences[:-1]), req.context.get("current_language", lang), "ok", op)
            return self._response(current, req.context.get("current_language", lang), "ok", op,
                                  ["The reply has only one sentence, so nothing was removed."])

        if op == "rewrite":
            for candidate_tone in TONES:
                text, status = lookup_phrase(f"reply:{message_id}:{candidate_tone}", lang)
                if text and status == "ok" and text.strip() != current:
                    return self._response(text, lang, "ok", op, [f"Rewritten using the {candidate_tone} wording."])
            return self._response(current, lang, "ok", op, ["No alternative wording is available in mock mode."])

        return self._response(current, req.context.get("current_language", lang), "ok", "unknown",
                              ["I couldn't understand that edit request, so the draft is unchanged. Try \"make it shorter\" or \"make it more professional\"."])

    # ------------------------------------------------------------------ helpers
    def _response(
        self, text: str, language: str, status: str, operation: str | None = None, notes: list[str] | None = None
    ) -> LLMResponse:
        notes = list(notes or [])
        actual_language = language
        if status == "not_available_in_mock":
            actual_language = "en"
            notes.append(
                f"The mock provider has no {LANGUAGE_NAMES.get(language, language)} text for this content, so English is shown. "
                "Set LLM_PROVIDER=gemini for generated translations."
            )
        return LLMResponse(
            text=text,
            language=actual_language,
            translation_status=status,
            provider=self.name,
            model=None,
            mock=True,
            notes=notes,
            applied_operation=operation,
        )
