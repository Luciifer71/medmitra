"""Reproducible evaluation harness for MedMitra on labelled synthetic data."""
from __future__ import annotations

import json
import statistics
import time
from pathlib import Path
from typing import Any

from medmitra.adapter import load_patients
from medmitra.pipeline import PROJECT_ROOT, load_default_reference_data, review_patient


def evaluate_dataset(
    patients_path: Path | None = None,
    expected_path: Path | None = None,
) -> dict[str, Any]:
    """Run review_patient() across all labelled patients and compute actual metrics."""
    p_path = patients_path or (PROJECT_ROOT / "data" / "mock" / "mock_patients.json")
    e_path = expected_path or (PROJECT_ROOT / "evaluation" / "expected_results.json")

    ref_data = load_default_reference_data()
    patient_records = load_patients(p_path)
    with e_path.open("r", encoding="utf-8") as f:
        expected_map: dict[str, Any] = json.load(f)

    total_labelled_meds = 0
    correct_meds = 0
    accepted_meds = 0
    wrong_accepted_meds = 0

    total_serious = 0
    detected_serious = 0
    total_expected_rules = 0
    detected_expected_rules = 0

    displayed_total_alerts: list[int] = []
    displayed_non_critical_alerts: list[int] = []
    runtimes_ms: list[float] = []
    per_patient_details: list[dict[str, Any]] = []

    for patient, warnings in patient_records:
        exp = expected_map.get(patient.patient_id)
        if not exp:
            continue

        t0 = time.perf_counter()
        report = review_patient(patient, ref_data=ref_data, data_warnings=warnings)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        runtimes_ms.append(elapsed_ms)

        # Medicine resolution metrics
        exp_meds: dict[str, list[str]] = exp.get("expected_medicines", {})
        resolved_by_raw = {rm.entry.raw_text: rm for rm in report.resolved_medicines}

        for raw_text, expected_generics in exp_meds.items():
            total_labelled_meds += 1
            rm = resolved_by_raw.get(raw_text)
            if rm and rm.status == "verified":
                if sorted(g.lower() for g in rm.generics) == sorted(g.lower() for g in expected_generics):
                    correct_meds += 1

        for rm in report.resolved_medicines:
            if rm.status == "verified":
                accepted_meds += 1
                if rm.entry.raw_text in exp_meds:
                    exp_g = sorted(g.lower() for g in exp_meds[rm.entry.raw_text])
                    got_g = sorted(g.lower() for g in rm.generics)
                    if got_g != exp_g:
                        wrong_accepted_meds += 1
                elif rm.entry.raw_text in exp.get("expected_unresolved", []) or rm.entry.raw_text in exp.get("expected_ambiguous", []):
                    wrong_accepted_meds += 1

        # Rule / serious-issue recall (includes merged findings inside Alert.findings)
        found_rule_ids = {
            f.rule_id
            for alert in (report.top_alerts + report.other_findings)
            for f in alert.findings
        }
        exp_serious = exp.get("expected_serious_rules", [])
        for r_id in exp_serious:
            total_serious += 1
            if r_id in found_rule_ids:
                detected_serious += 1

        exp_rules = exp.get("expected_rules", [])
        for r_id in exp_rules:
            total_expected_rules += 1
            if r_id in found_rule_ids:
                detected_expected_rules += 1

        non_crit_shown = sum(1 for a in report.top_alerts if a.severity.name != "CRITICAL")
        displayed_total_alerts.append(len(report.top_alerts))
        displayed_non_critical_alerts.append(non_crit_shown)

        per_patient_details.append(
            {
                "patient_id": patient.patient_id,
                "runtime_ms": round(elapsed_ms, 2),
                "top_alerts": len(report.top_alerts),
                "other_findings": len(report.other_findings),
                "detected_rules": sorted(found_rule_ids),
            }
        )

    name_match_accuracy = (correct_meds / total_labelled_meds * 100.0) if total_labelled_meds else 0.0
    wrong_match_rate = (wrong_accepted_meds / accepted_meds * 100.0) if accepted_meds else 0.0
    serious_recall = (detected_serious / total_serious * 100.0) if total_serious else 0.0
    overall_rule_recall = (detected_expected_rules / total_expected_rules * 100.0) if total_expected_rules else 0.0

    return {
        "patients_evaluated": len(per_patient_details),
        "name_match_accuracy_pct": round(name_match_accuracy, 2),
        "correct_meds": correct_meds,
        "total_labelled_meds": total_labelled_meds,
        "wrong_match_rate_pct": round(wrong_match_rate, 2),
        "wrong_accepted_meds": wrong_accepted_meds,
        "accepted_meds": accepted_meds,
        "serious_issue_recall_pct": round(serious_recall, 2),
        "detected_serious": detected_serious,
        "total_serious": total_serious,
        "overall_rule_recall_pct": round(overall_rule_recall, 2),
        "detected_expected_rules": detected_expected_rules,
        "total_expected_rules": total_expected_rules,
        "near_miss_recall": "Official near-miss evaluation pending organiser dataset.",
        "avg_displayed_alerts": round(statistics.mean(displayed_total_alerts), 2) if displayed_total_alerts else 0.0,
        "avg_non_critical_displayed": round(statistics.mean(displayed_non_critical_alerts), 2) if displayed_non_critical_alerts else 0.0,
        "max_non_critical_displayed": max(displayed_non_critical_alerts) if displayed_non_critical_alerts else 0,
        "avg_runtime_ms": round(statistics.mean(runtimes_ms), 3) if runtimes_ms else 0.0,
        "max_runtime_ms": round(max(runtimes_ms), 3) if runtimes_ms else 0.0,
        "details": per_patient_details,
    }


def format_report(metrics: dict[str, Any]) -> str:
    lines = [
        "=== MedMitra Synthetic Evaluation Summary ===",
        f"Patients evaluated        : {metrics['patients_evaluated']}",
        f"Name-match accuracy       : {metrics['name_match_accuracy_pct']}% ({metrics['correct_meds']}/{metrics['total_labelled_meds']})",
        f"Wrong-match rate          : {metrics['wrong_match_rate_pct']}% ({metrics['wrong_accepted_meds']}/{metrics['accepted_meds']})",
        f"Serious-issue recall      : {metrics['serious_issue_recall_pct']}% ({metrics['detected_serious']}/{metrics['total_serious']})",
        f"All-rule recall           : {metrics['overall_rule_recall_pct']}% ({metrics['detected_expected_rules']}/{metrics['total_expected_rules']})",
        f"Near-miss recall          : {metrics['near_miss_recall']}",
        f"Avg displayed alerts/pt   : {metrics['avg_displayed_alerts']} (non-critical avg: {metrics['avg_non_critical_displayed']}, max: {metrics['max_non_critical_displayed']})",
        f"review_patient() runtime  : {metrics['avg_runtime_ms']} ms avg (max: {metrics['max_runtime_ms']} ms)",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    results = evaluate_dataset()
    print(format_report(results))
