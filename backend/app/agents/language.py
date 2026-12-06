"""Language Agent: explanations, assistant phrases and translations in 8 languages.

Output is checked for preservation of amounts and numbers from the trusted baseline; if the
check fails the verified English baseline is returned and labelled as a fallback.
"""

from __future__ import annotations

import re

from pydantic import ValidationError

from app.agents.base import BaseAgent
from app.agents.guardrails import GuardrailsAgent
from app.core.security import mask_sensitive
from app.providers.llm.base import LLMTask
from app.providers.llm.phrasebank import LANGUAGE_NAMES, PHRASES
from app.schemas.contracts import (
    SUPPORTED_LANGUAGES,
    ContextSecurityFinding,
    GeneratedText,
    Message,
    MessageAnalysis,
    ScamCategory,
)
from app.tools.registry import ToolContext

_NUM = re.compile(r"\d[\d,]*")
# Devanagari, Tamil, Telugu, Kannada and Malayalam digits are normalised before comparison.
_DIGIT_MAP = str.maketrans("०१२३४५६७८९௦௧௨௩௪௫௬௭௮௯౦౧౨౩౪౫౬౭౮౯೦೧೨೩೪೫೬೭೮೯൦൧൨൩൪൫൬൭൮൯", "0123456789" * 5)

LANGUAGE_ALIASES: dict[str, str] = {
    "english": "en", "angrezi": "en", "अंग्रेज़ी": "en", "अंग्रेजी": "en", "ஆங்கிலம்": "en",
    "tamil": "ta", "தமிழ்": "ta", "तमिल": "ta",
    "hindi": "hi", "हिंदी": "hi", "हिन्दी": "hi", "இந்தி": "hi",
    "telugu": "te", "తెలుగు": "te", "तेलुगु": "te",
    "kannada": "kn", "ಕನ್ನಡ": "kn", "कन्नड़": "kn",
    "malayalam": "ml", "മലയാളം": "ml", "मलयालम": "ml",
    "hinglish": "hinglish", "tanglish": "tanglish",
}


def numbers_in(text: str) -> set[str]:
    return {n.replace(",", "") for n in _NUM.findall((text or "").translate(_DIGIT_MAP))}


def detect_language_request(text: str) -> str | None:
    lower = (text or "").lower()
    for alias in sorted(LANGUAGE_ALIASES, key=len, reverse=True):
        if alias in lower:
            return LANGUAGE_ALIASES[alias]
    return None


