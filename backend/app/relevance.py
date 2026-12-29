import math
import re
import logging
from typing import List, Dict, Optional, Literal
from app.models import IncidentInput, RecalledMemoryItem

logger = logging.getLogger(__name__)

STOPWORDS = {
    "the", "is", "are", "was", "were", "and", "or", "a", "an", "to", "in", "of",
    "for", "with", "on", "at", "by", "from", "service", "error", "occurred",
    "during", "request", "requests", "after", "while", "which", "about", "other",
    "their", "there", "incident", "symptoms", "logs", "cause", "root", "worked",
    "failed", "not", "this", "that", "have", "has", "been", "into", "under", "over"
}

CRITICAL_SHORT_TOKENS = {
    "db", "io", "gc", "ip", "oom", "500", "502", "503", "504", "429", "401", "403",
    "404", "tls", "ssl", "dns", "cpu", "api", "jwt", "rds", "sql", "k8s", "jvm",
    "ram", "iam", "pod", "cdn", "ttl", "lru", "vpc", "alb", "elb", "tcp", "udp"
}


def _clamp_score(value: Optional[float]) -> float:
    if value is None:
        return 0.0
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(numeric):
        return 0.0
    return max(0.0, min(1.0, numeric))


def parse_incident_memory(text: str) -> Dict[str, Optional[str]]:
    """
    Parses a standardized incident memory string:
    [DATE] INCIDENT: <title> | SERVICE: <service> | ROOT CAUSE: <cause> | FIX (<outcome>): <fix>
    Returns a dictionary of extracted components.
    """
    if not isinstance(text, str) or not text.strip():
        return {
            "date": None,
            "title": None,
            "service": None,
            "root_cause": None,
            "outcome": None,
            "fix": None,
        }

    date_match = re.search(r"^\[(.*?)\]", text.strip())
    date = date_match.group(1).strip() if date_match else None

    # Service extraction
    svc_match = re.search(r"\|\s*SERVICE:\s*([^\n|]+)", text, re.IGNORECASE)
    if not svc_match:
        svc_match = re.search(r"\bSERVICE:\s*([^\n|]+)", text, re.IGNORECASE)
    service = svc_match.group(1).strip() if svc_match else None

    # Title extraction
    title_match = re.search(r"INCIDENT:\s*([^\n|]+)", text, re.IGNORECASE)
    title = title_match.group(1).strip() if title_match else None

    # Root Cause extraction
    cause_match = re.search(r"\|\s*ROOT CAUSE:\s*([^\n|]+)", text, re.IGNORECASE)
    if not cause_match:
        cause_match = re.search(r"\bROOT CAUSE:\s*([^\n|]+)", text, re.IGNORECASE)
    root_cause = cause_match.group(1).strip() if cause_match else None

    # Fix Outcome extraction (WORKED or FAILED)
    outcome_match = re.search(r"FIX\s*\((WORKED|FAILED)\):", text, re.IGNORECASE)
    outcome = outcome_match.group(1).upper() if outcome_match else None

    # Fix description extraction (DOTALL to preserve multiline fixes)
    fix_match = re.search(r"FIX\s*\((?:WORKED|FAILED)\):\s*(.+)", text, re.IGNORECASE | re.DOTALL)
    fix = fix_match.group(1).strip() if fix_match else None

    return {
        "date": date,
        "title": title,
        "service": service,
        "root_cause": root_cause,
        "outcome": outcome,
        "fix": fix,
    }


def is_matching_service(mem_service: Optional[str], incident_service: str) -> bool:
    """
    Compares memory service and incident service with normalization.
    """
    if not mem_service or not incident_service:
        return False
    m_clean = mem_service.strip().lower()
    i_clean = incident_service.strip().lower()
    if m_clean == i_clean:
        return True

    # Normalize dashes, underscores, and whitespace: "order-service" == "order_service"
    m_norm = re.sub(r"[-_\s]", "", m_clean)
    i_norm = re.sub(r"[-_\s]", "", i_clean)
    return bool(m_norm) and m_norm == i_norm


def _extract_tokens(text: str) -> set[str]:
    """Extracts significant ASCII, numeric, SRE-abbreviation, and Unicode word tokens."""
    # Match Unicode words including hyphen/underscore identifiers and combining marks (e.g. Tamil)
    raw_tokens = re.findall(r"[\w\u0B80-\u0BFF]+(?:[-_][\w\u0B80-\u0BFF]+)*", text.lower(), re.UNICODE)
    result: set[str] = set()
    for tok in raw_tokens:
        if tok in STOPWORDS:
            continue
        if len(tok) >= 4 or tok in CRITICAL_SHORT_TOKENS or (len(tok) == 3 and not tok.isascii()):
            result.add(tok)
    return result


