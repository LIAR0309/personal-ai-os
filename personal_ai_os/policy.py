"""LOW/MEDIUM/HIGH/CRITICAL change assessment from the source specification."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RiskInput:
    destructive: bool = False
    data_loss: bool = False
    security_incident: bool = False
    privacy_incident: bool = False
    expands_external_send: bool = False
    exceeds_budget_or_authority: bool = False
    breaking_change: bool = False
    reversible_internal_change: bool = False


@dataclass(frozen=True, slots=True)
class RiskAssessment:
    severity: str
    requires_approval: bool
    reasons: tuple[str, ...]
    recommendation: str


def assess_change(value: RiskInput) -> RiskAssessment:
    critical_reasons = []
    if value.data_loss:
        critical_reasons.append("possible data loss")
    if value.security_incident:
        critical_reasons.append("possible security incident")
    if value.privacy_incident:
        critical_reasons.append("possible privacy incident")
    if value.destructive:
        critical_reasons.append("destructive operation")
    if critical_reasons:
        return RiskAssessment(
            "CRITICAL",
            True,
            tuple(critical_reasons),
            "Stop the affected operation and request approval with a recovery plan.",
        )
    high_reasons = []
    if value.expands_external_send:
        high_reasons.append("external data-send scope expands")
    if value.exceeds_budget_or_authority:
        high_reasons.append("approved budget or authority would be exceeded")
    if value.breaking_change:
        high_reasons.append("compatibility may be broken")
    if high_reasons:
        return RiskAssessment(
            "HIGH",
            True,
            tuple(high_reasons),
            "Present alternatives and request approval before execution.",
        )
    if value.reversible_internal_change:
        return RiskAssessment(
            "MEDIUM",
            False,
            ("local and reversible internal change",),
            "Proceed and report the result when material.",
        )
    return RiskAssessment(
        "LOW",
        False,
        ("routine in-scope work",),
        "Proceed autonomously and verify the result.",
    )
