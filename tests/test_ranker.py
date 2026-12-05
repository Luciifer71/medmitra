from medmitra.adapter import adapt_patient_record
from medmitra.models import Alert, Finding, Patient, Severity
from medmitra.pipeline import load_default_reference_data, review_patient
from medmitra.ranker import apply_alert_budget, merge_overlapping_findings


def test_alert_merging_preserves_contributing_findings():
    f_pat = Finding("pattern", Severity.CRITICAL, ["ibuprofen", "telmisartan", "furosemide"], "triple-whammy", "S1", "E1")
    f_int = Finding("interaction", Severity.MODERATE, ["ibuprofen", "telmisartan"], "int:1", "S2", "E2")
    groups = merge_overlapping_findings([f_pat, f_int])
    assert len(groups) == 1
    assert len(groups[0]) == 2


def test_top_three_budget_and_critical_preservation():
    alerts = [
        Alert([], 100.0, "a1", [], "c", "l", severity=Severity.CRITICAL, title="Crit 1"),
        Alert([], 95.0, "a2", [], "c", "l", severity=Severity.CRITICAL, title="Crit 2"),
        Alert([], 90.0, "a3", [], "c", "l", severity=Severity.CRITICAL, title="Crit 3"),
        Alert([], 85.0, "a4", [], "c", "l", severity=Severity.CRITICAL, title="Crit 4"),
        Alert([], 50.0, "a5", [], "c", "l", severity=Severity.MAJOR, title="NonCrit 1"),
        Alert([], 40.0, "a6", [], "c", "l", severity=Severity.MODERATE, title="NonCrit 2"),
        Alert([], 30.0, "a7", [], "c", "l", severity=Severity.MODERATE, title="NonCrit 3"),
        Alert([], 20.0, "a8", [], "c", "l", severity=Severity.MINOR, title="NonCrit 4"),
    ]
    top, other = apply_alert_budget(alerts, non_critical_budget=3)
    # All 4 critical alerts preserved + 3 non-critical = 7 in top; 1 non-critical in other
    assert len(top) == 7
    assert sum(1 for a in top if a.severity == Severity.CRITICAL) == 4
    assert len(other) == 1
    assert other[0].title == "NonCrit 4"


def test_adapter_flags_invalid_and_missing_values():
    patient, warnings = adapt_patient_record(
        {
            "patient_id": "BAD1",
            "age": -5,
            "egfr": 250,
            "medicines": [{"raw_text": "Amlong 5"}],
        }
    )
    assert patient.age is None
    assert patient.egfr is None
    assert any("Impossible age" in w for w in warnings)
    assert any("Invalid eGFR" in w for w in warnings)


def test_coverage_note_on_no_findings_never_says_safe():
    refs = load_default_reference_data()
    report = review_patient(
        {
            "patient_id": "SAFE_NEG",
            "age": 35,
            "egfr": 95,
            "pregnant": False,
            "medicines": [{"raw_text": "Dolo 650"}, {"raw_text": "XYZ Syrup"}],
        },
        ref_data=refs,
    )
    assert report.top_alerts == []
    assert "No issue found in the medicines we could check." in report.coverage_note
    assert "XYZ Syrup" in report.coverage_note
    assert "completely safe" not in report.coverage_note.lower()
