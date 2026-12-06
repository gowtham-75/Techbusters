"""Reply Generation Agent: drafts, instruction-based edits and manual edits. It never sends;
sending is the separate approval-protected `simulated_send` tool."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.agents.base import BaseAgent
from app.agents.guardrails import GuardrailsAgent
from app.agents.language import detect_language_request
from app.core.errors import PolicyViolationError
from app.core.security import new_id
from app.providers.llm.phrasebank import LANGUAGE_NAMES, PHRASES
from app.schemas.contracts import SUPPORTED_LANGUAGES, Message, ReplyDraft, Tone
from app.tools.registry import ToolContext

TONE_WORDS: list[tuple[Tone, str]] = [
    (Tone.PROFESSIONAL, r"\b(professional|formal|official)\b"),
    (Tone.FRIENDLY, r"\b(friendly|friendlier|warm|warmer)\b"),
    (Tone.CASUAL, r"\b(casual|informal|relaxed)\b"),
    (Tone.POLITE, r"\b(polite|politer|respectful)\b"),
]


@dataclass
class EditIntent:
    operation: str
    tone: Tone | None = None
    language: str | None = None


def parse_edit_instruction(text: str) -> EditIntent:
    lower = (text or "").lower()
    if re.search(r"\b(remove|delete|drop)\b.{0,15}\b(last|final)\b.{0,10}\b(sentence|line)\b", lower):
        return EditIntent("remove_last_sentence")
    if re.search(r"\b(translate|in|into|to)\b", lower) or detect_language_request(lower):
        lang = detect_language_request(lower)
        if lang and (re.search(r"\b(translate|in|into|convert)\b", lower) or len(lower.split()) <= 3):
            return EditIntent("translate", language=lang)
    if re.search(r"\b(short(er|en)?|concise|brief|less words|छोटा|சுருக்க)", lower):
        return EditIntent("shorten", tone=Tone.SHORT)
    for tone, pattern in TONE_WORDS:
        if re.search(pattern, lower):
            return EditIntent("tone", tone=tone)
    if re.search(r"\b(rewrite|rephrase|reword|another way|different wording|try again)\b", lower):
        return EditIntent("rewrite")
    return EditIntent("unknown")


def looks_like_reply_edit(text: str) -> bool:
    return parse_edit_instruction(text).operation != "unknown" or bool(
        re.search(r"(?i)\b(make it|change it|reply|draft)\b", text or ""))


class ReplyGenerationAgent(BaseAgent):
    name = "ReplyGenerationAgent"

    def __init__(self, registry, events, guardrails: GuardrailsAgent) -> None:
        super().__init__(registry, events)
        self.guardrails = guardrails

    @staticmethod
    def baseline(message: Message) -> str:
        entry = PHRASES.get(f"reply:{message.id}:polite")
        return entry["en"] if entry else "Thank you for your message. I will get back to you soon."

    def draft(self, message: Message, language: str, tone: Tone, ctx: ToolContext) -> ReplyDraft:
        language = language if language in SUPPORTED_LANGUAGES else "en"
        self.emit(ctx, "AGENT_STARTED", f"Drafting a {tone.value} reply in {LANGUAGE_NAMES[language]}")
        out = self.tool("reply_generation", {"message_id": message.id, "message_text": message.content, "language": language,
                                             "tone": tone.value, "baseline_text": self.baseline(message)}, ctx)
        text, notes = self._safe_text(out["text"], message, ctx)
        draft = ReplyDraft(
            id=new_id("draft"), thread_id=ctx.thread_id, message_id=message.id, recipient=message.sender,
            language=out["language"], tone=tone, text=text,
            edit_explanation=" ".join(out.get("notes", []) + notes) or None,
            provider=out["provider"], mock=out["mock"], translation_status=out["translation_status"],
        )
        self.emit(ctx, "AGENT_COMPLETED", f"Reply draft ready ({draft.language}, {tone.value}, {out['translation_status']})",
                  data={"language": draft.language, "tone": tone.value, "provider": draft.provider, "mock": draft.mock})
        return draft

    def edit(self, draft: ReplyDraft, message: Message, instruction: str, ctx: ToolContext,
             tone_override: Tone | None = None, language_override: str | None = None) -> tuple[dict, str, bool]:
        """Return (changed fields, explanation, understood)."""
        intent = parse_edit_instruction(instruction)
        if tone_override:
            intent = EditIntent("tone", tone=tone_override)
        if language_override:
            intent = EditIntent("translate", language=language_override)
        target_language = intent.language or draft.language
        tone = intent.tone or draft.tone
        self.emit(ctx, "AGENT_STARTED", f"Applying reply edit: {intent.operation}")
        out = self.tool("reply_editing", {
            "message_id": message.id, "current_text": draft.text, "current_language": draft.language,
            "target_language": target_language, "tone": tone.value, "operation": intent.operation,
            "instruction": instruction or intent.operation,
        }, ctx)
        text, notes = self._safe_text(out["text"], message, ctx)
        understood = intent.operation != "unknown"
        explanation = self.explain(intent, out["language"], target_language) if understood else ""
        extra = " ".join(out.get("notes", []) + notes)
        explanation = (explanation + " " + extra).strip()
        fields = {"text": text, "language": out["language"], "tone": tone if understood else draft.tone,
                  "edit_explanation": explanation, "provider": out["provider"], "mock": out["mock"],
                  "translation_status": out["translation_status"], "status": "draft"}
        self.emit(ctx, "AGENT_COMPLETED", f"Reply edit '{intent.operation}' {'applied' if understood else 'not understood'}",
                  status="success" if understood else "needs_clarification",
                  data={"operation": intent.operation, "language": out["language"], "tone": fields["tone"].value})
        return fields, explanation, understood

    def manual_edit(self, draft: ReplyDraft, message: Message, text: str, ctx: ToolContext) -> tuple[dict, str]:
        decision = self.guardrails.validate_output(text, ctx, source_text=message.content)
        if not decision.allowed:
            raise PolicyViolationError(decision.user_warning or "The edited reply failed a safety check",
                                       code="REPLY_BLOCKED", details=[f.code for f in decision.findings])
        cleaned = decision.sanitized_text or text
        explanation = "Your manual edit was saved."
        if cleaned != text:
            explanation += " Sensitive values were masked."
        self.emit(ctx, "AGENT_COMPLETED", "Manual reply edit validated and saved")
        return {"text": cleaned, "edit_explanation": explanation, "status": "draft"}, explanation

    @staticmethod
    def explain(intent: EditIntent, returned_language: str, requested_language: str) -> str:
        if intent.operation == "translate":
            name = LANGUAGE_NAMES.get(requested_language, requested_language)
            if returned_language != requested_language:
                return f"{name} wording is not available in mock mode, so the reply stays in English."
            return f"Translated the reply into {name}."
        return {
            "shorten": "Made the reply shorter.",
            "tone": f"Changed the tone to {intent.tone.value if intent.tone else 'the selected tone'}.",
            "remove_last_sentence": "Removed the last sentence.",
            "rewrite": "Rewrote the reply with different wording.",
        }.get(intent.operation, "")

    def _safe_text(self, text: str, message: Message, ctx: ToolContext) -> tuple[str, list[str]]:
        decision = self.guardrails.validate_output(text, ctx, source_text=message.content)
        if not decision.allowed:
            return self.baseline(message), ["Generated text failed a safety check and was replaced with a safe default."]
        return decision.sanitized_text or text, []
