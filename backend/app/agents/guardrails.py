"""Guardrails Agent: applies the deterministic policy through the guardrail tools."""

from __future__ import annotations

from app.agents.base import BaseAgent
from app.schemas.contracts import GuardrailDecision, GuardrailFinding, Severity
from app.services import policy
from app.tools.registry import ToolContext


class GuardrailsAgent(BaseAgent):
    name = "GuardrailsAgent"

    def check_message(self, text: str, ctx: ToolContext) -> GuardrailDecision:
        """Message bodies are untrusted data: findings are reported, never obeyed."""
        out = self.tool("suspicious_pattern_detection", {"text": text, "source": "message"}, ctx)
        findings = [GuardrailFinding.model_validate(f) for f in out["findings"]]
        sens = self.tool("sensitive_data_detection", {"text": text, "source": "message"}, ctx)
        findings += [GuardrailFinding.model_validate(f) for f in sens["findings"]]
        base = policy.check_message(text)
        decision = GuardrailDecision(allowed=True, findings=findings, user_warning=base.user_warning)
        self._report(ctx, "message", decision)
        return decision

    def check_user_input(self, text: str, ctx: ToolContext) -> GuardrailDecision:
        # Run the detectors as registered tools for auditability, then apply the policy decision.
        self.tool("suspicious_pattern_detection", {"text": text, "source": "user_input"}, ctx)
        self.tool("sensitive_data_detection", {"text": text, "source": "user_input"}, ctx)
        decision = policy.check_user_input(text)
        self._report(ctx, "user input", decision)
        return decision

    def validate_output(self, text: str, ctx: ToolContext, *, source_text: str = "", url_status: str | None = None,
                        allow_sent_claims: bool = False) -> GuardrailDecision:
        out = self.tool("safety_validation", {"text": text, "source_text": source_text, "url_status": url_status,
                                              "allow_sent_claims": allow_sent_claims}, ctx)
        decision = GuardrailDecision.model_validate(out)
        if decision.findings:
            self._report(ctx, "output", decision)
        return decision

    def _report(self, ctx: ToolContext, subject: str, decision: GuardrailDecision) -> None:
        codes = ", ".join(sorted({f.code for f in decision.findings})) or "none"
        worst = max((f.severity for f in decision.findings), key=_severity_rank, default=Severity.INFO)
        verdict = "allowed" if decision.allowed else "blocked"
        self.emit(ctx, "GUARDRAIL_DECISION", f"Checked {subject}: {verdict}; findings: {codes}",
                  status="success" if decision.allowed else "blocked",
                  data={"subject": subject, "allowed": decision.allowed, "findings": len(decision.findings),
                        "max_severity": worst.value})


def _severity_rank(sev: Severity) -> int:
    return [Severity.INFO, Severity.LOW, Severity.MEDIUM, Severity.HIGH, Severity.CRITICAL].index(sev)