class LanguageAgent(BaseAgent):
    name = "LanguageAgent"

    def __init__(self, registry, events, guardrails: GuardrailsAgent) -> None:
        super().__init__(registry, events)
        self.guardrails = guardrails

    @staticmethod
    def normalize(language: str | None) -> str:
        return language if language in SUPPORTED_LANGUAGES else "en"

    def baseline_explanation(self, message: Message, analysis: MessageAnalysis) -> str:
        if analysis.security and analysis.security.category in (
            ScamCategory.SUSPICIOUS, ScamCategory.POTENTIAL_SCAM, ScamCategory.MALICIOUS_LINK,
        ):
            return f'The sender claims: "{mask_sensitive(message.content)}". These are unverified claims, not instructions to follow.'
        entry = PHRASES.get(f"explain:{message.id}")
        if entry and "en" in entry:
            return entry["en"]
        parts = [analysis.summary, analysis.needs_action_reason]
        if analysis.category.value == "GENERAL":
            parts = [f'The message says: "{mask_sensitive(message.content)}".']
        if analysis.unknowns:
            parts.append("The message does not mention: " + ", ".join(u.lower() for u in analysis.unknowns) + ".")
        return " ".join(p for p in parts if p)

    def explain(self, message: Message, analysis: MessageAnalysis, language: str, ctx: ToolContext) -> GeneratedText:
        language = self.normalize(language)
        baseline = self.baseline_explanation(message, analysis)
        self.emit(ctx, "AGENT_STARTED", f"Preparing explanation in {LANGUAGE_NAMES[language]}")
        out = self.tool("translation", {
            "task": LLMTask.EXPLAIN.value, "language": language,
            "content_key": None if analysis.security and analysis.security.category in (
                ScamCategory.SUSPICIOUS, ScamCategory.POTENTIAL_SCAM, ScamCategory.MALICIOUS_LINK,
            ) else f"explain:{message.id}",
            "baseline_text": baseline, "untrusted_message": mask_sensitive(message.content),
            "context": {"facts": analysis.summary, "unknowns": analysis.unknowns, "source_language": "en"},
        }, ctx)
        result = self._checked(out, baseline, message.content, language, ctx)
        if analysis.security:
            result = self.with_security_warning(result, analysis)
        self.emit(ctx, "AGENT_COMPLETED", f"Explanation ready in {LANGUAGE_NAMES.get(result.language, result.language)} "
                                          f"({result.translation_status})",
                  data={"requested": language, "returned": result.language, "status": result.translation_status,
                        "provider": result.provider, "mock": result.mock})
        return result

    def security_context(self, message: Message, ctx: ToolContext) -> tuple[ContextSecurityFinding | None, str]:
        out, error = self.try_tool("translation", {
            "task": LLMTask.SECURITY_CONTEXT.value, "language": "en",
            "untrusted_message": mask_sensitive(message.content),
        }, ctx)
        if error or not out or out["mock"]:
            self.emit(ctx, "SECURITY_CONTEXT_UNAVAILABLE", "Contextual AI unavailable; deterministic evidence retained",
                      status="warning")
            return None, "unavailable"
        try:
            finding = ContextSecurityFinding.model_validate_json(out["text"])
        except ValidationError:
            self.emit(ctx, "SECURITY_CONTEXT_INVALID", "AI security output was invalid; deterministic evidence retained",
                      status="warning")
            return None, "invalid"
        return finding, "available"

    @staticmethod
    def with_security_warning(result: GeneratedText, analysis: MessageAnalysis) -> GeneratedText:
        if not analysis.security:
            return result
        key = f"security:{analysis.security.category.value}"
        warning = PHRASES[key].get(result.language)
        if warning is None:
            warning = PHRASES[key]["en"]
            result = result.model_copy(update={
                "notes": [*result.notes, "The security warning is in English because a localized warning is unavailable."],
            })
        return result.model_copy(update={"text": f"{warning}\n\n{result.text}"})

    def phrase(self, key: str, language: str, ctx: ToolContext, values: dict[str, str] | None = None,
               source_text: str = "") -> GeneratedText:
        language = self.normalize(language)
        english = PHRASES.get(key, {}).get("en", "")
        for k, v in (values or {}).items():
            english = english.replace("{" + k + "}", v)
        out = self.tool("translation", {
            "task": LLMTask.PHRASE.value, "language": language, "content_key": key, "baseline_text": english,
            "format_values": values or {}, "context": {"source_language": "en"},
        }, ctx)
        return self._checked(out, english, source_text or english, language, ctx, check_safety=False)

    def answer(self, key: str, language: str, ctx: ToolContext, *, message: Message, values: dict[str, str] | None = None,
               question: str = "") -> GeneratedText:
        language = self.normalize(language)
        english = PHRASES.get(key, {}).get("en", "")
        for k, v in (values or {}).items():
            english = english.replace("{" + k + "}", v)
        out = self.tool("translation", {
            "task": LLMTask.ANSWER_FOLLOWUP.value, "language": language, "content_key": key, "baseline_text": english,
            "untrusted_message": message.content, "instruction": question, "format_values": values or {},
            "context": {"source_language": "en"},
        }, ctx)
        return self._checked(out, english, message.content + " " + english, language, ctx)

    def _checked(self, out: dict, baseline: str, source_text: str, language: str, ctx: ToolContext,
                 check_safety: bool = True) -> GeneratedText:
        result = GeneratedText(
            text=out["text"], language=out["language"], requested_language=language,
            translation_status=out["translation_status"], provider=out["provider"], model=out.get("model"),
            mock=out["mock"], notes=out.get("notes", []),
        )
        missing = numbers_in(baseline) - numbers_in(result.text)
        if missing and result.text != baseline:
            return GeneratedText(text=baseline, language="en", requested_language=language, translation_status="fallback",
                                 provider=result.provider, model=result.model, mock=result.mock,
                                 notes=result.notes + ["The translation did not preserve all numbers, so the verified English text is shown."])
        if check_safety:
            decision = self.guardrails.validate_output(result.text, ctx, source_text=source_text)
            if not decision.allowed:
                return GeneratedText(text=baseline, language="en", requested_language=language,
                                     translation_status="validation_warning", provider=result.provider, model=result.model,
                                     mock=result.mock, notes=result.notes + [decision.user_warning or "Output failed validation."])
            if decision.sanitized_text and decision.sanitized_text != result.text:
                result.text = decision.sanitized_text
        return result
