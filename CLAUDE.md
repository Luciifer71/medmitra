# HC-04 Project Context and Rules

Give this whole file to any AI assistant before working on this project. Read it fully before answering. Follow every rule in it for the whole chat. If a request conflicts with this file, say so before acting.

---

## 1. Who we are and what this is

- Team: two B.Tech CS students.
- Event: ZENITH 2K26 hackathon (Unstop). 2,000+ registrations.
- Track: Healthcare. Problem Statement ID: **HC-04 - The Medication Safety Second Pair of Eyes**.
- Round 1 (online): submit a PPT on the official template. Deadline 7 Dec 2026, 12:30 PM IST. Shortlisting is rolling, so earlier is better.
- Round 2 (on-site, MLRIT Hyderabad, 18-19 Dec 2026): build a working prototype in 2 days and present to a jury.
- Long-term goal: a tool that real doctors and pharmacists in Indian district hospitals could actually use, not just a demo.

Working name: **Cascade Hunter** (can change).

---

## 2. The problem, in plain words

An elderly patient in a district hospital takes 8+ medicines prescribed by 3 different doctors over 2 years. Nobody has the full list. Three kinds of harm slip through:

1. Dangerous drug combinations.
2. Two drugs doing the same job (duplicate therapy).
3. Doses that are unsafe for the patient's kidneys (based on eGFR).

**Objective:** given a patient's medicine list and basic details, flag the real safety risks, each with a severity and a specific suggested action for the prescriber.

---

## 3. What the organisers give us (from the problem statement)

- A drug reference of about 500 medicines: generic name, class, common brands, renal-adjustment flag, pregnancy category.
- An interaction table of about 2,000 drug pairs with severity.
- 5,000 synthetic patient records: age, weight, eGFR, pregnancy status, diagnoses and a medication list. Medication names are a messy mix of brand and generic, with misspellings, as if handwritten.
- Hidden labels: the true safety issues per patient, plus 300 deliberately seeded "near-miss" cases.

Do not assume any other data exists. If we need something the data does not have, say so clearly and propose a workaround.

---

## 4. Constraints from the problem statement (never break these)

- The medicine list may be incomplete. The system must **never say a list is "safe"**. It may only say "no issue found in the medicines we could check".
- Brand-to-generic matching must happen **before** any safety check. This is a large part of the real difficulty.
- The reference tables are authoritative and complete for this exercise. Treat them as the source of truth.
- No allergy history unless it is in the record.

---

## 5. What we must deliver (scored items)

1. A **prioritised alert list per patient**. Each alert has: issue type (interaction / duplicate therapy / renal dose / contraindication), severity, the drugs involved and a concrete suggested action.
2. **Alert fatigue is scored.** The evaluator rewards catching serious issues and penalises lots of low-severity alerts. A system that flags everything scores near zero. This is the central design lesson.
3. A **fuzzy brand/generic matching module**, with its match accuracy on misspelled inputs reported.
4. **"Confidence and limitations" text on every alert**, plus a mandatory disclaimer that a clinician makes the final decision.
5. **Recall on the 300 seeded near-misses**, reported prominently.
6. Stretch goal: **deprescribing suggestions** for patients on many drugs, with the reasoning shown step by step.

---

## 6. Our winning idea (what makes us different)

Most teams will build "check every drug pair against the table, show all alerts". We do three things they won't:

### 6.1 Prescribing-cascade detection (headline feature)
A prescribing cascade happens when drug A causes a side effect, the side effect is mistaken for a new illness, and drug B is prescribed to treat it. With 3 doctors who don't talk to each other, this is exactly how harm builds up. Pairwise checkers cannot see it.

- Classic example: a calcium channel blocker (e.g. amlodipine) causes ankle swelling, and another doctor adds a diuretic for the swelling.
- Another known one: benzodiazepine leading to an antipsychotic.
- Source of rules: published, validated cascade lists (ThinkCascades lists 9 clinically important cascades; a 2026 Toronto study identified 24 common ones; an Irish national study ranked 5). We encode these as hard-coded rules and cite them.
- If the patient records include prescription dates or order, we can also use **Prescription Sequence Symmetry Analysis (PSSA)**, the standard research method. It compares how often drug B is started after drug A versus before it. A ratio above 1.0 suggests a cascade. This lets us discover cascades from the data, not just from a fixed list. First check whether the data has dates.

