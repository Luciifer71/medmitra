"""Deterministic ranker, alert merging, and alert-budget enforcement."""
from __future__ import annotations

from dataclasses import dataclass, field

from medmitra.models import Alert, Finding, Patient, Severity


@dataclass
class RankingConfig:
    """Configurable scoring weights (provisional prototype defaults; NOT clinically validated)."""
    severity_weights: dict[Severity, float] = field(
        default_factory=lambda: {
            Severity.CRITICAL: 10.0,
            Severity.MAJOR: 6.0,
            Severity.MODERATE: 3.0,
            Severity.MINOR: 1.0,
        }
    )
    age_65_multiplier: float = 1.25
    low_egfr_threshold: float = 60.0
    low_egfr_multiplier: float = 1.35
    polypharmacy_threshold: int = 8
    polypharmacy_multiplier: float = 1.15
    non_critical_budget: int = 3
    note: str = "Provisional prototype weights; not clinically validated."


def compute_patient_risk_multiplier(
    patient: Patient,
    resolved_count: int,
    config: RankingConfig | None = None,
) -> float:
    """Compute patient-risk multiplier from age >= 65, low eGFR, and >= 8 medicines."""
    cfg = config or RankingConfig()
    mult = 1.0
    if patient.age is not None and patient.age >= 65:
        mult *= cfg.age_65_multiplier
    if patient.egfr is not None and patient.egfr < cfg.low_egfr_threshold:
        mult *= cfg.low_egfr_multiplier
    if max(len(patient.medicines), resolved_count) >= cfg.polypharmacy_threshold:
        mult *= cfg.polypharmacy_multiplier
    return round(mult, 4)


def merge_overlapping_findings(findings: list[Finding]) -> list[list[Finding]]:
    """Group overlapping findings (same issue+drugs, or pairwise subsets of a multi-drug pattern)."""
    if not findings:
        return []

    patterns = [f for f in findings if f.issue_type == "pattern"]
    groups: list[list[Finding]] = []
    consumed: set[int] = set()

    # 1. Start groups for multi-drug patterns and absorb subset pairwise interactions
    for idx, pat in enumerate(findings):
        if pat.issue_type != "pattern":
            continue
        pat_drugs = {d.lower() for d in pat.drugs}
        group = [pat]
        consumed.add(idx)
        for jdx, other in enumerate(findings):
            if jdx in consumed:
                continue
            other_drugs = {d.lower() for d in other.drugs}
            if other.issue_type == "interaction" and other_drugs.issubset(pat_drugs):
                group.append(other)
                consumed.add(jdx)
            elif pat.rule_id == "triple-whammy" and other.issue_type == "renal" and other_drugs.issubset(pat_drugs):
                group.append(other)
                consumed.add(jdx)
        groups.append(group)

    # 2. Group remaining findings that share exact (issue_type, frozenset(drugs))
    by_key: dict[tuple[str, frozenset[str]], list[Finding]] = {}
    for idx, f in enumerate(findings):
        if idx in consumed:
            continue
        key = (f.issue_type, frozenset(d.lower() for d in f.drugs))
        by_key.setdefault(key, []).append(f)

    groups.extend(by_key.values())
    return groups


def score_finding_group(
    group: list[Finding],
    patient: Patient,
    resolved_count: int,
    config: RankingConfig | None = None,
) -> float:
    """Compute priority = max(severity_weight) * patient_risk (+ small type tie-breaker)."""
    cfg = config or RankingConfig()
    max_sev = max(f.severity for f in group)
    base_weight = cfg.severity_weights.get(max_sev, 3.0)
    risk = compute_patient_risk_multiplier(patient, resolved_count, cfg)

    # Deterministic tie-breaker so multi-drug patterns > duplicates > cascades > single checks
    primary_type = group[0].issue_type
    type_bonus = {
        "pattern": 0.5,
        "contraindication": 0.4,
        "interaction": 0.3,
        "duplicate": 0.25,
        "cascade": 0.2,
        "renal": 0.1,
    }.get(primary_type, 0.0)

    return round(base_weight * risk + type_bonus, 3)


def apply_alert_budget(
    alerts: list[Alert],
    non_critical_budget: int = 3,
) -> tuple[list[Alert], list[Alert]]:
    """Always keep all CRITICAL alerts; keep at most `non_critical_budget` non-critical alerts."""
    sorted_alerts = sorted(alerts, key=lambda a: (a.severity == Severity.CRITICAL, a.priority), reverse=True)
    top_alerts: list[Alert] = []
    other_findings: list[Alert] = []
    non_critical_count = 0

    for alert in sorted_alerts:
        if alert.severity == Severity.CRITICAL:
            top_alerts.append(alert)
        elif non_critical_count < non_critical_budget:
            top_alerts.append(alert)
            non_critical_count += 1
        else:
            other_findings.append(alert)

    return top_alerts, other_findings
