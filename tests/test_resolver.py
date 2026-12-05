from medmitra.models import MedicineEntry
from medmitra.pipeline import load_default_reference_data, review_patient
from medmitra.resolver import resolve_medicine


def test_exact_generic_match():
    refs = load_default_reference_data()
    rm = resolve_medicine(MedicineEntry("metformin 500mg"), refs.drugs)
    assert rm.status == "verified"
    assert rm.method == "exact"
    assert rm.generics == ["metformin"]
    assert rm.confidence == 1.0


def test_brand_matches():
    refs = load_default_reference_data()
    for raw, expected in [("Amlong 5", "amlodipine"), ("Brufen 400", "ibuprofen"), ("Lasix 40", "furosemide")]:
        rm = resolve_medicine(MedicineEntry(raw), refs.drugs)
        assert rm.status == "verified"
        assert rm.method == "brand"
        assert rm.generics == [expected]


def test_combination_decomposition():
    refs = load_default_reference_data()
    rm = resolve_medicine(MedicineEntry("Telma-AM 40"), refs.drugs)
    assert rm.status == "verified"
    assert rm.method == "combination"
    assert rm.generics == ["telmisartan", "amlodipine"]


def test_fuzzy_and_phonetic_candidates_stay_ambiguous():
    refs = load_default_reference_data()
    rm_fuzzy = resolve_medicine(MedicineEntry("Amlng 5"), refs.drugs)
    assert rm_fuzzy.status == "ambiguous"
    assert rm_fuzzy.generics == []
    assert len(rm_fuzzy.candidates) >= 1

    rm_phon = resolve_medicine(MedicineEntry("Lasx 40"), refs.drugs)
    assert rm_phon.status == "ambiguous"
    assert rm_phon.generics == []
    assert any("furosemide" in c["generics"] for c in rm_phon.candidates)


def test_ambiguous_medicine_does_not_generate_clinical_alert():
    refs = load_default_reference_data()
    # "Warfrin 5" + "Ecosprin 75": Warfrin is misspelled/ambiguous, must NOT silently trigger Warfarin+Aspirin
    report = review_patient(
        {
            "patient_id": "TEST_AMB",
            "age": 65,
            "egfr": 70,
            "pregnant": False,
            "medicines": [{"raw_text": "Warfrin 5"}, {"raw_text": "Ecosprin 75"}],
        },
        ref_data=refs,
    )
    assert report.top_alerts == []
    assert "Ambiguous candidates" in report.coverage_note


def test_unknown_medicine_handling():
    refs = load_default_reference_data()
    rm = resolve_medicine(MedicineEntry("XYZ Syrup"), refs.drugs)
    assert rm.status == "unresolved"
    assert rm.generics == []
    assert rm.confidence == 0.0
