"""Main 7-stage MedMitra pipeline exposing review_patient(patient)."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from medmitra.adapter import adapt_patient_record, load_drugs, load_interactions
from medmitra.checkers import (
    check_cascades,
    check_contraindications,
    check_duplicates,
    check_pairwise,
    check_patterns,
    check_renal,
    load_cascade_rules,
    load_pattern_rules,
    load_renal_rules,
)
from medmitra.coverage import build_coverage_summary
from medmitra.explainer import build_alert_from_group
from medmitra.models import Alert, Drug, Interaction, Patient, PatientReport
from medmitra.ranker import (
    RankingConfig,
    apply_alert_budget,
    merge_overlapping_findings,
    score_finding_group,
)
from medmitra.resolver import ResolverConfig, resolve_medicines

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@dataclass
class ReferenceData:
    drugs: dict[str, Drug]
    interactions: list[Interaction]
    cascade_rules: list[dict[str, Any]]
    pattern_rules: list[dict[str, Any]]
    renal_rules: list[dict[str, Any]]


def load_default_reference_data(base_dir: Path | None = None) -> ReferenceData:
    root = base_dir or PROJECT_ROOT
    return ReferenceData(
        drugs=load_drugs(root / "data" / "mock" / "mock_drugs.csv"),
        interactions=load_interactions(root / "data" / "mock" / "mock_interactions.csv"),
        cascade_rules=load_cascade_rules(root / "rules" / "cascades.yaml"),
        pattern_rules=load_pattern_rules(root / "rules" / "patterns.yaml"),
        renal_rules=load_renal_rules(root / "rules" / "renal_rules.yaml"),
    )


def review_patient(
    patient: Patient | dict[str, Any],
    ref_data: ReferenceData | None = None,
    resolver_config: ResolverConfig | None = None,
    ranking_config: RankingConfig | None = None,
    manual_confirmations: dict[str, str] | None = None,
    data_warnings: list[str] | None = None,
) -> PatientReport:
    """Run the full 7-stage MedMitra medication-safety pipeline on a Patient."""
    refs = ref_data or load_default_reference_data()
    warnings = list(data_warnings or [])

    if isinstance(patient, dict):
        patient_obj, adapter_warnings = adapt_patient_record(patient)
        warnings.extend(adapter_warnings)
    else:
        patient_obj = patient
        if patient_obj.egfr is None and not any("eGFR" in w for w in warnings):
            warnings.append("eGFR is missing; renal-dose checks will be skipped.")

    # Stage 2: Name Resolver
    resolved = resolve_medicines(
        patient_obj.medicines,
        refs.drugs,
        config=resolver_config,
        manual_confirmations=manual_confirmations,
    )

    # Stage 3: Six Deterministic Checkers
    checks_performed: list[str] = []
    checks_skipped: list[str] = []
    all_findings = []

    all_findings.extend(check_pairwise(resolved, refs.interactions))
    checks_performed.append("Pairwise Interactions")

    all_findings.extend(check_duplicates(resolved, refs.drugs))
    checks_performed.append("Duplicate Therapy")

    if patient_obj.egfr is not None:
        all_findings.extend(check_renal(patient_obj, resolved, refs.drugs, refs.renal_rules))
        checks_performed.append("Renal Dose")
    else:
        checks_skipped.append("Renal Dose (skipped: eGFR unavailable or invalid)")

    if patient_obj.pregnant is not None:
        all_findings.extend(check_contraindications(patient_obj, resolved, refs.drugs))
        checks_performed.append("Contraindications (Pregnancy)")
    else:
        checks_skipped.append("Contraindications (skipped: pregnancy status not supplied)")

    all_findings.extend(check_patterns(resolved, refs.drugs, refs.pattern_rules))
    checks_performed.append("Multi-Drug Patterns")

    all_findings.extend(check_cascades(patient_obj, resolved, refs.drugs, refs.cascade_rules))
    checks_performed.append("Prescribing Cascades")

    # Stage 4 & 5: Merge, Rank, Budget & Explain
    groups = merge_overlapping_findings(all_findings)
    verified_count = sum(1 for rm in resolved if rm.status == "verified")
    r_cfg = ranking_config or RankingConfig()

    alerts: list[Alert] = []
    for group in groups:
        priority = score_finding_group(group, patient_obj, verified_count, r_cfg)
        alerts.append(build_alert_from_group(group, priority, patient_obj))

    top_alerts, other_findings = apply_alert_budget(alerts, r_cfg.non_critical_budget)

    # Stage 6: Coverage Note
    cov = build_coverage_summary(
        patient=patient_obj,
        resolved=resolved,
        checks_performed=checks_performed,
        checks_skipped=checks_skipped,
        data_warnings=warnings,
        has_findings=bool(alerts),
    )

    return PatientReport(
        patient=patient_obj,
        top_alerts=top_alerts,
        other_findings=other_findings,
        coverage_note=cov["coverage_note"],
        data_warnings=warnings,
        resolved_medicines=resolved,
        checks_performed=checks_performed,
        checks_skipped=checks_skipped,
    )
