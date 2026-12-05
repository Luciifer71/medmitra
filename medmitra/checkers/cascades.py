"""Checker 6: Prescribing Cascade Detection."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from medmitra.adapter import normalize_date_sort_key
from medmitra.models import Drug, Finding, Patient, ResolvedMedicine, Severity


def load_cascade_rules(path: str | Path) -> list[dict[str, Any]]:
    with Path(path).open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or []


def check_cascades(
    patient: Patient,
    resolved: list[ResolvedMedicine],
    drug_index: dict[str, Drug],
    cascade_rules: list[dict[str, Any]],
) -> list[Finding]:
    """Detect possible prescribing cascades using drug classes, dates, and diagnoses."""
    # Build list of (generic, drug_class, raw_text, date_str, sort_key)
    med_records: list[tuple[str, str, str, str | None, tuple[int, int, int] | None]] = []
    for rm in resolved:
        if rm.status != "verified":
            continue
        d_key = normalize_date_sort_key(rm.entry.date)
        for g in rm.generics:
            gl = g.lower()
            drug = drug_index.get(gl)
            if drug and drug.drug_class:
                med_records.append((gl, drug.drug_class.lower(), rm.entry.raw_text, rm.entry.date, d_key))

    diag_text = " | ".join(patient.diagnoses).lower()
    findings: list[Finding] = []

    for rule in cascade_rules:
        index_classes = {c.lower() for c in (rule.get("index_classes") or [])}
        marker_classes = {c.lower() for c in (rule.get("marker_classes") or [])}
        if not index_classes or not marker_classes:
            continue

        index_hits = [m for m in med_records if m[1] in index_classes]
        marker_hits = [m for m in med_records if m[1] in marker_classes]
        if not index_hits or not marker_hits:
            continue

        for idx_g, _, idx_raw, idx_date, idx_key in index_hits:
            for mrk_g, _, mrk_raw, mrk_date, mrk_key in marker_hits:
                if idx_g == mrk_g:
                    continue

                # If both dates are present and marker was clearly started BEFORE index, skip
                if idx_key is not None and mrk_key is not None and mrk_key < idx_key:
                    continue

                chronology_note = ""
                missing_info: str | None = None
                if idx_key is not None and mrk_key is not None:
                    chronology_note = (
                        f"Timeline: {idx_raw} ({idx_date}) preceded {mrk_raw} ({mrk_date})."
                    )
                else:
                    chronology_note = "Prescription dates are incomplete; chronological sequence could not be verified."
                    missing_info = "Missing prescription start dates or clinical indication for the second medicine."

                side_effect = str(rule.get("side_effect", "adverse effect"))
                oedema_hint = ""
                if "oedema" in side_effect.lower() and ("oedema" in diag_text or "edema" in diag_text):
                    oedema_hint = " Documented oedema in patient record aligns with this potential adverse effect."

                raw_action = str(rule.get("action", f"Assess whether {mrk_g} was started for a side effect of {idx_g}."))
                if not raw_action.lower().startswith("possible prescribing cascade"):
                    raw_action = f"Possible prescribing cascade — clinician review required. {raw_action}"

                findings.append(
                    Finding(
                        issue_type="cascade",
                        severity=Severity.MODERATE,
                        drugs=[idx_g, mrk_g],
                        rule_id=f"cascade:{rule.get('id', 'cascade')}",
                        rule_source=str(rule.get("source", "Prescribing Cascade Rule")),
                        evidence=(
                            f"Possible prescribing cascade — clinician review required. "
                            f"{idx_g.title()} can cause {side_effect}, and {mrk_g} may have been added to treat it. "
                            f"{chronology_note}{oedema_hint}"
                        ).strip(),
                        missing_info=missing_info or "Prescribing indication for the second medicine was not recorded.",
                        suggested_action=raw_action,
                        title=f"Possible Prescribing Cascade: {idx_g.title()} -> {mrk_g.title()}",
                    )
                )
    return findings
