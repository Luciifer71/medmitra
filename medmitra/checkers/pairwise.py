"""Checker 1: Pairwise Drug Interactions."""
from __future__ import annotations

from medmitra.models import Finding, Interaction, ResolvedMedicine


def check_pairwise(
    resolved: list[ResolvedMedicine],
    interactions: list[Interaction],
) -> list[Finding]:
    """Compare verified active ingredients against the supplied interaction reference table."""
    verified_generics: list[str] = []
    seen: set[str] = set()
    for rm in resolved:
        if rm.status != "verified":
            continue
        for g in rm.generics:
            gl = g.lower()
            if gl not in seen:
                seen.add(gl)
                verified_generics.append(gl)

    present = set(verified_generics)
    findings: list[Finding] = []
    seen_pairs: set[tuple[str, str]] = set()

    for inter in interactions:
        a = inter.drug_a.lower()
        b = inter.drug_b.lower()
        if a in present and b in present and a != b:
            pair = tuple(sorted((a, b)))
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)
            findings.append(
                Finding(
                    issue_type="interaction",
                    severity=inter.severity,
                    drugs=[pair[0], pair[1]],
                    rule_id=f"interaction:{pair[0]}+{pair[1]}",
                    rule_source=inter.source,
                    evidence=inter.description or f"Reference interaction between {pair[0]} and {pair[1]}.",
                    suggested_action=(
                        f"Review whether concurrent {pair[0]} and {pair[1]} is clinically necessary "
                        f"and consider monitoring or alternative therapy."
                    ),
                    title=f"Drug Interaction: {pair[0].title()} + {pair[1].title()}",
                )
            )
    return findings