### 6.2 Multi-drug pattern detection
Some harm needs 3 drugs together, which pairwise checks miss. Example: the "triple whammy" of an NSAID (e.g. ibuprofen) + an ACE inhibitor or ARB (e.g. telmisartan) + a diuretic, which can damage the kidneys, especially with low eGFR.

### 6.3 Fixed alert budget per patient
Show at most a small number of top alerts per patient (start with 3; tune using the evaluator). Rank by severity × patient risk (age, eGFR, number of drugs). Lower-priority findings go into a collapsed "other findings" section, not the main alert list. This attacks alert fatigue directly.

### 6.4 Smaller but useful touches
- **Combination-pill unpacking:** one Indian brand can contain two drugs (e.g. Telma-AM = telmisartan + amlodipine). Unpack these before checking, or duplicate therapy will be missed.
- **Coverage note on every result:** "Checked 9 of 11 medicines. Could not identify: 'Glycomt 500?', 'XYZ syrup'."
- **"Which doctor to talk to" hint:** if the record shows who prescribed what, point the action at the right prescriber.

---

## 7. Evidence we found (use it on slides; cite the source)

- Alert override rates are huge: one hospital study measured a 95.1% override rate for drug-drug alerts. Reviews report 50% to over 90% for inpatients.
- More alerts made things worse: after a switch to a commercial EHR, alert volume rose 6×, and acceptance of the most severe alerts fell from 100% to 8.4%. This justifies our alert budget.
- Prescribing cascades are an active, recent research topic (multiple studies in Sept-Oct 2026), and researchers say clinicians struggle to spot them.
- LLMs fail in documented ways on medication safety: an NHS real-world evaluation catalogued failure cases, and a Yale deprescribing study found LLM confidence was poorly calibrated. Clinicians are openly frustrated with AI that invents things.
- India-specific: a Feb 2026 study at a Mangalore hospital measured polypharmacy and drug-interaction prevalence in elderly patients.

Sources:
- ThinkCascades (U of T): https://www.pharmacy.utoronto.ca/news-announcements/problem-nobody-sees-how-u-t-experts-are-working-prevent-inappropriate-medication-prescribing
- 24 common cascades (Sept 2026): https://sciencedaily.com/releases/2026/09/260911003843.htm
- Irish national study, 5 cascades: https://www.annfammed.org/page/press-release/prescribing-cascades-ireland
- Cascades in type 2 diabetes (BMC Medicine, 2026): https://eprints.gla.ac.uk/396796/2/396796.pdf
- PSSA step-by-step guide: https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10782776/
- 95.1% override rate: https://pmc.ncbi.nlm.nih.gov/articles/PMC4187095
- 6× alerts, severe acceptance 100% to 8.4%: https://link.springer.com/10.1007%2Fs11606-018-4415-9
- Override ranges 50% to >90%: https://pmc.ncbi.nlm.nih.gov/articles/PMC7646870
- NHS LLM medication-review evaluation: https://arxiv.org/html/2512.21127
- Yale LLM deprescribing study: https://aging.jmir.org/2025/1/e69504
- India polypharmacy study (Mangalore, 2026): https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12893539/

---

## 8. Design rules for building (follow strictly)

1. **Rules and tables decide; AI explains.** Every safety decision (alert or no alert, severity) comes from the reference tables, the cascade rules or deterministic logic. An LLM may only rewrite an already-decided alert into plain language. It must never create, remove or change an alert.
2. **Never invent medical facts.** If a rule, dose limit or cascade is not in the provided tables or a cited source, do not add it. Ask us, or mark it as "needs source".
3. **Matching before checking.** Pipeline order is: clean text → unpack combination brands → match brand/generic → run checks → rank → apply alert budget → explain.
4. **Unmatched drugs are never silently ignored.** They appear in the coverage note.
5. **Every alert shows:** type, severity, drugs involved, suggested action, why (a short reasoning chain), confidence and limitations, and the clinician-decides disclaimer.
6. **Measure everything.** Report match accuracy, recall on serious issues, recall on the 300 near-misses, alerts per patient and low-severity alert volume. Keep a results table we can paste into slides.
7. **Optimise for the real scoring,** not plain accuracy: high recall on serious issues, few low-severity alerts.
8. **Runs offline and fast.** The core engine must work without internet or paid APIs, so it can be demoed live on a laptop.
9. **Simple, readable code.** Python. Small, testable modules. No over-engineering, no unnecessary frameworks.
10. **Keep it honest.** If something is not working or not measured yet, say so plainly. Never present guessed numbers as results.

