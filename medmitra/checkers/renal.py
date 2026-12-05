"""Checker 3: Renal Dose Check."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from medmitra.models import Drug, Finding, Patient, ResolvedMedicine, Severity

_SEVERITY_MAP = {
    "MINOR": Severity.MINOR,
    "MODERATE": Severity.MODERATE,
    "MAJOR": Severity.MAJOR,
    "CRITICAL": Severity.CRITICAL,
}


def load_renal_rules(path: str | Path) -> list[dict[str, Any]]:
    with Path(path).open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or []


def check_renal(
    patient: Patient,
    resolved: list[ResolvedMedicine],
    drug_index: dict[str, Drug],
    renal_rules: list[dict[str, Any]],
) -> list[Finding]:
    """Check verified medicines against sourced renal rules when eGFR is available."""
    if patient.egfr is None:
        return []

    present_generics = {
        g.lower()
        for rm in resolved
        if rm.status == "verified"
        for g in rm.generics
    }

    findings: list[Finding] = []
    for rule in renal_rules:
        generic = str(rule.get("generic", "")).lower()
        threshold = float(rule.get("egfr_threshold", 0))
        if generic in present_generics and patient.egfr < threshold:
            sev = _SEVERITY_MAP.get(str(rule.get("severity", "MODERATE")).upper(), Severity.MODERATE)
            findings.append(
                Finding(
                    issue_type="renal",
                    severity=sev,
                    drugs=[generic],
                    rule_id=str(rule.get("id", f"renal-{generic}")),
                    rule_source=str(rule.get("source", "Renal Reference Rule")),
                    evidence=(
                        f"Patient eGFR is {patient.egfr:g} mL/min/1.73m2, which is below the "
                        f"reference threshold ({rule.get('condition', f'eGFR < {threshold}')}) for {generic}."
                    ),
                    suggested_action=str(
                        rule.get(
                            "action",
                            f"Review {generic} dosing against current renal function (eGFR {patient.egfr:g}).",
                        )
                    ),
                    title=f"Renal Dose Review: {generic.title()} (eGFR {patient.egfr:g})",
                )
            )
    return findings
