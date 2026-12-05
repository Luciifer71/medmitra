"""Medicine name resolver: exact generic, verified brand, combination unpacking, RapidFuzz, and phonetic matching."""
from __future__ import annotations

import re
from dataclasses import dataclass

import jellyfish
from rapidfuzz import fuzz

from medmitra.models import Drug, MedicineEntry, ResolvedMedicine


@dataclass
class ResolverConfig:
    """Configurable matching thresholds (prototype defaults; NOT clinically validated)."""
    fuzzy_candidate_threshold: float = 70.0
    max_candidates: int = 3
    note: str = "Configurable prototype thresholds; not clinically validated."


_FORMULATIONS = {
    "tab", "tablet", "tablets", "cap", "capsule", "capsules",
    "syr", "syrup", "inj", "injection", "drops", "cream", "gel", "sr", "xr", "er", "mr",
}


def parse_medicine_text(raw_text: str) -> tuple[str, str | None, str | None]:
    """Extract cleaned drug name, parsed strength, and formulation while preserving raw text."""
    text = raw_text.strip()
    # Extract strength patterns like 40, 40/5, 500mg, 0.25, 10ml, 12.5
    strength_match = re.search(r"\b(\d+(?:\.\d+)?(?:/\d+(?:\.\d+)?)?\s*(?:mg|mcg|g|ml|iu)?)\b", text, re.I)
    strength = strength_match.group(1).strip() if strength_match else None

    tokens = re.split(r"\s+", text)
    cleaned_tokens: list[str] = []
    formulation: str | None = None
    for tok in tokens:
        tok_clean = tok.strip(",;()").lower()
        if not tok_clean:
            continue
        if tok_clean in _FORMULATIONS:
            formulation = tok_clean
            continue
        # Drop pure numeric/strength tokens
        if re.fullmatch(r"\d+(?:\.\d+)?(?:/\d+(?:\.\d+)?)?(?:mg|mcg|g|ml|iu)?", tok_clean):
            continue
        cleaned_tokens.append(tok_clean)

    cleaned = " ".join(cleaned_tokens)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned, strength, formulation


def _norm_key(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()


def _build_lookup(drug_index: dict[str, Drug]) -> tuple[dict[str, Drug], dict[str, Drug], list[tuple[str, str, Drug]]]:
    generic_map: dict[str, Drug] = {}
    brand_map: dict[str, Drug] = {}
    all_terms: list[tuple[str, str, Drug]] = []  # (norm_term, display_term, Drug)

    for generic, drug in drug_index.items():
        g_norm = _norm_key(generic)
        if not drug.components:
            generic_map[g_norm] = drug
            all_terms.append((g_norm, generic, drug))
        for brand in drug.brands:
            b_norm = _norm_key(brand)
            brand_map[b_norm] = drug
            all_terms.append((b_norm, brand, drug))
    return generic_map, brand_map, all_terms


def resolve_medicine(
    entry: MedicineEntry,
    drug_index: dict[str, Drug],
    config: ResolverConfig | None = None,
    manual_confirmations: dict[str, str] | None = None,
) -> ResolvedMedicine:
    """Resolve a single MedicineEntry without ever silently promoting unconfirmed fuzzy matches."""
    cfg = config or ResolverConfig()
    cleaned, parsed_strength, parsed_form = parse_medicine_text(entry.raw_text)
    if entry.strength is None and parsed_strength is not None:
        entry.strength = parsed_strength
    if entry.formulation is None and parsed_form is not None:
        entry.formulation = parsed_form

    query_norm = _norm_key(cleaned)
    generic_map, brand_map, all_terms = _build_lookup(drug_index)

    # 0. Explicit manual confirmation from UI/session (does not mutate reference DB)
    if manual_confirmations and entry.raw_text in manual_confirmations:
        chosen = _norm_key(manual_confirmations[entry.raw_text])
        drug = generic_map.get(chosen) or brand_map.get(chosen)
        if drug:
            generics = list(drug.components) if drug.components else [drug.generic]
            return ResolvedMedicine(
                entry=entry,
                generics=generics,
                confidence=1.0,
                method="manual_confirmed",
                matched_product=drug.generic if not drug.components else chosen,
                status="verified",
            )

    # 1. Exact generic match
    if query_norm in generic_map:
        drug = generic_map[query_norm]
        return ResolvedMedicine(
            entry=entry,
            generics=[drug.generic],
            confidence=1.0,
            method="exact",
            matched_product=drug.generic,
            status="verified",
        )

    # 2. Verified brand / combination match
    if query_norm in brand_map:
        drug = brand_map[query_norm]
        if drug.components:
            return ResolvedMedicine(
                entry=entry,
                generics=list(drug.components),
                confidence=1.0,
                method="combination",
                matched_product=cleaned,
                status="verified",
            )
        return ResolvedMedicine(
            entry=entry,
            generics=[drug.generic],
            confidence=1.0,
            method="brand",
            matched_product=cleaned,
            status="verified",
        )

    # 3. Fuzzy (RapidFuzz) and Phonetic (Metaphone) candidate search
    # Unconfirmed fuzzy/phonetic matches are marked 'ambiguous' and DO NOT enter clinical checks.
    if not query_norm or "?" in entry.raw_text:
        # Still compute candidates for display if non-empty, but keep unresolved/ambiguous
        pass

    query_meta = jellyfish.metaphone(query_norm) if query_norm else ""
    scored: list[dict] = []
    seen_drugs: set[str] = set()

    for term_norm, display_term, drug in all_terms:
        fuzzy_score = fuzz.WRatio(query_norm, term_norm) if query_norm else 0.0
        term_meta = jellyfish.metaphone(term_norm)
        phonetic_hit = bool(query_meta and term_meta and query_meta == term_meta)
        if fuzzy_score >= cfg.fuzzy_candidate_threshold or phonetic_hit:
            if drug.generic in seen_drugs:
                continue
            seen_drugs.add(drug.generic)
            generics = list(drug.components) if drug.components else [drug.generic]
            match_type = "phonetic" if (phonetic_hit and fuzzy_score < cfg.fuzzy_candidate_threshold) else "fuzzy"
            scored.append(
                {
                    "matched_term": display_term,
                    "generics": generics,
                    "score": round(float(fuzzy_score), 1),
                    "phonetic_match": phonetic_hit,
                    "method": match_type,
                }
            )

    scored.sort(key=lambda c: (c["phonetic_match"], c["score"]), reverse=True)
    candidates = scored[: cfg.max_candidates]

    if candidates and "?" not in entry.raw_text:
        best = candidates[0]
        return ResolvedMedicine(
            entry=entry,
            generics=[],  # Never silently feed unconfirmed candidates into clinical checks
            confidence=round(best["score"] / 100.0, 2),
            method=best["method"],
            matched_product=best["matched_term"],
            status="ambiguous",
            candidates=candidates,
        )

    return ResolvedMedicine(
        entry=entry,
        generics=[],
        confidence=0.0,
        method="unresolved",
        matched_product=None,
        status="unresolved",
        candidates=candidates,
    )


def resolve_medicines(
    entries: list[MedicineEntry],
    drug_index: dict[str, Drug],
    config: ResolverConfig | None = None,
    manual_confirmations: dict[str, str] | None = None,
) -> list[ResolvedMedicine]:
    """Resolve a list of MedicineEntry objects."""
    return [
        resolve_medicine(entry, drug_index, config=config, manual_confirmations=manual_confirmations)
        for entry in entries
    ]
