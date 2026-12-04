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


@dataclass
class Interaction:
    drug_a: str
    drug_b: str
    severity: Severity
    description: str = ""


@dataclass
class MedicineEntry:
    raw_text: str
    strength: str | None = None
    prescriber: str | None = None
    date: str | None = None


@dataclass
class Patient:
    patient_id: str
    age: int | None
    weight: float | None
    egfr: float | None
    pregnant: bool | None
    diagnoses: list[str]
    medicines: list[MedicineEntry]


@dataclass
class ResolvedMedicine:
    entry: MedicineEntry
    generics: list[str]          # empty if unresolved
    confidence: float            # 0 to 1
    method: str                  # exact / brand / combination / fuzzy / phonetic / unresolved


@dataclass
class Finding:
    issue_type: str              # interaction / duplicate / renal / contraindication / pattern / cascade
    severity: Severity
    drugs: list[str]
    rule_id: str
    rule_source: str
    evidence: str


@dataclass
class Alert:
    findings: list[Finding]
    priority: float
    action: str
    reasoning: list[str]
    confidence: str
    limitations: str
    disclaimer: str = "Decision aid only. A clinician makes the final decision."


@dataclass
class PatientReport:
    patient: Patient
    top_alerts: list[Alert]
    other_findings: list[Alert]
    coverage_note: str
    data_warnings: list[str]
