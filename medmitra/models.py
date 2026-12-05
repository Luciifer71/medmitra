"""Internal data model. Every module uses only these types (see design doc, Section 5.2)."""
from dataclasses import dataclass, field
from enum import IntEnum


class Severity(IntEnum):
    MINOR = 1
    MODERATE = 2
    MAJOR = 3
    CRITICAL = 4


@dataclass
class Drug:
    generic: str
    drug_class: str
    brands: list[str] = field(default_factory=list)
    components: list[str] = field(default_factory=list)  # for combination brands
    renal_flag: bool = False
    pregnancy_category: str | None = None
    source: str = "Synthetic Mock Reference"


@dataclass
class Interaction:
    drug_a: str
    drug_b: str
    severity: Severity
    description: str = ""
    source: str = "Synthetic Mock Reference"


@dataclass
class MedicineEntry:
    raw_text: str
    strength: str | None = None
    prescriber: str | None = None
    date: str | None = None
    formulation: str | None = None
    end_date: str | None = None
    indication: str | None = None


@dataclass
class Patient:
    patient_id: str
    age: int | None
    weight: float | None
    egfr: float | None
    pregnant: bool | None
    diagnoses: list[str]
    medicines: list[MedicineEntry]
    label: str | None = None


@dataclass
class ResolvedMedicine:
    entry: MedicineEntry
    generics: list[str]          # empty if unresolved or unconfirmed ambiguous
    confidence: float            # 0 to 1
    method: str                  # exact / brand / combination / fuzzy / phonetic / manual_confirmed / unresolved
    matched_product: str | None = None
    status: str = "unresolved"   # verified / ambiguous / unresolved
    candidates: list[dict] = field(default_factory=list)


@dataclass
class Finding:
    issue_type: str              # interaction / duplicate / renal / contraindication / pattern / cascade
    severity: Severity
    drugs: list[str]
    rule_id: str
    rule_source: str
    evidence: str
    missing_info: str | None = None
    suggested_action: str = ""
    title: str = ""


@dataclass
class Alert:
    findings: list[Finding]
    priority: float
    action: str
    reasoning: list[str]
    confidence: str
    limitations: str
    disclaimer: str = (
        "MedMitra is a clinical decision-support prototype. Findings require "
        "qualified clinician review and are not medical diagnoses or treatment instructions."
    )
    alert_type: str = ""
    severity: Severity = Severity.MODERATE
    title: str = ""


@dataclass
class PatientReport:
    patient: Patient
    top_alerts: list[Alert]
    other_findings: list[Alert]
    coverage_note: str
    data_warnings: list[str]
    resolved_medicines: list[ResolvedMedicine] = field(default_factory=list)
    checks_performed: list[str] = field(default_factory=list)
    checks_skipped: list[str] = field(default_factory=list)
