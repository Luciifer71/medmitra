"""Coverage note generator: honest reporting of resolved, unresolved, and skipped checks."""
from __future__ import annotations

from medmitra.models import Patient, ResolvedMedicine


def build_coverage_summary(
    patient: Patient,
    resolved: list[ResolvedMedicine],
    checks_performed: list[str],
    checks_skipped: list[str],
    data_warnings: list[str],
    has_findings: bool,
) -> dict:
    """Compute counts and human-readable coverage note."""
    total_entries = len(patient.medicines)
    verified = [rm for rm in resolved if rm.status == "verified"]
    ambiguous = [rm for rm in resolved if rm.status == "ambiguous"]
    unresolved = [rm for rm in resolved if rm.status == "unresolved"]

    ingredient_occurrences = sum(len(rm.generics) for rm in verified)
    unique_ingredients = sorted({g.lower() for rm in verified for g in rm.generics})

    unresolved_names = [rm.entry.raw_text for rm in unresolved]
    ambiguous_names = [rm.entry.raw_text for rm in ambiguous]

    lines = [
        f"Processed {total_entries} medicine entries: {len(verified)} verified, "
        f"{len(ambiguous)} ambiguous (awaiting confirmation), {len(unresolved)} unresolved.",
        f"Active-ingredient occurrences: {ingredient_occurrences}; "
        f"unique verified ingredients: {len(unique_ingredients)} ({', '.join(unique_ingredients) if unique_ingredients else 'none'}).",
    ]
    if unresolved_names:
        lines.append(f"Unresolved medicines (not checked): {', '.join(unresolved_names)}.")
    if ambiguous_names:
        lines.append(f"Ambiguous candidates (excluded from checks until confirmed): {', '.join(ambiguous_names)}.")
    if checks_performed:
        lines.append(f"Checks performed: {', '.join(checks_performed)}.")
    if checks_skipped:
        lines.append(f"Checks skipped: {'; '.join(checks_skipped)}.")
    if data_warnings:
        lines.append(f"Data-quality warnings: {'; '.join(data_warnings)}.")
    if not has_findings:
        lines.append("No issue found in the medicines we could check.")

    return {
        "total_entries": total_entries,
        "verified_count": len(verified),
        "ambiguous_count": len(ambiguous),
        "unresolved_count": len(unresolved),
        "ingredient_occurrences": ingredient_occurrences,
        "unique_ingredients": unique_ingredients,
        "unresolved_names": unresolved_names,
        "ambiguous_names": ambiguous_names,
        "coverage_note": "\n".join(lines),
    }
