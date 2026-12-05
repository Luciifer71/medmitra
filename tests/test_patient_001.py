from medmitra.adapter import load_patients
from medmitra.pipeline import PROJECT_ROOT, load_default_reference_data, review_patient


def test_patient_001_worked_example():
    refs = load_default_reference_data()
    patients = dict((p.patient_id, (p, w)) for p, w in load_patients(PROJECT_ROOT / "data" / "mock" / "mock_patients.json"))
    p001, warnings = patients["P001"]

    report = review_patient(p001, ref_data=refs, data_warnings=warnings)

    # 4 raw entries -> 5 active-ingredient occurrences -> 4 unique ingredients
    assert len(report.resolved_medicines) == 4
    occurrences = sum(len(rm.generics) for rm in report.resolved_medicines if rm.status == "verified")
    unique = {g for rm in report.resolved_medicines if rm.status == "verified" for g in rm.generics}
    assert occurrences == 5
    assert unique == {"telmisartan", "amlodipine", "ibuprofen", "furosemide"}

    # Intended demonstration order:
    # 1. Potential Triple Whammy
    # 2. Possible Duplicate Amlodipine Exposure
    # 3. Possible Prescribing Cascade
    assert len(report.top_alerts) == 3
    assert "triple whammy" in report.top_alerts[0].title.lower()
    assert "duplicate amlodipine" in report.top_alerts[1].title.lower()
    assert "prescribing cascade" in report.top_alerts[2].title.lower()

    # Safety wording boundaries
    for alert in report.top_alerts:
        combined = f"{alert.action} {' '.join(alert.reasoning)} {alert.limitations}".lower()
        assert "stop this medicine" not in combined
        assert "this patient is safe" not in combined
    assert "possible prescribing cascade" in report.top_alerts[2].action.lower()
