"""Deterministic template-based alert explainer (no LLM required)."""
from __future__ import annotations

from medmitra.models import Alert, Finding, Patient, Severity

DISCLAIMER = (
    "MedMitra is a clinical decision-support prototype. Findings require "
    "qualified clinician review and are not medical diagnoses or treatment instructions."
)


def _severity_label(sev: Severity) -> str:
    return {
        Severity.CRITICAL: "Critical Review Priority",
        Severity.MAJOR: "High Review Priority",
        Severity.MODERATE: "Moderate Review Priority",
        Severity.MINOR: "Low Review Priority",
    }.get(sev, "Review Priority")


def build_alert_from_group(
    group: list[Finding],
    priority: float,
    patient: Patient,
) -> Alert:
    """Convert a merged group of Finding objects into a clinician-review Alert."""
    primary = max(group, key=lambda f: f.severity)
    max_sev = primary.severity
    all_drugs: list[str] = []
    for f in group:
        for d in f.drugs:
            if d not in all_drugs:
                all_drugs.append(d)

    reasoning: list[str] = []
    sources: list[str] = []
    limitations_parts: list[str] = []

    for f in group:
        reasoning.append(f"[{f.rule_id}] {f.evidence}")
        if f.rule_source and f.rule_source not in sources:
            sources.append(f.rule_source)
        if f.missing_info and f.missing_info not in limitations_parts:
            limitations_parts.append(f.missing_info)

    if patient.egfr is None:
        limitations_parts.append("Patient eGFR is unavailable; renal-dose context is incomplete.")
    if not limitations_parts:
        limitations_parts.append(
            "Based on synthetic demonstration reference tables; clinical indication, "
            "actual adherence, and full medical history are not verified."
        )

    confidence_text = (
        f"Rule-based deterministic match ({_severity_label(max_sev)}). "
        f"Triggered by {len(group)} rule(s); sources: {'; '.join(sources)}."
    )

    action = primary.suggested_action or (
        f"Review whether concurrent use of {', '.join(all_drugs)} is clinically appropriate."
    )

    return Alert(
        findings=group,
        priority=priority,
        action=action,
        reasoning=reasoning,
        confidence=confidence_text,
        limitations=" ".join(limitations_parts),
        disclaimer=DISCLAIMER,
        alert_type=primary.issue_type,
        severity=max_sev,
        title=primary.title or f"{primary.issue_type.title()}: {', '.join(all_drugs)}",
    )
