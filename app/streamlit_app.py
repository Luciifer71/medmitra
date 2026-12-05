"""MedMitra Streamlit Prescriber Interface (Round 1 Synthetic Demonstration)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from evaluation.evaluate import evaluate_dataset
from medmitra.adapter import load_patients
from medmitra.models import Alert, Severity
from medmitra.pipeline import load_default_reference_data, review_patient

st.set_page_config(
    page_title="MedMitra — Medication Safety Intelligence",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Clean clinical styling: white background, navy/slate typography, restrained borders
st.markdown(
    """
    <style>
    .stApp { background-color: #ffffff; color: #0f172a; }
    .stApp h1, .stApp h2, .stApp h3, .stApp p, .stApp label { color: #0f172a; }
    [data-testid="stMetricLabel"] { color: #475569 !important; font-weight: 600; }
    [data-testid="stMetricValue"] { color: #0f172a !important; font-size: 1.5rem !important; }
    [data-testid="stSidebar"] { background-color: #f8fafc; border-right: 1px solid #e2e8f0; }
    [data-testid="stSidebar"] * { color: #0f172a; }
    .mm-header-badge {
        display: inline-block;
        padding: 2px 10px;
        font-size: 12px;
        font-weight: 600;
        color: #1e3a5f;
        background-color: #eef2f7;
        border: 1px solid #cbd5e1;
        border-radius: 4px;
        margin-bottom: 6px;
    }
    .mm-card {
        background-color: #ffffff;
        border: 1px solid #cbd5e1;
        border-left: 5px solid #1e3a5f;
        border-radius: 6px;
        padding: 14px 18px;
        margin-bottom: 12px;
    }
    .mm-card-critical { border-left-color: #991b1b; background-color: #fefafa; }
    .mm-card-major { border-left-color: #b45309; background-color: #fffdf8; }
    .mm-card-moderate { border-left-color: #1e3a5f; background-color: #f8fafc; }
    .mm-priority-tag {
        display: inline-block;
        font-size: 12px;
        font-weight: 600;
        padding: 2px 8px;
        border-radius: 4px;
        background-color: #e2e8f0;
        color: #0f172a;
    }
    .mm-disclaimer {
        background-color: #f8fafc;
        border: 1px solid #cbd5e1;
        border-radius: 6px;
        padding: 12px 16px;
        font-size: 13px;
        color: #334155;
        margin-top: 16px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def _get_refs():
    return load_default_reference_data(ROOT_DIR)


@st.cache_data
def _get_patients():
    return load_patients(ROOT_DIR / "data" / "mock" / "mock_patients.json")


def _render_alert_card(idx: int, alert: Alert, patient_id: str) -> None:
    sev_class = {
        Severity.CRITICAL: "mm-card-critical",
        Severity.MAJOR: "mm-card-major",
        Severity.MODERATE: "mm-card-moderate",
    }.get(alert.severity, "mm-card-moderate")

    sev_label = {
        Severity.CRITICAL: "CRITICAL PRIORITY",
        Severity.MAJOR: "HIGH PRIORITY",
        Severity.MODERATE: "MODERATE PRIORITY",
        Severity.MINOR: "LOW PRIORITY",
    }.get(alert.severity, "REVIEW")

    drugs_involved = sorted({d.title() for f in alert.findings for d in f.drugs})
    sources = []
    for f in alert.findings:
        if f.rule_source and f.rule_source not in sources:
            sources.append(f.rule_source)

    review_key = f"reviewed_{patient_id}_{idx}_{alert.title}"
    reviewed = st.session_state.get(review_key, False)
    status_suffix = " (Marked reviewed in session)" if reviewed else ""

    st.markdown(
        f"""
        <div class="mm-card {sev_class}">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
                <strong style="font-size:16px; color:#0f172a;">{idx}. {alert.title}{status_suffix}</strong>
                <span class="mm-priority-tag">{sev_label} · Score {alert.priority:.2f}</span>
            </div>
            <div style="font-size:13px; color:#334155; margin-bottom:6px;">
                <strong>Medicines involved:</strong> {', '.join(drugs_involved)}
            </div>
            <div style="font-size:14px; color:#0f172a; margin-bottom:6px;">
                <strong>Suggested clinician action:</strong> {alert.action}
            </div>
            <div style="font-size:13px; color:#334155; margin-bottom:4px;">
                <strong>Reasoning:</strong> {' '.join(alert.reasoning)}
            </div>
            <div style="font-size:12px; color:#475569; margin-bottom:4px;">
                <strong>Evidence source:</strong> {'; '.join(sources)}
            </div>
            <div style="font-size:12px; color:#64748b;">
                <strong>Limitations:</strong> {alert.limitations}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.checkbox("Mark alert as reviewed (current session)", key=review_key)


def main() -> None:
    refs = _get_refs()
    patient_records = _get_patients()

    if "manual_confirmations" not in st.session_state:
        st.session_state["manual_confirmations"] = {}

    # Header
    st.markdown('<div class="mm-header-badge">Synthetic Demo — No Real Patient Data</div>', unsafe_allow_html=True)
    st.title("MedMitra")
    st.caption("Medication Safety Intelligence · Offline Deterministic Clinical Decision-Support Prototype")

    # Sidebar
    with st.sidebar:
        st.header("Patient Selection")
        search_q = st.text_input("Search patient ID or label", value="").strip().lower()
        filtered = [
            (p, w) for p, w in patient_records
            if not search_q or search_q in p.patient_id.lower() or (p.label and search_q in p.label.lower())
        ]
        if not filtered:
            filtered = patient_records

        options = [f"{p.patient_id} — {p.label or 'Synthetic Case'}" for p, _ in filtered]
        selected_label = st.selectbox("Select Patient", options, index=0)
        selected_idx = options.index(selected_label)
        patient, data_warnings = filtered[selected_idx]

        st.divider()
        st.subheader("Dataset Information")
        st.write(f"- Drug reference records: **{len(refs.drugs)}**")
        st.write(f"- Interaction pairs: **{len(refs.interactions)}**")
        st.write(f"- Cascade rules: **{len(refs.cascade_rules)}**")
        st.write(f"- Multi-drug patterns: **{len(refs.pattern_rules)}**")
        st.write(f"- Renal rules: **{len(refs.renal_rules)}**")
        st.write(f"- Synthetic patients: **{len(patient_records)}**")

        st.divider()
        st.subheader("Evaluation")
        if st.button("Run Synthetic Evaluation"):
            st.session_state["eval_metrics"] = evaluate_dataset()
        if "eval_metrics" in st.session_state:
            m = st.session_state["eval_metrics"]
            st.write(f"Name-match accuracy: **{m['name_match_accuracy_pct']}%**")
            st.write(f"Wrong-match rate: **{m['wrong_match_rate_pct']}%**")
            st.write(f"Serious-issue recall: **{m['serious_issue_recall_pct']}%**")
            st.write(f"Avg alerts/patient: **{m['avg_displayed_alerts']}**")
            st.write(f"Avg runtime: **{m['avg_runtime_ms']} ms**")
            st.caption(m["near_miss_recall"])

    # Run 7-stage pipeline
    patient_confirmations = st.session_state["manual_confirmations"].get(patient.patient_id, {})
    report = review_patient(
        patient,
        ref_data=refs,
        manual_confirmations=patient_confirmations,
        data_warnings=data_warnings,
    )

    # A. Patient Overview
    st.subheader("A. Patient Overview")
    verified_occurrences = sum(len(rm.generics) for rm in report.resolved_medicines if rm.status == "verified")
    unique_generics = len({g for rm in report.resolved_medicines if rm.status == "verified" for g in rm.generics})

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Patient ID", patient.patient_id)
    c2.metric("Age", f"{patient.age} yrs" if patient.age is not None else "Missing")
    c3.metric("eGFR", f"{patient.egfr:g}" if patient.egfr is not None else "Missing")
    c4.metric("Pregnancy", "Yes" if patient.pregnant is True else ("No" if patient.pregnant is False else "Not supplied"))
    c5.metric("Raw Medicines", len(patient.medicines))
    c6.metric("Resolved Ingredients", f"{verified_occurrences} ({unique_generics} unique)")

    if patient.diagnoses:
        st.write(f"**Documented Diagnoses / Context:** {', '.join(patient.diagnoses)}")

    # D. Prioritised Alerts (placed prominently near top so 3 main findings are visible on 16:9 screen)
    st.subheader("D. Prioritised Alerts")
    if not report.top_alerts and not report.other_findings:
        st.info("No issue found in the medicines we could check.")
    else:
        for i, alert in enumerate(report.top_alerts, start=1):
            _render_alert_card(i, alert, patient.patient_id)

    # E. Other Findings
    with st.expander(f"Other Findings ({len(report.other_findings)})", expanded=False):
        if not report.other_findings:
            st.write("No additional lower-priority findings.")
        else:
            for i, alert in enumerate(report.other_findings, start=1):
                _render_alert_card(i, alert, patient.patient_id)

    # B. Original Medicine List & C. Resolved Medicines side-by-side
    col_orig, col_res = st.columns([1, 2])
    with col_orig:
        st.subheader("B. Original Medicine List")
        orig_rows = [
            {
                "Raw Entry": m.raw_text,
                "Date": m.date or "—",
                "Prescriber": m.prescriber or "—",
            }
            for m in patient.medicines
        ]
        st.dataframe(pd.DataFrame(orig_rows), width="stretch", hide_index=True)

    with col_res:
        st.subheader("C. Resolved Medicines")
        res_rows = []
        for rm in report.resolved_medicines:
            if rm.status == "verified":
                ing_str = ", ".join(g.title() for g in rm.generics)
                method_str = f"Combination ({len(rm.generics)})" if rm.method == "combination" else rm.method.title()
            else:
                ing_str = "— (not entered into checks)"
                method_str = rm.method.title()
            res_rows.append(
                {
                    "Raw Entry": rm.entry.raw_text,
                    "Matched Ingredients": ing_str,
                    "Method": method_str,
                    "Confidence": f"{rm.confidence:.2f}",
                    "Status": rm.status.title(),
                }
            )
        st.dataframe(pd.DataFrame(res_rows), width="stretch", hide_index=True)

    # Unresolved / Ambiguous entries with optional session-only manual confirmation
    needs_review = [rm for rm in report.resolved_medicines if rm.status != "verified"]
    if needs_review:
        with st.expander(f"Unresolved & Ambiguous Entries ({len(needs_review)})", expanded=True):
            for rm in needs_review:
                st.write(f"- **{rm.entry.raw_text}** — Status: `{rm.status}`")
                if rm.candidates:
                    cand_opts = ["(Keep unconfirmed)"] + [
                        f"{c['matched_term']} -> {', '.join(c['generics'])} (score {c['score']})"
                        for c in rm.candidates
                    ]
                    choice = st.selectbox(
                        f"Optional session confirmation for '{rm.entry.raw_text}' (does not modify reference DB):",
                        cand_opts,
                        key=f"confirm_{patient.patient_id}_{rm.entry.raw_text}",
                    )
                    if choice != "(Keep unconfirmed)":
                        chosen_term = choice.split(" -> ")[0]
                        st.session_state["manual_confirmations"].setdefault(patient.patient_id, {})[rm.entry.raw_text] = chosen_term

    # F. Coverage Note
    st.subheader("F. Coverage Note")
    st.text(report.coverage_note)

    # Download report JSON
    export_payload = {
        "patient_id": patient.patient_id,
        "age": patient.age,
        "egfr": patient.egfr,
        "top_alerts": [
            {
                "title": a.title,
                "severity": a.severity.name,
                "priority": a.priority,
                "action": a.action,
                "reasoning": a.reasoning,
                "limitations": a.limitations,
            }
            for a in report.top_alerts
        ],
        "coverage_note": report.coverage_note,
    }
    st.download_button(
        "Download Patient Report (JSON)",
        data=json.dumps(export_payload, indent=2),
        file_name=f"medmitra_{patient.patient_id}.json",
        mime="application/json",
    )

    # G. Disclaimer
    st.markdown(
        '<div class="mm-disclaimer"><strong>Disclaimer:</strong> '
        "MedMitra is a clinical decision-support prototype. Findings require qualified "
        "clinician review and are not medical diagnoses or treatment instructions."
        "</div>",
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