def compute_text_overlap(text: str, incident: IncidentInput) -> float:
    """
    Computes token-level keyword overlap between the incident symptoms/error logs and memory text.
    Uses token set intersection rather than substring matching to avoid false positives.
    """
    if not text:
        return 0.0
    target_text = f"{incident.title} {incident.symptoms} {incident.error_logs} {incident.description}"
    sig_tokens = _extract_tokens(target_text)
    if not sig_tokens:
        return 0.0

    mem_tokens = _extract_tokens(text)
    matches = len(sig_tokens & mem_tokens)
    return matches / len(sig_tokens)


def rank_and_filter_memories(
    memories: List[RecalledMemoryItem],
    incident: IncidentInput,
    max_results: int = 5
) -> List[RecalledMemoryItem]:
    """
    Enriches, ranks, and filters memories based on service match, keyword similarity,
    and Hindsight scores.

    Categorizes memories into:
    1. Direct Matches: Same service, directly relevant to the target service.
    2. Cross-Service Analogies: Different service, but high symptom/error overlap.
    3. Low/Irrelevant: Filtered out to avoid cluttering LLM context.
    """
    # Deduplicate memories by normalized incident content (preserving distinct WORKED vs FAILED records)
    seen_texts = set()
    deduped_memories: List[RecalledMemoryItem] = []
    for m in memories:
        cleaned = re.sub(r"\(mentioned_at=[^)]+\)", "", m.text)
        norm = re.sub(r"\s+", " ", cleaned).strip().lower()
        if norm and norm not in seen_texts:
            seen_texts.add(norm)
            deduped_memories.append(m)

    direct_matches: List[RecalledMemoryItem] = []
    analogies: List[RecalledMemoryItem] = []

    for m in deduped_memories:
        parsed = parse_incident_memory(m.text)
        service = parsed.get("service")
        outcome = parsed.get("outcome")
        same_service = is_matching_service(service, incident.service)
        overlap = compute_text_overlap(m.text, incident)
        raw_score = _clamp_score(m.score)

        if same_service:
            # Significant boost for exact service match; WORKED fixes prioritized slightly
            worked_bonus = 0.08 if outcome == "WORKED" else 0.0
            comp_score = _clamp_score(0.60 + (raw_score * 0.20) + (overlap * 0.12) + worked_bonus)
            grade: Literal["direct_match", "analogy", "low"] = "direct_match"
            reason = f"Verified historical resolution for service '{incident.service}'"
        elif overlap >= 0.25 and (raw_score >= 0.40 or overlap >= 0.40):
            # Cross-service analogy: similar failure pattern, but DIFFERENT service
            comp_score = _clamp_score(min(0.25 + (raw_score * 0.35) + (overlap * 0.40), 0.65))
            grade = "analogy"
            reason = f"Cross-service analogy from '{service or 'external'}' with similar symptoms"
        else:
            comp_score = _clamp_score(raw_score * 0.20)
            grade = "low"
            reason = "Low relevance or unrelated service"

        # Enrich copy of memory item so callers' originals aren't unexpectedly mutated
        enriched = m.model_copy(
            update={
                "score": round(comp_score, 3),
                "service": service,
                "is_same_service": same_service,
                "outcome": outcome,
                "relevance_grade": grade,
                "relevance_reason": reason,
            }
        )

        if grade == "direct_match":
            direct_matches.append(enriched)
        elif grade == "analogy":
            analogies.append(enriched)

    # Sort groups by composite score descending
    direct_matches.sort(key=lambda x: x.score or 0.0, reverse=True)
    analogies.sort(key=lambda x: x.score or 0.0, reverse=True)

    if direct_matches:
        # When direct matches exist for this service, prioritize them while keeping any FAILED warning visible!
        worked_direct = [m for m in direct_matches if m.outcome == "WORKED"]
        failed_direct = [m for m in direct_matches if m.outcome == "FAILED"]
        other_direct = [m for m in direct_matches if m.outcome not in ("WORKED", "FAILED")]

        result: List[RecalledMemoryItem] = []
        # Always include up to 2 WORKED and up to 2 FAILED direct matches so negative warnings aren't crowded out
        result.extend(worked_direct[:2])
        result.extend(failed_direct[:2])
        for item in other_direct + worked_direct[2:] + failed_direct[2:]:
            if len(result) >= min(4, max_results):
                break
            if item not in result:
                result.append(item)

        if len(result) < max_results and analogies:
            result.append(analogies[0])

        result.sort(key=lambda x: x.score or 0.0, reverse=True)
        logger.info(
            f"Filtered memories for service '{incident.service}': {len(direct_matches)} direct match(es), "
            f"{len(analogies)} analogy(ies). Returning {len(result)} items."
        )
        return result[:max_results]
    else:
        # No direct matches exist for this service!
        # Return at most 2-3 top analogies, clearly tagged
        result = analogies[: min(3, max_results)]
        logger.info(
            f"No direct matches found for service '{incident.service}'. "
            f"Returning {len(result)} cross-service analogies."
        )
        return result
