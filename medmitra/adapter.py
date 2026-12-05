"""Data adapter: converts CSV, JSON, or Excel inputs into internal MedMitra models."""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from medmitra.models import Drug, Interaction, MedicineEntry, Patient, Severity

MONTH_MAP = {
    "january": 1, "jan": 1,
    "february": 2, "feb": 2,
    "march": 3, "mar": 3,
    "april": 4, "apr": 4,
    "may": 5,
    "june": 6, "jun": 6,
    "july": 7, "jul": 7,
    "august": 8, "aug": 8,
    "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10,
    "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}


def _clean_str(val: Any) -> str | None:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    text = str(val).strip()
    return text if text and text.lower() not in {"nan", "none", "null", "na", ""} else None


def _parse_bool(val: Any) -> bool | None:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    if isinstance(val, bool):
        return val
    s = str(val).strip().lower()
    if s in {"true", "1", "yes", "y"}:
        return True
    if s in {"false", "0", "no", "n"}:
        return False
    return None


def _parse_float(val: Any) -> float | None:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def normalize_date_sort_key(date_str: str | None) -> tuple[int, int, int] | None:
    """Return a sortable (year, month, day) tuple for ISO dates or month names."""
    if not date_str:
        return None
    s = date_str.strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            dt = datetime.strptime(s, fmt)
            return (dt.year, dt.month, dt.day)
        except ValueError:
            pass
    lower = s.lower()
    if lower in MONTH_MAP:
        return (2026, MONTH_MAP[lower], 1)
    m = re.match(r"^([a-z]+)\s+(\d{4})$", lower)
    if m and m.group(1) in MONTH_MAP:
        return (int(m.group(2)), MONTH_MAP[m.group(1)], 1)
    return None


def load_drugs(path: str | Path) -> dict[str, Drug]:
    """Load drug reference CSV/JSON/Excel into a dict keyed by lowercase generic name."""
    p = Path(path)
    if p.suffix.lower() == ".json":
        df = pd.read_json(p)
    elif p.suffix.lower() in {".xlsx", ".xls"}:
        df = pd.read_excel(p)
    else:
        df = pd.read_csv(p, keep_default_na=False)

    drugs: dict[str, Drug] = {}
    for _, row in df.iterrows():
        generic = (_clean_str(row.get("generic")) or "").lower()
        if not generic:
            continue
        drug_class = _clean_str(row.get("drug_class")) or "unknown"
        brands_raw = _clean_str(row.get("brands")) or ""
        brands = [b.strip() for b in brands_raw.split("|") if b.strip()]
        comp_raw = _clean_str(row.get("components")) or ""
        components = [c.strip().lower() for c in comp_raw.split("|") if c.strip()]
        renal_flag = bool(_parse_bool(row.get("renal_flag")))
        preg = _clean_str(row.get("pregnancy_category"))
        source = _clean_str(row.get("source")) or "Synthetic Mock Reference"
        drugs[generic] = Drug(
            generic=generic,
            drug_class=drug_class,
            brands=brands,
            components=components,
            renal_flag=renal_flag,
            pregnancy_category=preg,
            source=source,
        )
    return drugs


def load_interactions(path: str | Path) -> list[Interaction]:
    """Load pairwise interactions from CSV/JSON/Excel."""
    p = Path(path)
    if p.suffix.lower() == ".json":
        df = pd.read_json(p)
    elif p.suffix.lower() in {".xlsx", ".xls"}:
        df = pd.read_excel(p)
    else:
        df = pd.read_csv(p, keep_default_na=False)

    severity_map = {
        "MINOR": Severity.MINOR,
        "MODERATE": Severity.MODERATE,
        "MAJOR": Severity.MAJOR,
        "CRITICAL": Severity.CRITICAL,
    }
    interactions: list[Interaction] = []
    for _, row in df.iterrows():
        a = (_clean_str(row.get("drug_a")) or "").lower()
        b = (_clean_str(row.get("drug_b")) or "").lower()
        sev_str = (_clean_str(row.get("severity")) or "MODERATE").upper()
        if not a or not b:
            continue
        interactions.append(
            Interaction(
                drug_a=a,
                drug_b=b,
                severity=severity_map.get(sev_str, Severity.MODERATE),
                description=_clean_str(row.get("description")) or "",
                source=_clean_str(row.get("source")) or "Synthetic Mock Reference",
            )
        )
    return interactions


def adapt_patient_record(raw: dict[str, Any]) -> tuple[Patient, list[str]]:
    """Convert a raw dictionary into a validated Patient and data-quality warnings."""
    warnings: list[str] = []
    pid = _clean_str(raw.get("patient_id"))
    if not pid:
        pid = "UNKNOWN"
        warnings.append("Missing patient_id; assigned 'UNKNOWN'.")

    # Age validation
    raw_age = _parse_float(raw.get("age"))
    age: int | None = None
    if raw_age is None:
        warnings.append("Age is missing.")
    elif raw_age < 0 or raw_age > 130:
        warnings.append(f"Impossible age value ({raw_age}) ignored.")
    else:
        age = int(round(raw_age))

    # Weight validation
    raw_weight = _parse_float(raw.get("weight"))
    weight: float | None = None
    if raw_weight is not None:
        if raw_weight <= 0 or raw_weight > 400:
            warnings.append(f"Impossible weight value ({raw_weight}) ignored.")
        else:
            weight = raw_weight

    # eGFR validation (never silently invent one)
    raw_egfr = _parse_float(raw.get("egfr"))
    egfr: float | None = None
    if raw_egfr is None:
        warnings.append("eGFR is missing; renal-dose checks will be skipped.")
    elif raw_egfr <= 0 or raw_egfr > 200:
        warnings.append(f"Invalid eGFR value ({raw_egfr}) ignored; renal-dose checks will be skipped.")
    else:
        egfr = raw_egfr

    pregnant = _parse_bool(raw.get("pregnant"))

    raw_diag = raw.get("diagnoses") or []
    if isinstance(raw_diag, str):
        diagnoses = [d.strip() for d in raw_diag.split("|") if d.strip()]
    else:
        diagnoses = [str(d).strip() for d in raw_diag if _clean_str(d)]

    raw_meds = raw.get("medicines") or []
    if isinstance(raw_meds, str):
        raw_meds = [{"raw_text": m.strip()} for m in raw_meds.split("|") if m.strip()]

    medicines: list[MedicineEntry] = []
    for item in raw_meds:
        if isinstance(item, str):
            text = item.strip()
            if text:
                medicines.append(MedicineEntry(raw_text=text))
        elif isinstance(item, dict):
            text = _clean_str(item.get("raw_text")) or _clean_str(item.get("name")) or ""
            if not text:
                warnings.append("Skipped empty medicine entry.")
                continue
            medicines.append(
                MedicineEntry(
                    raw_text=text,
                    strength=_clean_str(item.get("strength")),
                    prescriber=_clean_str(item.get("prescriber")),
                    date=_clean_str(item.get("date")),
                    formulation=_clean_str(item.get("formulation")),
                    end_date=_clean_str(item.get("end_date")),
                    indication=_clean_str(item.get("indication")),
                )
            )

    if not medicines:
        warnings.append("No medicine entries provided.")

    patient = Patient(
        patient_id=pid,
        age=age,
        weight=weight,
        egfr=egfr,
        pregnant=pregnant,
        diagnoses=diagnoses,
        medicines=medicines,
        label=_clean_str(raw.get("label")),
    )
    return patient, warnings


def load_patients(path: str | Path) -> list[tuple[Patient, list[str]]]:
    """Load patients from JSON, CSV, or Excel."""
    p = Path(path)
    if p.suffix.lower() == ".json":
        with p.open("r", encoding="utf-8") as f:
            records = json.load(f)
        return [adapt_patient_record(r) for r in records]
    elif p.suffix.lower() in {".xlsx", ".xls"}:
        df = pd.read_excel(p)
    else:
        df = pd.read_csv(p, keep_default_na=False)
    return [adapt_patient_record(row.to_dict()) for _, row in df.iterrows()]
