"""Checker 4: Contraindications (pregnancy-related checks when context is available)."""
from __future__ import annotations

from medmitra.models import Drug, Finding, Patient, ResolvedMedicine, Severity


def check_contraindications(
    patient: Patient,
    resolved: list[ResolvedMedicine],
    drug_index: dict[str, Drug],
) -> list[Finding]:
    """Check available patient context against sourced drug pregnancy-category reference."""
    if patient.pregnant is not True:
        return []

    present_generics = sorted({
        g.lower()
        for rm in resolved
        if rm.status == "verified"
        for g in rm.generics
    })

    findings: list[Finding] = []
    for generic in present_generics:
        drug = drug_index.get(generic)
        if not drug or not drug.pregnancy_category:
            continue
        cat = drug.pregnancy_category.strip().upper()
        if cat in {"D", "X"}:
            sev = Severity.CRITICAL if cat == "X" else Severity.MAJOR
            findings.append(
                Finding(
                    issue_type="contraindication",
                    severity=sev,
                    drugs=[generic],
                    rule_id=f"contraindication:pregnancy:{generic}",
                    rule_source=drug.source or "Drug Reference Pregnancy Category",
                    evidence=(
                        f"Patient is recorded as pregnant and {generic} is listed as "
                        f"Pregnancy Category {cat} in the reference table."
                    ),
                    suggested_action=(
                        f"Review whether {generic} (Pregnancy Category {cat}) is appropriate "
                        f"during pregnancy and assess safer alternatives."
                    ),
                    title=f"Pregnancy Contraindication Review: {generic.title()} (Category {cat})",
                )
            )
    return findings
