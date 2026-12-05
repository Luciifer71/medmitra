from medmitra.checkers import (
    check_cascades,
    check_contraindications,
    check_duplicates,
    check_pairwise,
    check_patterns,
    check_renal,
)
from medmitra.models import MedicineEntry, Patient
from medmitra.pipeline import load_default_reference_data
from medmitra.resolver import resolve_medicines


def _make_patient(meds, egfr=70.0, pregnant=False, diagnoses=None):
    return Patient(
        patient_id="TEST",
        age=65,
        weight=65.0,
        egfr=egfr,
        pregnant=pregnant,
        diagnoses=diagnoses or [],
        medicines=[MedicineEntry(**m) if isinstance(m, dict) else MedicineEntry(m) for m in meds],
    )


def test_pairwise_positive_and_negative():
    refs = load_default_reference_data()
    res_pos = resolve_medicines([MedicineEntry("Warf 5"), MedicineEntry("Ecosprin 75")], refs.drugs)
    findings_pos = check_pairwise(res_pos, refs.interactions)
    assert any(f.rule_id == "interaction:aspirin+warfarin" for f in findings_pos)

    res_neg = resolve_medicines([MedicineEntry("Thyronorm 50"), MedicineEntry("Dolo 650")], refs.drugs)
    assert check_pairwise(res_neg, refs.interactions) == []


def test_duplicate_active_ingredients_and_negative():
    refs = load_default_reference_data()
    res_dup = resolve_medicines([MedicineEntry("Combiflam"), MedicineEntry("Brufen 400")], refs.drugs)
    findings = check_duplicates(res_dup, refs.drugs)
    assert any(f.rule_id == "duplicate-generic:ibuprofen" for f in findings)

    res_single = resolve_medicines([MedicineEntry("Brufen 400")], refs.drugs)
    assert check_duplicates(res_single, refs.drugs) == []


def test_renal_check_with_valid_and_missing_egfr():
    refs = load_default_reference_data()
    p_low = _make_patient(["Glycomet 500"], egfr=35.0)
    res = resolve_medicines(p_low.medicines, refs.drugs)
    assert any(f.rule_id == "renal-metformin" for f in check_renal(p_low, res, refs.drugs, refs.renal_rules))

    p_ok = _make_patient(["Glycomet 500"], egfr=80.0)
    assert check_renal(p_ok, res, refs.drugs, refs.renal_rules) == []

    p_missing = _make_patient(["Glycomet 500"], egfr=None)
    assert check_renal(p_missing, res, refs.drugs, refs.renal_rules) == []


def test_contraindications_pregnancy():
    refs = load_default_reference_data()
    p_preg = _make_patient(["Telma 40"], pregnant=True)
    res = resolve_medicines(p_preg.medicines, refs.drugs)
    assert any(f.rule_id == "contraindication:pregnancy:telmisartan" for f in check_contraindications(p_preg, res, refs.drugs))

    p_not_preg = _make_patient(["Telma 40"], pregnant=False)
    assert check_contraindications(p_not_preg, res, refs.drugs) == []


def test_triple_whammy_positive_and_negative():
    refs = load_default_reference_data()
    res_pos = resolve_medicines(
        [MedicineEntry("Telma 40"), MedicineEntry("Brufen 400"), MedicineEntry("Lasix 40")],
        refs.drugs,
    )
    assert any(f.rule_id == "triple-whammy" for f in check_patterns(res_pos, refs.drugs, refs.pattern_rules))

    res_neg = resolve_medicines([MedicineEntry("Telma 40"), MedicineEntry("Lasix 40")], refs.drugs)
    assert not any(f.rule_id == "triple-whammy" for f in check_patterns(res_neg, refs.drugs, refs.pattern_rules))


def test_cascade_chronology_and_limitations():
    refs = load_default_reference_data()
    # Positive chronology
    p_pos = _make_patient(
        [{"raw_text": "Amlong 5", "date": "2026-01-01"}, {"raw_text": "Lasix 40", "date": "2026-04-01"}],
        diagnoses=["Pedal oedema"],
    )
    res_pos = resolve_medicines(p_pos.medicines, refs.drugs)
    f_pos = check_cascades(p_pos, res_pos, refs.drugs, refs.cascade_rules)
    assert len(f_pos) == 1
    assert "Possible prescribing cascade — clinician review required." in f_pos[0].suggested_action

    # Reverse chronology -> should NOT trigger
    p_rev = _make_patient(
        [{"raw_text": "Lasix 40", "date": "2026-01-01"}, {"raw_text": "Amlong 5", "date": "2026-04-01"}],
    )
    res_rev = resolve_medicines(p_rev.medicines, refs.drugs)
    assert check_cascades(p_rev, res_rev, refs.drugs, refs.cascade_rules) == []

    # Missing dates -> triggers with limitation disclosed
    p_nodate = _make_patient(["Amlong 5", "Lasix 40"])
    res_nodate = resolve_medicines(p_nodate.medicines, refs.drugs)
    f_nodate = check_cascades(p_nodate, res_nodate, refs.drugs, refs.cascade_rules)
    assert len(f_nodate) == 1
    assert f_nodate[0].missing_info is not None
    assert "incomplete" in f_nodate[0].evidence.lower()
