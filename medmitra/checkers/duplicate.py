"""Checker 2: Duplicate Therapy (active ingredients and therapeutic classes)."""
from __future__ import annotations

from collections import defaultdict

from medmitra.models import Drug, Finding, ResolvedMedicine, Severity


def check_duplicates(
    resolved: list[ResolvedMedicine],
    drug_index: dict[str, Drug],
) -> list[Finding]:
    """Identify duplicate active ingredients and duplicate therapeutic classes across distinct products."""
    findings: list[Finding] = []
    generic_sources: dict[str, list[ResolvedMedicine]] = defaultdict(list)
    class_sources: dict[str, list[tuple[str, ResolvedMedicine]]] = defaultdict(list)

    for rm in resolved:
        if rm.status != "verified":
            continue
        for g in rm.generics:
            gl = g.lower()
            generic_sources[gl].append(rm)
            drug = drug_index.get(gl)
            if drug and drug.drug_class and drug.drug_class not in {"combination", "unknown"}:
                class_sources[drug.drug_class.lower()].append((gl, rm))

    # 1. Duplicate active ingredients
    for generic, rms in generic_sources.items():
        if len(rms) < 2:
            continue
        raw_names = [rm.entry.raw_text for rm in rms]
        # Distinguish exact same raw medicine written twice vs two different products sharing an ingredient
        distinct_raw = {r.strip().lower() for r in raw_names}
        if len(distinct_raw) == 1:
            evidence = (
                f"'{raw_names[0]}' appears multiple times in the medication list, "
                f"resulting in repeated {generic} entries."
            )
            title = f"Repeated Entry: {generic.title()}"
        else:
            evidence = (
                f"Active ingredient '{generic}' is present in multiple products: "
                f"{', '.join(raw_names)}."
            )
            title = f"Possible Duplicate {generic.title()} Exposure"

        findings.append(
            Finding(
                issue_type="duplicate",
                severity=Severity.MAJOR if len(distinct_raw) > 1 else Severity.MODERATE,
                drugs=[generic],
                rule_id=f"duplicate-generic:{generic}",
                rule_source="Deterministic Active-Ingredient Duplicate Check",
                evidence=evidence,
                suggested_action=(
                    f"Consider verifying whether duplicate {generic} therapy from "
                    f"{', '.join(raw_names)} is intentional or an unintentional overlap."
                ),
                title=title,
            )
        )

    # 2. Duplicate therapeutic class (only when different generics share the same class)
    for drug_class, items in class_sources.items():
        distinct_generics = sorted({g for g, _ in items})
        if len(distinct_generics) < 2:
            continue
        raw_names = [rm.entry.raw_text for _, rm in items]
        findings.append(
            Finding(
                issue_type="duplicate",
                severity=Severity.MODERATE,
                drugs=distinct_generics,
                rule_id=f"duplicate-class:{drug_class}",
                rule_source="Deterministic Therapeutic-Class Duplicate Check",
                evidence=(
                    f"Multiple medicines in the '{drug_class}' class are present: "
                    f"{', '.join(distinct_generics)} (from {', '.join(raw_names)})."
                ),
                suggested_action=(
                    f"Assess the clinical indication for concurrent {drug_class} agents "
                    f"({', '.join(distinct_generics)})."
                ),
                title=f"Duplicate Therapeutic Class: {drug_class.title()}",
            )
        )

    return findings
