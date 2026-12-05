# MedMitra

**Your second pair of eyes on every prescription.**

MedMitra is an offline-first medication-safety clinical decision-support prototype developed by Sutra Labs for Healthcare Problem **HC-04** (ZENITH 2K26). It processes a patient's medicine list (including Indian brand names, misspellings, and combination products) and basic patient context (age, eGFR, pregnancy status, diagnoses) to surface prioritised safety alerts with transparent reasoning, evidence sources, and coverage notes.

> **Disclaimer:** MedMitra is a clinical decision-support prototype. Findings require qualified clinician review and are not medical diagnoses or treatment instructions.

## Key Capabilities

- **Data Adapter (`medmitra/adapter.py`):** Normalises CSV, JSON, and Excel records, validates numeric ranges, flags impossible values, and reports missing eGFR instead of assuming one.
- **Name Resolver (`medmitra/resolver.py`):** Exact generic matching, verified Indian brand lookup, combination-product decomposition (e.g. `Telma-AM 40` -> `telmisartan` + `amlodipine`), RapidFuzz similarity, and Metaphone phonetic candidate generation. Unconfirmed fuzzy/phonetic matches are marked ambiguous and never silently enter clinical checks.
- **Six Deterministic Safety Checkers (`medmitra/checkers/`):**
  1. Pairwise drug interactions (`pairwise.py`)
  2. Duplicate active-ingredient and therapeutic-class therapy (`duplicate.py`)
  3. Renal dose review against eGFR (`renal.py`)
  4. Pregnancy contraindication checks (`contraindication.py`)
  5. Multi-drug patterns such as Triple Whammy (`patterns.py`)
  6. Prescribing cascades with chronology & limitation disclosure (`cascades.py`)
- **Ranker & Alert Budget (`medmitra/ranker.py`):** Scores `Severity Weight × Patient Risk`, merges overlapping findings, preserves all critical alerts, and limits non-critical upfront alerts to 3 (with remaining findings in `Other Findings`).
- **Coverage Note (`medmitra/coverage.py`):** Reports resolved/unresolved medicines, ingredient counts, skipped checks, and data warnings. Never states that a patient is "safe".

## Setup & Installation

```bash
pip install -r requirements.txt
```

## Run Automated Tests

```bash
python -m pytest -q
```

## Run Synthetic Evaluation

```bash
python -m evaluation.evaluate
```

## Launch Streamlit Interface

```bash
python -m streamlit run app.py
```

(Or `python -m streamlit run app/streamlit_app.py`.)

## Status

Round 1 prototype running offline on a 30-patient synthetic demonstration dataset (`data/mock/`) and cited YAML rule files (`rules/`). Official organiser dataset and 300 near-miss evaluation are pending organiser data release.
