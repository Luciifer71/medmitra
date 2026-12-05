# MedMitra

**Your second pair of eyes on every prescription.**

MedMitra is a medication safety second pair of eyes for Indian district hospitals. Give it a patient's full medicine list (messy brand names, misspellings, combination pills) and basic details (age, kidney function, pregnancy). It returns the few safety issues that matter, each with a severity, a suggested action and the reasoning behind it.

Built for ZENITH 2K26, problem statement HC-04.

## What makes it different

- **Prescribing-cascade detection:** spots a drug that was likely prescribed to treat a side effect of another drug, often by a different doctor.
- **Multi-drug patterns:** catches harmful three-drug combinations that pairwise checkers miss.
- **Alert budget:** shows only the top few alerts per patient (critical alerts are always shown), to avoid alert fatigue.
- **Honest coverage:** lists every medicine it could not identify. It never says a list is "safe".
- **Rules decide, AI only rewords:** every alert comes from reference tables and cited rule files.

> MedMitra is a decision aid. A clinician makes the final decision.

## Status

Early prototype. Currently runs on mock data made by the team for testing, not on real patient data.

## Project layout

```
medmitra/          core engine (adapter, resolver, checkers, ranker, explainer)
medmitra/checkers/ one module per safety check
rules/           cascade and multi-drug rules, each with its source
data/mock/       test data made by the team
data/real/       organisers' dataset (not committed)
app/             Streamlit prescriber screen
tests/           pytest tests
docs/            design notes
CLAUDE.md        project context and rules for AI assistants
```

## Run it

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
pytest
streamlit run app/streamlit_app.py
```