---

## 9. Suggested system pieces (a starting point, to be refined together)

1. **Data loader:** reads the drug reference, interaction table and patient records.
2. **Name resolver:** brand/generic fuzzy matching (edit distance + phonetic matching such as Double Metaphone + the brand list), plus combination-brand unpacking. Outputs a match and a confidence.
3. **Checkers:**
   - Pairwise interactions (from the table).
   - Duplicate therapy (same drug class).
   - Renal dose (renal flag + eGFR).
   - Contraindications (e.g. pregnancy category + pregnancy status).
   - Multi-drug patterns (e.g. triple whammy).
   - Prescribing cascades (cited rule list; PSSA if dates exist).
4. **Ranker + alert budget:** severity × patient risk, top-N shown.
5. **Explainer:** turns each alert into clear text with action, reasoning and limitations (template first; LLM optional and only for wording).
6. **Evaluator wrapper:** runs the organisers' `evaluate.py` and our own metrics.
7. **Simple UI:** a prescriber screen showing patient summary, top alerts, coverage note and the deprescribing view.

---

## 10. The PPT (Round 1) must cover these four sections

1. **Team & Problem:** Team ID, team name, track, college, Problem ID, target user, one real-world situation, and 1-3 root causes labelled P1, P2, P3.
   - P1: messy brand/generic names and combination pills break any lookup.
   - P2: pairwise-only checks miss cascades and multi-drug patterns, yet still flood doctors with low-value alerts.
   - P3: alerts ignore the patient's own context (age, kidney function), so doctors learn to dismiss all of them.
2. **Our Approach:** the solution in 2-3 sentences; each part, which cause it fixes and how it works; what makes us different.
3. **Design & Tech Stack:** each tool, its role and why we chose it over alternatives; 2-3 key decisions with rejected alternatives and reasons:
   - LLM-only checker (rejected: hallucination risk, poor confidence calibration).
   - Pairwise-only checking (rejected: misses cascades and triple whammy).
   - Flag-everything (rejected: alert fatigue, scores near zero).
4. **Validation & Honesty:** one worked example (input → steps → output); success metrics with targets and how we measure them; biggest risk and mitigation; data used and its source; AI tools used; code repository link (or N/A).

PPT rules: use the official template, name the file `Healthcare_04.pptx` (follow the naming instructions in the organisers' email), and write all slide text ourselves. The evaluator is AI-based and penalises AI-generated content.

---

## 11. Our worked example (draft, refine with real data)

A 72-year-old woman with eGFR 35 is on medicines from a cardiologist, a GP and an orthopaedic doctor: Telma-AM 40/5, Lasix 40, Brufen 400, Glycomet 500, plus others.

- The resolver unpacks Telma-AM into telmisartan + amlodipine.
- Cascade found: amlodipine → ankle swelling → furosemide (Lasix) added. Suggest reviewing the amlodipine instead of continuing the diuretic.
- Triple whammy found: ibuprofen + telmisartan + furosemide with low eGFR. Suggest stopping the NSAID and using a safer painkiller per the prescriber.
- Renal check: metformin with eGFR 35 needs dose review per the reference table.

Shown as a budgeted top-3 list, with a coverage note and the disclaimer.

(Verify every drug, flag and severity against the provided tables before using this in the PPT.)

---

## 12. How to work with us in this chat

- Be direct and practical. Use simple English, no jargon without a one-line explanation.
- Go step by step. Before writing large code, propose the plan and wait for our go-ahead.
- Point out risks, weak assumptions and better options, even if we didn't ask.
- Never claim something works without running or testing it.
- Keep this file as the single source of truth. When we decide something new, tell us what to add to this file.

## 13. Decisions log

(Add new decisions here as we make them, with date and reason.)

- 05 Dec 2026: Chose HC-04. Core differentiators: cascade detection, multi-drug patterns, alert budget, combination-pill unpacking. Rules decide; AI only explains.
