"""Checker 5: Multi-Drug Patterns (e.g., Triple Whammy, Dual RAAS Blockade)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from medmitra.models import Drug, Finding, ResolvedMedicine, Severity

_SEVERITY_MAP = {
    "MINOR": Severity.MINOR,
    "MODERATE": Severity.MODERATE,
    "MAJOR": Severity.MAJOR,
    "CRITICAL": Severity.CRITICAL,
}


def load_pattern_rules(path: str | Path) -> list[dict[str, Any]]:
    with Path(path).open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or []


def check_patterns(
    resolved: list[ResolvedMedicine],
    drug_index: dict[str, Drug],
    pattern_rules: list[dict[str, Any]],
) -> list[Finding]:
    """Detect multi-drug class combinations defined in patterns.yaml."""
    class_to_generics: dict[str, set[str]] = {}
    for rm in resolved:
        if rm.status != "verified":
            continue
        for g in rm.generics:
            gl = g.lower()
            drug = drug_index.get(gl)
            if drug and drug.drug_class:
                class_to_generics.setdefault(drug.drug_class.lower(), set()).add(gl)

    findings: list[Finding] = []
    for rule in pattern_rules:
        class_groups = rule.get("class_groups") or []
        if not class_groups:
            continue
        matched_drugs: list[str] = []
        matched_classes: list[str] = []
        all_matched = True

        for group in class_groups:
            group_lower = [c.lower() for c in group]
            found_for_group: list[str] = []
            for cls_name in group_lower:
                if cls_name in class_to_generics:
                    found_for_group.extend(sorted(class_to_generics[cls_name]))
                    if cls_name not in matched_classes:
                        matched_classes.append(cls_name)
            if not found_for_group:
                all_matched = False
                break
            for d in found_for_group:
                if d not in matched_drugs:
                    matched_drugs.append(d)

        if all_matched and matched_drugs:
            sev = _SEVERITY_MAP.get(str(rule.get("severity", "MAJOR")).upper(), Severity.MAJOR)
            findings.append(
                Finding(
                    issue_type="pattern",
                    severity=sev,
                    drugs=matched_drugs,
                    rule_id=str(rule.get("id", "pattern")),
                    rule_source=str(rule.get("source", "Multi-Drug Pattern Rule")),
                    evidence=(
                        f"Concurrent exposure to {', '.join(matched_drugs)} "
                        f"(classes: {', '.join(matched_classes)}). {rule.get('risk', '')}"
                    ).strip(),
                    suggested_action=str(
                        rule.get("action", "Review this multi-drug combination for clinical necessity.")
                    ),
                    title=str(rule.get("name", rule.get("id", "Multi-Drug Pattern"))),
                )
            )
    return findings
