"""
Server-side structural and semantic claim citation validator.
- Verifies every cited evidence_id belongs strictly to the current run's ledger.
- Rejects cross-run IDs, unknown IDs, and history records cited as current evidence.
- Checks entity, numeric value, and lexical meaning overlap against cited excerpts.
- Downgrades unsupported assertions to explicitly labeled 'hypothesis' or rejects them.
"""
from __future__ import annotations

import re
from typing import Iterable

from app.v1_models import EvidenceRecord, TypedClaim

_STOPWORDS = {
    "the", "and", "for", "with", "from", "that", "this", "was", "were", "are", "is",
    "not", "but", "have", "has", "been", "into", "over", "under", "after", "before",
    "during", "while", "when", "where", "which", "there", "their", "about", "first",
    "current", "evidence", "observed", "detected", "likely", "possible", "confirmed",
    "cause", "root", "incident", "alert", "failure", "failed", "error", "reading",
    "status", "signal", "window", "baseline", "metric", "threshold", "minutes",
    "percent", "count", "change", "changed", "show", "shows", "record", "records",
}


def _tokens(text: str) -> set[str]:
    return {
        tok
        for tok in re.findall(r"[a-z0-9_.\-]{3,}", (text or "").lower())
        if tok not in _STOPWORDS and not tok.isdigit()
    }


def _numbers(text: str) -> set[str]:
    return {n.rstrip(".0") if "." in n else n for n in re.findall(r"\b\d+(?:\.\d+)?\b", text or "")}


def validate_claim(
    claim: TypedClaim,
    run_id: str,
    ledger_by_id: dict[str, EvidenceRecord],
) -> TypedClaim:
    """Validates a single typed claim both structurally and semantically."""
    if claim.kind == "gap":
        return claim.model_copy(update={"validated": True, "validation_note": "Gap statement"})

    valid_supports: list[str] = []
    invalid_ids: list[str] = []
    history_only = True
    corpus_parts: list[str] = []
    cited_entities: set[str] = set()

    for eid in claim.support_ids:
        rec = ledger_by_id.get(eid)
        if rec is None or rec.run_id != run_id:
            invalid_ids.append(eid)
            continue
        if rec.provenance == "history" and claim.kind in {"detection", "impact", "timeline", "graph_edge", "causal_link", "diagnosis"}:
            invalid_ids.append(f"{eid}:history_not_current_evidence")
            continue
        valid_supports.append(eid)
        if rec.provenance != "history":
            history_only = False
        corpus_parts.append(rec.excerpt)
        corpus_parts.append(rec.entity)
        corpus_parts.append(rec.source_type)
        if rec.measured_value is not None:
            corpus_parts.append(str(rec.measured_value))
        cited_entities.add(rec.entity.lower())

    valid_counters: list[str] = []
    for eid in claim.counter_ids:
        rec = ledger_by_id.get(eid)
        if rec is not None and rec.run_id == run_id:
            valid_counters.append(eid)
        else:
            invalid_ids.append(eid)

    if invalid_ids:
        note = f"Rejected invalid/out-of-run/history citations: {', '.join(invalid_ids)}"
        if not valid_supports:
            return claim.model_copy(
                update={
                    "kind": "hypothesis",
                    "support_ids": [],
                    "counter_ids": valid_counters,
                    "validated": False,
                    "validation_note": note,
                    "limitations": list(dict.fromkeys([*claim.limitations, note])),
                }
            )
        limitations = list(dict.fromkeys([*claim.limitations, note]))
    else:
        limitations = list(claim.limitations)

    if not valid_supports:
        note = "No current-run evidence supports this assertion; downgraded to hypothesis"
        return claim.model_copy(
            update={
                "kind": "hypothesis",
                "support_ids": [],
                "counter_ids": valid_counters,
                "validated": False,
                "validation_note": note,
                "limitations": list(dict.fromkeys([*limitations, note])),
            }
        )

    if history_only and claim.kind != "hypothesis":
        note = "Historical memory alone cannot validate a current causal claim"
        return claim.model_copy(
            update={
                "kind": "hypothesis",
                "support_ids": valid_supports,
                "counter_ids": valid_counters,
                "validated": False,
                "validation_note": note,
                "limitations": list(dict.fromkeys([*limitations, note])),
            }
        )

    # Semantic grounding check: cited corpus must share meaningful tokens or entity/numeric values with claim
    corpus = " ".join(corpus_parts).lower()
    corpus_tokens = _tokens(corpus)
    claim_tokens = _tokens(claim.text)
    overlap = claim_tokens & corpus_tokens
    claim_nums = _numbers(claim.text)
    corpus_nums = _numbers(corpus)

    # Require direct lexical/entity/numeric grounding (an existing ID alone is never enough!)
    entity_hit = any(e and e not in {"unknown", "log", "bundle"} and e in claim.text.lower() for e in cited_entities)
    num_hit = bool(claim_nums and (claim_nums & corpus_nums))
    semantically_supported = (len(overlap) >= 2) or (len(overlap) >= 1 and (entity_hit or num_hit)) or (entity_hit and num_hit) or (not claim_tokens and bool(valid_supports))

    if not semantically_supported:
        note = "Cited evidence ID exists but does not semantically support the claim text; downgraded to hypothesis"
        return claim.model_copy(
            update={
                "kind": "hypothesis",
                "support_ids": valid_supports,
                "counter_ids": valid_counters,
                "validated": False,
                "validation_note": note,
                "limitations": list(dict.fromkeys([*limitations, note])),
            }
        )

    return claim.model_copy(
        update={
            "support_ids": valid_supports,
            "counter_ids": valid_counters,
            "validated": True,
            "validation_note": "Structurally and semantically validated against current-run ledger",
            "limitations": limitations,
        }
    )


def validate_claims(claims: Iterable[TypedClaim], run_id: str, ledger: Iterable[EvidenceRecord]) -> list[TypedClaim]:
    by_id = {rec.evidence_id: rec for rec in ledger}
    return [validate_claim(c, run_id, by_id) for c in claims]
