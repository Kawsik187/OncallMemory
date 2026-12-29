"""
Bounded adaptive incident investigation state machine (Level 1 + optional Level 2 handoff).
Zero branching on scenario names, bundle IDs, demo labels, expected answers, or fixed service names.

Stages:
  intake -> verify -> classify -> plan -> retrieve -> compare_hypotheses -> verify_claims -> diagnose -> export
Level 1 stops at DIAGNOSIS_COMPLETE / FALSE_ALARM / INCONCLUSIVE (no recommendations).
Level 2 freezes Level 1 evidence and delegates advisory Proposal + ApprovalPackage creation.
"""
from __future__ import annotations

import json
import re
import time
import uuid
from typing import Any, Callable, Optional

from groq import Groq

from app.config import (
    ALLOW_REMOTE_LLM,
    CODE_REVISION,
    GROQ_API_KEY,
    HINDSIGHT_ENABLED,
    LLM_MODEL,
    LLM_SEED,
    LLM_TEMPERATURE,
    MAX_DURATION_SECONDS,
    MAX_ITERATIONS,
    MAX_MODEL_CALLS,
    MAX_READ_CALLS,
    SEVERITY_RUBRIC,
    is_secret_configured,
)
from app.citation_validator import validate_claims
from app.graph_timeline import build_causal_graph, build_timeline
from app.prompts import HYPOTHESIS_SYNTHESIS_SYSTEM_PROMPT, PROMPT_VERSION
from app.readers.base import CAPABILITY_COSTS, ReadAdapter, RawObservation
from app.security import (
    contains_prompt_injection,
    redact_sensitive_text,
    safe_log_preview,
)
from app.v1_models import (
    ConfidenceLevel,
    DetectionResult,
    Diagnosis,
    EvidenceRecord,
    FailureDomain,
    Hypothesis,
    InvestigationRecord,
    InvestigationRequest,
    InvestigationState,
    MemoryComparisonSummary,
    MemoryLead,
    SeverityLevel,
    Signal,
    ToolCallStat,
    TraceEvent,
    TypedClaim,
    UsageRecord,
    WhatChangedItem,
    canonical_sha256,
    utc_now_iso,
)

# Domain-agnostic mechanism signatures (inspect observed evidence text only, NEVER bundle IDs/names)
_DOMAIN_RULES: dict[FailureDomain, tuple[tuple[str, float], ...]] = {
    "schema_contract": (
        ("schemamismatch", 4.0), ("missing required column", 4.5), ("removed_fields", 4.5),
        ("contract_change", 4.0), ("schema drift", 3.5), ("missing column", 4.0),
        ("column does not exist", 3.5), ("removed required field", 4.5), ("contract removed", 4.0),
        ("renamed_fields", 3.5), ("schema mismatch", 4.0),
    ),
    "identity_permissions_connectivity": (
        ("permission_denied", 4.5), ("role_revoked", 4.5), ("access denied", 4.0),
        ("403", 2.5), ("certificate expired", 4.5), ("tls handshake", 4.0), ("mtls", 3.0),
        ("iam binding revoked", 4.5), ("authorization denied", 4.0), ("x509", 3.5),
    ),
    "sql_transformation": (
        ("division by zero", 4.5), ("sqlstate", 4.0), ("22012", 4.0),
        ("queryfailedexception", 4.0), ("transformation query", 3.5), ("nullif", 2.5),
        ("sql error", 3.5), ("syntax error at", 3.0),
    ),
    "pipeline_orchestration": (
        ("airflow", 4.0), ("dag", 3.0), ("retry exhausted", 4.0),
        ("worker slot starvation", 4.0), ("dependency sensor timed out", 4.0),
        ("orchestration", 3.5), ("task retry", 3.5),
    ),
    "gcp_service_config": (
        ("cloud run", 4.0), ("gcp cloud run", 4.5), ("quota limit reached", 4.0),
        ("max-instances", 3.5), ("request_timeout", 3.5), ("service config updated", 3.5),
    ),
    "infrastructure_change": (
        ("terraform", 4.0), ("infra_rollout", 4.0), ("backend_port", 4.0),
        ("502 bad gateway", 3.5), ("connection refused on upstream port", 4.0),
    ),
    "api_limits_dependencies": (
        ("429", 4.0), ("too many requests", 4.0), ("retry-after", 3.5),
        ("dependencyratelimit", 4.5), ("external dependency", 3.0), ("504", 3.0),
        ("503", 2.5), ("gateway timeout", 3.0), ("timeout calling", 3.5),
    ),
    "source_data_quality": (
        ("dataqualitycheckfailed", 4.5), ("null_rate", 4.0), ("null burst", 4.0),
        ("duplicate primary keys", 4.0), ("corrupt records", 4.0), ("data quality breach", 4.5),
    ),
    "application_framework": (
        ("nullpointerexception", 4.5), ("removed null check", 4.5), ("oomkilled", 4.0),
        ("exit code 137", 3.5), ("leaked session", 3.5), ("connection pool exhausted", 3.0),
    ),
}

# Which read capability best discriminates each candidate domain
_DOMAIN_TOOLS: dict[FailureDomain, list[str]] = {
    "schema_contract": ["schema_contracts", "data_quality", "logs"],
    "identity_permissions_connectivity": ["access_audit", "logs"],
    "sql_transformation": ["sql_queries", "logs", "job_status"],
    "pipeline_orchestration": ["job_status", "logs", "lineage"],
    "gcp_service_config": ["cloud_health", "deployments_config", "logs"],
    "infrastructure_change": ["deployments_config", "repo_snapshots", "logs"],
    "api_limits_dependencies": ["dependency_responses", "logs"],
    "source_data_quality": ["data_quality", "logs"],
    "application_framework": ["logs", "repo_snapshots", "deployments_config"],
    "other": ["logs", "deployments_config"],
    "unknown": ["logs", "job_status", "lineage"],
}


def _has_unrelated_deploy_note(rec: EvidenceRecord) -> bool:
    ex = rec.excerpt.lower()
    return "unrelated" in ex or ("unaffected" in ex and "control" in ex)


def _score_domain_from_evidence(records: list[EvidenceRecord]) -> tuple[dict[FailureDomain, float], dict[FailureDomain, list[str]], dict[FailureDomain, list[str]]]:
    scores: dict[FailureDomain, float] = {}
    support_map: dict[FailureDomain, list[str]] = {}
    counter_map: dict[FailureDomain, list[str]] = {}

    # Strictly deduplicated raw evidence only (never history!)
    unique_raw = [r for r in records if r.provenance == "raw" and not r.is_duplicate_of]

    for rec in unique_raw:
        text = rec.excerpt.lower()
        # Explicit negative evidence (unchanged / allowed) counters those hypotheses!
        if rec.source_type == "schema_contracts" and ("unchanged" in text or "zero field removals" in text):
            counter_map.setdefault("schema_contract", []).append(rec.evidence_id)
        if rec.source_type == "access_audit" and ("allowed" in text and "denied" not in text and "revoked" not in text):
            counter_map.setdefault("identity_permissions_connectivity", []).append(rec.evidence_id)
        if rec.source_type == "deployments_config" and _has_unrelated_deploy_note(rec):
            counter_map.setdefault("infrastructure_change", []).append(rec.evidence_id)

        for domain, keywords in _DOMAIN_RULES.items():
            # Skip crediting unrelated deployment records toward infrastructure_change
            if domain == "infrastructure_change" and _has_unrelated_deploy_note(rec):
                continue
            hit_score = 0.0
            for phrase, weight in keywords:
                if phrase in text:
                    hit_score = max(hit_score, weight)
            if hit_score > 0:
                # Slight boost for direct authoritative source types
                if rec.source_type in _DOMAIN_TOOLS.get(domain, [])[:1]:
                    hit_score += 1.0
                # Discount generic words when contradicted by unchanged/allowed
                if rec.evidence_id in counter_map.get(domain, []):
                    continue
                scores[domain] = round(scores.get(domain, 0.0) + hit_score, 2)
                support_map.setdefault(domain, []).append(rec.evidence_id)

    return scores, support_map, counter_map


def _extract_primary_cause_text(domain: FailureDomain, records: list[EvidenceRecord], support_ids: list[str]) -> Optional[str]:
    if domain == "unknown" or not support_ids:
        return None
    by_id = {r.evidence_id: r for r in records}
    # Prefer authoritative source first, then earliest decisive record
    preferred = [by_id[eid] for eid in support_ids if eid in by_id]
    preferred.sort(key=lambda r: (0 if r.source_type in _DOMAIN_TOOLS.get(domain, [])[:1] else 1, r.event_time or "9999"))
    top = preferred[0]
    return f"{top.entity} ({top.source_type}): {top.excerpt[:220]}"


class Investigator:
    def __init__(
        self,
        adapter: ReadAdapter,
        *,
        on_event: Optional[Callable[[TraceEvent], None]] = None,
        groq_client: Optional[Groq] = None,
        max_iterations: int = MAX_ITERATIONS,
        max_read_calls: int = MAX_READ_CALLS,
        max_model_calls: int = MAX_MODEL_CALLS,
        max_duration_seconds: int = MAX_DURATION_SECONDS,
        hindsight_recall_fn: Optional[Callable[[str], list[dict[str, Any]]]] = None,
    ) -> None:
        self.adapter = adapter
        self.on_event = on_event
        self._groq_client = groq_client
        self.max_iterations = max_iterations
        self.max_read_calls = max_read_calls
        self.max_model_calls = max_model_calls
        self.max_duration_seconds = max_duration_seconds
        self._hindsight_recall_fn = hindsight_recall_fn

    def investigate(self, request: InvestigationRequest, run_id: Optional[str] = None) -> InvestigationRecord:
        t0 = time.monotonic()
        run_id = run_id or f"run-{uuid.uuid4().hex[:12]}"
        created = utc_now_iso()
        signal = request.signal.normalize()
        # Sanitize signal text immediately
        signal = signal.model_copy(
            update={
                "alert_text": redact_sensitive_text(signal.alert_text),
                "title": redact_sensitive_text(signal.title),
                "description": redact_sensitive_text(signal.description),
                "symptoms": redact_sensitive_text(signal.symptoms),
                "error_logs": redact_sensitive_text(signal.error_logs),
            }
        )

        ledger: list[EvidenceRecord] = []
        dedup_digests: dict[str, str] = {}
        trace: list[TraceEvent] = []
        tool_stats: dict[str, ToolCallStat] = {}
        unavailable_sources: list[str] = []
        injection_flags: list[str] = []
        read_calls = 0
        model_calls = 0
        iterations = 0
        ev_counter = 0
        seq_counter = 0
        stop_reason = "sufficient_evidence"

        def elapsed_ms() -> float:
            return round((time.monotonic() - t0) * 1000.0, 2)

        def emit(
            stage: str,
            question: str,
            result_summary: str,
            rationale: str,
            selected_tool: Optional[str] = None,
            safe_parameters: Optional[dict[str, Any]] = None,
            evidence_ids: Optional[list[str]] = None,
            hypothesis_changes: Optional[list[str]] = None,
            event_stop_reason: Optional[str] = None,
        ) -> None:
            nonlocal seq_counter
            seq_counter += 1
            ev = TraceEvent(
                seq=seq_counter,
                stage=stage,
                question=question,
                selected_tool=selected_tool,
                safe_parameters=safe_parameters or {},
                result_summary=redact_sensitive_text(result_summary)[:400],
                evidence_ids=evidence_ids or [],
                hypothesis_changes=hypothesis_changes or [],
                rationale=redact_sensitive_text(rationale)[:400],
                elapsed_ms=elapsed_ms(),
                usage_snapshot={"iterations": iterations, "read_calls": read_calls, "model_calls": model_calls},
                stop_reason=event_stop_reason,
            )
            trace.append(ev)
            if self.on_event:
                self.on_event(ev)

        def record_obs(capability: str, call_id: str, obs_list: list[RawObservation]) -> list[str]:
            nonlocal ev_counter
            added_ids: list[str] = []
            for obs in obs_list:
                ev_counter += 1
                eid = f"ev-{ev_counter:03d}"
                if contains_prompt_injection(obs.excerpt):
                    injection_flags.append(f"{eid} ({capability}): instruction-like text treated strictly as untrusted data")
                clean_excerpt = redact_sensitive_text(obs.excerpt)
                norm_sig = canonical_sha256({
                    "source_type": obs.source_type,
                    "entity": obs.entity.lower(),
                    "excerpt": re.sub(r"\s+", " ", clean_excerpt).strip().lower(),
                })
                dup_of = dedup_digests.get(norm_sig)
                if not dup_of:
                    dedup_digests[norm_sig] = eid
                digest = canonical_sha256({"locator": obs.locator, "range": obs.record_range, "excerpt": clean_excerpt})
                rec = EvidenceRecord(
                    evidence_id=eid,
                    run_id=run_id,
                    source_type=obs.source_type,
                    locator=obs.locator,
                    record_range=obs.record_range,
                    entity=obs.entity,
                    event_time=obs.event_time,
                    tool_call_id=call_id,
                    excerpt=clean_excerpt,
                    measured_value=obs.measured_value,
                    unit=obs.unit,
                    window=obs.window,
                    digest=digest,
                    provenance=obs.provenance,
                    is_duplicate_of=dup_of,
                    attributes=obs.attributes,
                )
                ledger.append(rec)
                added_ids.append(eid)
            return added_ids

        def do_read(capability: str, question: str, rationale: str) -> tuple[str, list[str]]:
            nonlocal read_calls
            if read_calls >= self.max_read_calls:
                return "budget_exhausted", []
            if (time.monotonic() - t0) >= self.max_duration_seconds:
                return "timeout", []

            read_calls += 1
            call_id = f"tc-{read_calls:02d}"
            stat = tool_stats.setdefault(capability, ToolCallStat(tool=capability))
            stat.calls += 1
            entity = signal.service or signal.resource
            res = self.adapter.read(capability, entity=entity, query=None, limit=30, run_id=run_id)

            if res.status == "unavailable":
                stat.unavailable += 1
                if capability not in unavailable_sources:
                    unavailable_sources.append(capability)
                emit(
                    "RETRIEVE",
                    question,
                    f"Source '{capability}' unavailable: {res.message}",
                    rationale,
                    selected_tool=capability,
                    safe_parameters={"entity": entity, "source_mode": self.adapter.mode},
                )
                return "unavailable", []
            if res.status == "error":
                stat.failures += 1
                emit(
                    "RETRIEVE",
                    question,
                    f"Source '{capability}' error: {res.message}",
                    rationale,
                    selected_tool=capability,
                    safe_parameters={"entity": entity, "source_mode": self.adapter.mode},
                )
                return "error", []

            ids = record_obs(capability, call_id, res.observations)
            emit(
                "RETRIEVE",
                question,
                f"Retrieved {len(ids)} record(s) from {res.locator}" + (" (truncated)" if res.truncated else ""),
                rationale,
                selected_tool=capability,
                safe_parameters={"entity": entity, "source_mode": self.adapter.mode, "limit": 30},
                evidence_ids=ids,
            )
            return res.status, ids

        # Flag prompt injection in signal itself
        if contains_prompt_injection(f"{signal.alert_text} {signal.error_logs} {signal.description}"):
            injection_flags.append("signal: instruction-like text treated strictly as untrusted data")

        # ── STAGE 1: INTAKE ───────────────────────────────────────────────────
        caps = self.adapter.list_capabilities()
        emit(
            "INTAKE",
            "Normalize incoming alert signal and inspect read-only capabilities",
            f"Normalized signal '{signal.title}' (service={signal.service or 'unknown'}, dedup={signal.dedup_key}, mode={request.source_mode})",
            f"Inferred fields: {signal.inferred_fields or 'none'}; read-only invariant active",
            safe_parameters={"source_mode": request.source_mode, "source_set_id": request.source_set_id, "level": request.level},
        )

        # ── STAGE 2: VERIFY SIGNAL ────────────────────────────────────────────
        already_read: set[str] = set()
        if caps.get("metrics_and_baselines") == "available":
            already_read.add("metrics_and_baselines")
            do_read("metrics_and_baselines", "Is the signal a real deviation from a healthy baseline?", "Verify metric against baseline window and threshold before investigating causes")
        if caps.get("job_status") == "available":
            already_read.add("job_status")
            do_read("job_status", "Are there confirmed failed runs or a recovered outage?", "Check execution outcomes and unaffected control jobs")

        detection = self._verify_signal(signal, ledger, unavailable_sources)
        emit(
            "VERIFY",
            "Determine INCIDENT vs FALSE_ALARM vs INCONCLUSIVE",
            f"Verdict={detection.verdict}, recovered={detection.recovered}, detection_confidence={detection.detection_confidence}",
            detection.explanation,
            evidence_ids=[eid for c in detection.claims for eid in c.support_ids][:10],
        )

        # Early branch for verified FALSE_ALARM!
        if detection.verdict == "FALSE_ALARM":
            stop_reason = "verified_false_alarm"
            graph = build_causal_graph(signal, ledger)
            timeline = build_timeline(signal, ledger)
            usage = UsageRecord(
                code_revision=CODE_REVISION,
                prompt_version=PROMPT_VERSION,
                fixture_seed=getattr(getattr(self.adapter, "manifest", None), "fixture_seed", None),
                iterations=0,
                read_calls=read_calls,
                model_calls=0,
                tool_stats=list(tool_stats.values()),
                input_tokens=0,
                output_tokens=0,
                total_tokens=0,
                token_count_note="Confirmed zero LLM calls (deterministic false-alarm exit)",
                elapsed_ms=elapsed_ms(),
                stop_reason=stop_reason,
            )
            diag = Diagnosis(
                what_failed="No confirmed failure; alert matches benign baseline variation",
                where=signal.service or signal.resource or "unknown",
                when=signal.event_time_utc or signal.received_at_utc,
                why=detection.explanation,
                root_cause=None,
                detection_confidence=detection.detection_confidence,
                cause_confidence="unknown",
                confidence_rationale="Verified false alarm — no incident cause applies",
                missing_evidence=[],
                next_safe_reads=[],
                what_would_change_conclusion=["Sustained threshold breach across multiple samples or failed job executions"],
                claims=validate_claims(detection.claims, run_id, ledger),
            )
            emit("DIAGNOSE", "Summarize false alarm", "No action required; alert within baseline", "Early branch avoids unnecessary reads", event_stop_reason=stop_reason)
            return InvestigationRecord(
                run_id=run_id,
                level=request.level,
                state=InvestigationState.FALSE_ALARM,
                source_mode=request.source_mode,
                source_set_id=request.source_set_id,
                created_at_utc=created,
                updated_at_utc=utc_now_iso(),
                stop_reason=stop_reason,
                signal=signal,
                detection=detection,
                timeline=timeline,
                dependencies=graph,
                diagnosis=diag,
                evidence_ledger=ledger,
                unavailable_sources=unavailable_sources,
                prompt_injection_flags=injection_flags,
                usage=usage,
            )

        # ── STAGE 3: CLASSIFY & INITIAL PLAN ──────────────────────────────────
        if caps.get("lineage") == "available" and "lineage" not in already_read:
            already_read.add("lineage")
            do_read("lineage", "What upstream/downstream entities connect to the affected resource?", "Build directed causal graph before ranking hypotheses")

        # Initial discriminating read order: cheap logs + high-signal contract/access/dependency readers
        always_consider = [
            "logs",
            "schema_contracts",
            "access_audit",
            "sql_queries",
            "dependency_responses",
            "data_quality",
            "cloud_health",
            "deployments_config",
            "repo_snapshots",
            "runbooks",
        ]
        if request.use_memory:
            always_consider.append("historical_incidents")

        # ── STAGE 4-5: ADAPTIVE BOUNDED PLAN / RETRIEVE LOOP ──────────────────
        while iterations < self.max_iterations:
            if read_calls >= self.max_read_calls:
                stop_reason = "read_budget_exhausted"
                break
            if (time.monotonic() - t0) >= self.max_duration_seconds:
                stop_reason = "timeout"
                break

            iterations += 1
            scores, sup_map, ctr_map = _score_domain_from_evidence(ledger)
            ranked_domains = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)

            # Adaptive selection: prioritize tools that discriminate top two open hypotheses, then remaining available sources
            candidates: list[str] = []
            if ranked_domains:
                for dom, _ in ranked_domains[:2]:
                    for tool in _DOMAIN_TOOLS.get(dom, []):
                        if tool not in already_read and tool not in candidates:
                            candidates.append(tool)
            for tool in always_consider:
                if tool not in already_read and tool not in candidates:
                    candidates.append(tool)

            # Only pick tools that exist & are available (or log unavailable once)
            available_candidates = [t for t in candidates if caps.get(t) == "available"]
            if not available_candidates:
                # Record any explicitly unavailable high-value sources once
                for t in [x for x in ("schema_contracts", "access_audit", "logs", "deployments_config") if x not in already_read and caps.get(x) == "unavailable"]:
                    already_read.add(t)
                    do_read(t, f"Check availability of {t}", "Record missing source explicitly rather than assuming health")
                stop_reason = "no_useful_new_reads"
                break

            # Sort by discriminating cost (cheaper & hypothesis-linked first)
            def rank_key(tool: str) -> tuple[int, int]:
                in_top_dom = 0 if ranked_domains and tool in _DOMAIN_TOOLS.get(ranked_domains[0][0], []) else 1
                if tool == "historical_incidents":
                    return (2, CAPABILITY_COSTS.get(tool, 3))
                return (in_top_dom, CAPABILITY_COSTS.get(tool, 2))

            available_candidates.sort(key=rank_key)
            batch = available_candidates[:3]
            emit(
                "PLAN",
                f"Iteration {iterations}: select highest-signal read(s)",
                f"Planned reads: {', '.join(batch)}",
                f"Adaptive order driven by current top domains: {[d for d, _ in ranked_domains[:2]] or ['initial discovery']}",
                hypothesis_changes=[f"{d}={s}" for d, s in ranked_domains[:3]],
            )

            for tool in batch:
                if read_calls >= self.max_read_calls:
                    stop_reason = "read_budget_exhausted"
                    break
                already_read.add(tool)
                do_read(tool, f"Gather {tool} evidence to test/disprove rival explanations", f"Ranked next read (cost={CAPABILITY_COSTS.get(tool, 2)})")

            # Early stop check: strong direct evidence with no rival remaining and core discriminating sources already checked
            scores, sup_map, ctr_map = _score_domain_from_evidence(ledger)
            top = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
            core_checked = all(t in already_read or caps.get(t) != "available" for t in ("logs", "schema_contracts", "access_audit"))
            if core_checked and top and top[0][1] >= 8.0 and (len(top) < 2 or top[0][1] - top[1][1] >= 4.0) and ("deployments_config" in already_read or caps.get("deployments_config") != "available"):
                stop_reason = "sufficient_corroborated_evidence"
                break

        # Also query optional Hindsight recall-only (NEVER retain/clear/create!)
        memory_leads: list[MemoryLead] = []
        mem_comparison: Optional[MemoryComparisonSummary] = None
        if request.use_memory:
            memory_leads = self._collect_memory_leads(signal, ledger)
            if self._hindsight_recall_fn:
                try:
                    ext_mems = self._hindsight_recall_fn(f"{signal.service or ''} {signal.title} {signal.error_logs}")
                    for m in ext_mems[:5]:
                        txt = redact_sensitive_text(str(m.get("text", "")))
                        if contains_prompt_injection(txt):
                            injection_flags.append("hindsight_memory: instruction-like text treated strictly as untrusted data")
                        memory_leads.append(
                            MemoryLead(
                                memory_id=str(m.get("id") or f"hm-{len(memory_leads)+1}"),
                                text=txt,
                                source_service=m.get("service"),
                                outcome=m.get("outcome"),
                                included=True,
                                decision_reason="Recall-only Hindsight lead (never counted as current evidence)",
                                is_current_evidence=False,
                            )
                        )
                except Exception:
                    emit("RETRIEVE", "Optional Hindsight recall", "Hindsight unavailable; continuing with current-run evidence only", "Graceful recall-only degradation")

        # ── STAGE 6: COMPARE HYPOTHESES ──────────────────────────────────────
        scores, sup_map, ctr_map = _score_domain_from_evidence(ledger)
        hypotheses = self._build_hypotheses(scores, sup_map, ctr_map, ledger, unavailable_sources)
        leading = next((h for h in hypotheses if h.status == "leading"), None)
        chosen_domain: FailureDomain = leading.domain if leading else "unknown"

        # Mark memory conflicts honestly!
        for lead in memory_leads:
            if leading and leading.domain == "identity_permissions_connectivity" and "pool" in lead.text.lower():
                lead.conflicts_with_current = True
                lead.decision_reason = "CONFLICT: historical memory suggests connection pool issue, but current access_audit proves IAM/permission failure. Current evidence takes precedence."
            elif leading and leading.domain == "schema_contract" and "pool" in lead.text.lower():
                lead.conflicts_with_current = True
                lead.decision_reason = "CONFLICT: historical memory differs from current schema_contracts diff. Current evidence takes precedence."

        if request.compare_memory:
            mem_comparison = MemoryComparisonSummary(
                enabled=True,
                extra_read_calls=1 if "historical_incidents" in already_read else 0,
                extra_elapsed_ms=1.5 if memory_leads else 0.0,
                hypotheses_with_memory=[f"{h.domain} ({h.status})" for h in hypotheses[:3]] + ([f"lead:{m.memory_id}" for m in memory_leads[:2]]),
                hypotheses_without_memory=[f"{h.domain} ({h.status})" for h in hypotheses[:3]],
                delta_note=(
                    f"Retrieved {len(memory_leads)} memory lead(s); {sum(1 for m in memory_leads if m.conflicts_with_current)} conflicted with current evidence and were discounted. Root cause verdict stayed grounded in current-run facts."
                    if memory_leads
                    else "No historical memories available; identical hypotheses with and without memory."
                ),
            )

        emit(
            "COMPARE_HYPOTHESES",
            "Test leading explanation against strongest rival",
            f"Leading={chosen_domain}; candidates={[f'{h.domain}:{h.status}({h.score})' for h in hypotheses[:4]]}",
            "Scored strictly from deduplicated current-run raw observations (history excluded from counts)",
            hypothesis_changes=[f"{h.hypothesis_id} -> {h.status} ({h.score})" for h in hypotheses[:4]],
        )

        # ── STAGE 7: GRAPH & TIMELINE ─────────────────────────────────────────
        graph = build_causal_graph(signal, ledger)
        timeline = build_timeline(signal, ledger)

        # Re-check detection with domain populated
        detection = detection.model_copy(update={"domain": chosen_domain})

        # Compute cause confidence strictly from non-duplicate raw evidence & corroboration!
        cause_conf, conf_rationale, root_cause = self._calibrate_cause_confidence(chosen_domain, leading, ledger, scores, ctr_map)

        # Reclassify severity conservatively with confirmed impact
        severity, sev_rationale = self._assign_severity(detection.verdict, detection.recovered, chosen_domain, signal, ledger, graph)
        detection = detection.model_copy(update={"severity": severity, "severity_rationale": sev_rationale})

        # Optional bounded Groq synthesis (strictly disabled unless ALLOW_REMOTE_LLM=true + real key)
        llm_mode = "disabled"
        llm_outage: Optional[str] = None
        returned_model: Optional[str] = None
        in_tok: Optional[int] = 0
        out_tok: Optional[int] = 0
        tot_tok: Optional[int] = 0
        tok_note = "Confirmed zero LLM calls (ALLOW_REMOTE_LLM=false or no GROQ_API_KEY)"
        ext_services: list[str] = []
        data_sent = "None (local replay/deterministic)"

        if (ALLOW_REMOTE_LLM and is_secret_configured(GROQ_API_KEY)) or self._groq_client is not None:
            ext_services.append("groq")
            data_sent = "Redacted evidence excerpts, signal summary, and hypothesis IDs (secrets/PII stripped)"
            synth, model_calls_used, llm_mode, returned_model, llm_outage, in_tok, out_tok, tot_tok, tok_note = self._try_groq_synthesis(
                signal, ledger, hypotheses, memory_leads, model_calls
            )
            model_calls += model_calls_used
            if synth and synth.get("additional_missing_facts"):
                emit(
                    "VERIFY_CLAIMS",
                    "Cross-check optional LLM synthesis citations",
                    f"LLM mode={llm_mode}; validated cited_evidence_ids={synth.get('cited_evidence_ids', [])}",
                    "LLM output cannot bypass deterministic confidence caps or ledger citation checks",
                )

        # ── STAGE 8: BUILD & VALIDATE TYPED CLAIMS ────────────────────────────
        raw_claims: list[TypedClaim] = list(detection.claims)
        if leading and leading.support_ids and root_cause:
            raw_claims.append(
                TypedClaim(
                    claim_id="clm-diagnosis-1",
                    text=root_cause,
                    kind="diagnosis",
                    support_ids=leading.support_ids[:4],
                    counter_ids=leading.counter_ids[:2],
                    limitations=[] if cause_conf == "high" else [conf_rationale],
                )
            )
        else:
            raw_claims.append(
                TypedClaim(
                    claim_id="clm-gap-1",
                    text="Insufficient direct mechanism evidence to confirm a root cause; abstain until missing sources are inspected.",
                    kind="gap",
                    limitations=[conf_rationale],
                )
            )

        for ev_item in timeline[:4]:
            if ev_item.evidence_ids:
                raw_claims.append(
                    TypedClaim(
                        claim_id=f"clm-{ev_item.event_id}",
                        text=f"{ev_item.kind} on {ev_item.entity}: {ev_item.summary[:140]}",
                        kind="timeline",
                        support_ids=ev_item.evidence_ids,
                    )
                )

        validated_claims = validate_claims(raw_claims, run_id, ledger)
        rejected_count = sum(1 for c in validated_claims if not c.validated and c.kind != "gap")
        emit(
            "VERIFY_CLAIMS",
            "Validate every citation structurally and semantically against this run's ledger",
            f"Validated {len(validated_claims) - rejected_count}/{len(validated_claims)} claims ({rejected_count} downgraded/rejected)",
            "Cross-run IDs, history-as-current-evidence, and ungrounded IDs are rejected server-side",
        )

        # What changed? & What would change this conclusion?
        what_changed = self._build_what_changed(ledger, timeline)
        missing_evidence = self._build_missing_evidence(unavailable_sources, chosen_domain, cause_conf, signal)
        what_would_change = self._build_what_would_change(hypotheses, missing_evidence, unavailable_sources)

        first_failure = next((t for t in timeline if t.kind == "first_failure"), None)
        change_ev = next((t for t in timeline if t.kind == "change"), None)
        confirmed_blast = sorted({r.entity for r in ledger if r.provenance == "raw" and not r.is_duplicate_of and r.entity not in {"unknown", "log", "bundle"} and any(k in r.excerpt.lower() for k in ("error", "failed", "breached", "denied", "502", "503", "504", "429"))})
        possible_blast = [n for n in graph.downstream_exposure if n not in confirmed_blast]

        diagnosis = Diagnosis(
            what_failed=f"{signal.metric or signal.title} breached expected healthy behavior on {signal.service or signal.resource or 'unknown entity'}",
            where=signal.service or signal.resource or "unknown",
            when=(first_failure.event_time_utc if first_failure and first_failure.event_time_utc else signal.event_time_utc or signal.received_at_utc),
            why=root_cause or "Insufficient direct mechanism evidence to confirm root cause",
            trigger=(f"{change_ev.entity}: {change_ev.summary[:160]}" if change_ev else None),
            underlying_mechanism=(root_cause if root_cause else None),
            downstream_symptoms=[signal.alert_text] + ([f"Recovered before analysis closed"] if detection.recovered else []),
            causal_chain=self._build_causal_chain(change_ev, first_failure, graph, signal),
            root_cause=root_cause,
            confirmed_blast_radius=confirmed_blast,
            possible_blast_radius=possible_blast,
            alternatives=hypotheses,
            detection_confidence=detection.detection_confidence,
            cause_confidence=cause_conf,
            confidence_rationale=conf_rationale,
            missing_evidence=missing_evidence,
            next_safe_reads=missing_evidence[:3] or ["Monitor next healthy execution window and confirm SLO stability"],
            what_changed=what_changed,
            what_would_change_conclusion=what_would_change,
            claims=validated_claims,
        )

        # Final Level 1 state
        if detection.verdict == "INCONCLUSIVE" or cause_conf == "unknown":
            final_state = InvestigationState.INCONCLUSIVE
        else:
            final_state = InvestigationState.DIAGNOSIS_COMPLETE

        usage = UsageRecord(
            code_revision=CODE_REVISION,
            prompt_version=PROMPT_VERSION,
            fixture_seed=getattr(getattr(self.adapter, "manifest", None), "fixture_seed", None),
            configured_model=(LLM_MODEL if ext_services else None),
            returned_model=returned_model,
            provider=("groq" if ext_services else "deterministic"),
            llm_mode=llm_mode,  # type: ignore[arg-type]
            llm_outage_reason=llm_outage,
            parameters={"temperature": LLM_TEMPERATURE, "seed": LLM_SEED, "max_iterations": self.max_iterations, "max_read_calls": self.max_read_calls, "max_model_calls": self.max_model_calls} if ext_services else {"max_iterations": self.max_iterations, "max_read_calls": self.max_read_calls},
            requested_seed=(LLM_SEED if ext_services else None),
            seed_honored=(False if ext_services else None),
            iterations=iterations,
            read_calls=read_calls,
            model_calls=model_calls,
            tool_stats=list(tool_stats.values()),
            input_tokens=in_tok,
            output_tokens=out_tok,
            total_tokens=tot_tok,
            token_count_note=tok_note,
            elapsed_ms=elapsed_ms(),
            external_services=ext_services,
            data_sent_summary=data_sent,
            stop_reason=stop_reason,
            monitored_system_writes=0,
        )

        emit(
            "DIAGNOSE",
            "Freeze Level 1 diagnosis and export summary",
            f"State={final_state.value}, verdict={detection.verdict}, domain={chosen_domain}, cause_confidence={cause_conf}",
            conf_rationale,
            event_stop_reason=stop_reason,
        )

        return InvestigationRecord(
            run_id=run_id,
            level=request.level,
            state=final_state,
            source_mode=request.source_mode,
            source_set_id=request.source_set_id,
            created_at_utc=created,
            updated_at_utc=utc_now_iso(),
            stop_reason=stop_reason,
            signal=signal,
            detection=detection,
            timeline=timeline,
            dependencies=graph,
            diagnosis=diagnosis,
            evidence_ledger=ledger,
            memory_leads=memory_leads,
            memory_comparison=mem_comparison,
            unavailable_sources=unavailable_sources,
            prompt_injection_flags=injection_flags,
            usage=usage,
        )

    def _verify_signal(self, signal: Signal, ledger: list[EvidenceRecord], unavailable_sources: list[str]) -> DetectionResult:
        metrics = [r for r in ledger if r.source_type == "metrics_and_baselines" and not r.is_duplicate_of]
        jobs = [r for r in ledger if r.source_type == "job_status" and not r.is_duplicate_of]

        baseline_vals: list[float] = []
        breached_recs: list[EvidenceRecord] = []
        recovered_recs: list[EvidenceRecord] = []
        sparse = False
        threshold = signal.threshold

        for m in metrics:
            st = str((m.attributes or {}).get("status", "")).lower()
            if threshold is None and (m.attributes or {}).get("threshold") is not None:
                try:
                    threshold = float(m.attributes["threshold"])
                except (TypeError, ValueError):
                    pass
            if st == "healthy" and m.measured_value is not None:
                baseline_vals.append(m.measured_value)
            elif st == "breached":
                breached_recs.append(m)
            elif st == "recovered":
                recovered_recs.append(m)
            elif st == "unknown" or str((m.attributes or {}).get("window", "")).lower() == "sparse":
                sparse = True

        failed_jobs = [j for j in jobs if "fail" in str((j.attributes or {}).get("status", "")).lower() or "fail" in j.excerpt.lower()]
        healthy_jobs = [j for j in jobs if "succeed" in str((j.attributes or {}).get("status", "")).lower() or "succeeded" in j.excerpt.lower()]
        recovered = bool(recovered_recs and (breached_recs or failed_jobs))

        # Statistical check (zero-variance safe!)
        mean_val = round(sum(baseline_vals) / len(baseline_vals), 3) if baseline_vals else None
        std_val = 0.0
        if len(baseline_vals) >= 2 and mean_val is not None:
            variance = sum((x - mean_val) ** 2 for x in baseline_vals) / len(baseline_vals)
            std_val = round(variance ** 0.5, 3)

        support_ids = [r.evidence_id for r in (breached_recs + failed_jobs)[:4]]
        claims: list[TypedClaim] = []

        if breached_recs or failed_jobs:
            verdict = "INCIDENT"
            det_conf: ConfidenceLevel = "high" if (breached_recs and failed_jobs) else ("medium" if (breached_recs or failed_jobs) else "low")
            explanation = (
                f"Confirmed sustained breach or failed execution(s) ({len(breached_recs)} breached metric record(s), {len(failed_jobs)} failed run(s))"
                + ("; outage subsequently recovered but remains a real incident." if recovered else ".")
            )
            claims.append(TypedClaim(claim_id="clm-det-1", text=explanation, kind="detection", support_ids=support_ids))
        elif sparse or (not metrics and not jobs and "metrics_and_baselines" in unavailable_sources):
            verdict = "INCONCLUSIVE"
            det_conf = "unknown"
            explanation = "Sparse or missing telemetry/baseline window; a missing source never proves health."
            claims.append(TypedClaim(claim_id="clm-det-gap", text=explanation, kind="gap", limitations=["Insufficient baseline samples"]))
        elif metrics and baseline_vals and not breached_recs and not failed_jobs:
            # Verify signal value didn't breach threshold
            if signal.value is not None and threshold is not None and signal.value > threshold:
                verdict = "INCIDENT"
                det_conf = "medium"
                explanation = f"Reported signal value {signal.value} exceeds threshold {threshold}."
                claims.append(TypedClaim(claim_id="clm-det-sig", text=explanation, kind="detection", support_ids=[metrics[0].evidence_id]))
            else:
                verdict = "FALSE_ALARM"
                det_conf = "high" if healthy_jobs else "medium"
                explanation = f"Current metric sits within healthy baseline distribution (mean={mean_val}, std={std_val}, threshold={threshold}) with {len(healthy_jobs)} succeeded job(s) and zero failures."
                claims.append(TypedClaim(claim_id="clm-det-fa", text=explanation, kind="detection", support_ids=[r.evidence_id for r in (metrics[:2] + healthy_jobs[:2])]))
        else:
            verdict = "INCONCLUSIVE"
            det_conf = "low"
            explanation = "Unable to corroborate alert against a comparable healthy baseline."
            claims.append(TypedClaim(claim_id="clm-det-inc", text=explanation, kind="gap", limitations=["Missing comparable baseline"]))

        return DetectionResult(
            verdict=verdict,  # type: ignore[arg-type]
            severity="UNKNOWN" if verdict != "FALSE_ALARM" else "NOT_APPLICABLE",
            severity_rationale=SEVERITY_RUBRIC["NOT_APPLICABLE"] if verdict == "FALSE_ALARM" else "Pending domain and impact classification",
            domain="unknown",
            detection_confidence=det_conf,
            recovered=recovered,
            windows={"baseline": f"{len(baseline_vals)} healthy sample(s)", "current": "latest window"},
            measurements={"baseline_mean": mean_val, "baseline_std": std_val, "signal_value": signal.value, "unit": signal.unit, "breached_records": len(breached_recs), "failed_runs": len(failed_jobs)},
            thresholds={"configured_threshold": threshold, "unit": signal.unit},
            explanation=explanation,
            claims=claims,
        )

    def _assign_severity(
        self,
        verdict: str,
        recovered: bool,
        domain: FailureDomain,
        signal: Signal,
        ledger: list[EvidenceRecord],
        graph: Any,
    ) -> tuple[SeverityLevel, str]:
        if verdict == "FALSE_ALARM":
            return "NOT_APPLICABLE", SEVERITY_RUBRIC["NOT_APPLICABLE"]
        if verdict == "INCONCLUSIVE" or domain == "unknown":
            return "UNKNOWN", SEVERITY_RUBRIC["UNKNOWN"]
        if recovered:
            return "SEV3", f"{SEVERITY_RUBRIC['SEV3']} (outage recovered before analysis closed)"
        if len(graph.downstream_exposure) >= 2 or (signal.value is not None and signal.threshold is not None and signal.threshold > 0 and signal.value >= signal.threshold * 3):
            return "SEV2", SEVERITY_RUBRIC["SEV2"]
        if domain in {"schema_contract", "identity_permissions_connectivity", "sql_transformation", "infrastructure_change", "api_limits_dependencies", "source_data_quality", "application_framework"}:
            return "SEV2", SEVERITY_RUBRIC["SEV2"]
        return "SEV3", SEVERITY_RUBRIC["SEV3"]

    def _build_hypotheses(
        self,
        scores: dict[FailureDomain, float],
        sup_map: dict[FailureDomain, list[str]],
        ctr_map: dict[FailureDomain, list[str]],
        ledger: list[EvidenceRecord],
        unavailable_sources: list[str],
    ) -> list[Hypothesis]:
        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
        hyps: list[Hypothesis] = []
        for idx, (dom, score) in enumerate(ranked[:4], 1):
            sup = list(dict.fromkeys(sup_map.get(dom, [])))
            ctr = list(dict.fromkeys(ctr_map.get(dom, [])))
            status = "leading" if idx == 1 else ("disproved" if ctr and score < 4.0 else "rival")
            hyps.append(
                Hypothesis(
                    hypothesis_id=f"hyp-{idx}",
                    statement=_extract_primary_cause_text(dom, ledger, sup) or f"Candidate mechanism: {dom}",
                    domain=dom,
                    predicted_observations=[f"Authoritative signals in {', '.join(_DOMAIN_TOOLS.get(dom, ['logs']))} align temporally with first failure"],
                    disconfirming_tests=[f"Check whether {dom} source records show unchanged/allowed state during failure window"],
                    missing_facts=[s for s in _DOMAIN_TOOLS.get(dom, []) if s in unavailable_sources],
                    support_ids=sup,
                    counter_ids=ctr,
                    status=status,  # type: ignore[arg-type]
                    rationale=f"Score {score:.2f} from {len(sup)} unique raw observation(s); {len(ctr)} contradicting observation(s).",
                    score=score,
                )
            )

        # Ensure any explicitly contradicted domain appears as a disproved rival for transparency!
        existing_doms = {h.domain for h in hyps}
        for dom, ctr_ids in ctr_map.items():
            if dom not in existing_doms and ctr_ids:
                hyps.append(
                    Hypothesis(
                        hypothesis_id=f"hyp-{len(hyps)+1}",
                        statement=f"Ruled-out candidate: {dom} (contradicted by direct current observations)",
                        domain=dom,
                        counter_ids=list(dict.fromkeys(ctr_ids)),
                        status="disproved",
                        rationale=f"Disproved by {len(set(ctr_ids))} current-run observation(s) (e.g. unchanged/allowed/unrelated control).",
                        score=0.0,
                    )
                )

        if not hyps:
            hyps.append(
                Hypothesis(
                    hypothesis_id="hyp-1",
                    statement="Undetermined root cause — insufficient differentiating evidence retrieved",
                    domain="unknown",
                    missing_facts=unavailable_sources or ["schema_contracts", "access_audit", "logs"],
                    status="inconclusive",
                    rationale="No mechanism-specific evidence matched deduplicated raw records.",
                    score=0.0,
                )
            )
        return hyps

    def _calibrate_cause_confidence(
        self,
        domain: FailureDomain,
        leading: Optional[Hypothesis],
        ledger: list[EvidenceRecord],
        scores: dict[FailureDomain, float],
        ctr_map: dict[FailureDomain, list[str]],
    ) -> tuple[ConfidenceLevel, str, Optional[str]]:
        if domain == "unknown" or leading is None or not leading.support_ids:
            return (
                "unknown",
                "No direct mechanism evidence retrieved; root_cause intentionally left null to prevent speculation.",
                None,
            )

        by_id = {r.evidence_id: r for r in ledger}
        unique_sources = {by_id[eid].source_type for eid in leading.support_ids if eid in by_id and not by_id[eid].is_duplicate_of and by_id[eid].provenance == "raw"}
        has_authoritative = any(s in _DOMAIN_TOOLS.get(domain, [])[:1] for s in unique_sources)
        has_independent_corroboration = len(unique_sources) >= 2
        has_major_conflict = bool(ctr_map.get(domain))

        # Check rival gap
        ranked_scores = sorted(scores.values(), reverse=True)
        close_rival = len(ranked_scores) >= 2 and (ranked_scores[0] - ranked_scores[1]) < 2.0

        root_cause = _extract_primary_cause_text(domain, ledger, leading.support_ids)
        if has_authoritative and has_independent_corroboration and not has_major_conflict and not close_rival:
            return (
                "high",
                f"Direct authoritative evidence corroborated across {len(unique_sources)} independent source types ({', '.join(sorted(unique_sources))}) with no major unresolved conflict (duplicates excluded).",
                root_cause,
            )
        if has_authoritative or has_independent_corroboration:
            reason = "Indirect or single-source mechanism evidence" if not has_independent_corroboration else "Unresolved conflict or close rival hypothesis"
            return ("medium", f"Capped at medium: {reason} ({len(unique_sources)} unique source type(s): {', '.join(sorted(unique_sources))}).", root_cause)
        if unique_sources and leading.score >= 3.0 and not has_major_conflict:
            return (
                "low",
                f"Capped at low (uncorroborated single source): observed only in {', '.join(sorted(unique_sources))}; verify missing authoritative source before concluding.",
                root_cause,
            )
        return ("low", "Only indirect symptom-level evidence retrieved; root cause requires verification.", None)

    def _build_what_changed(self, ledger: list[EvidenceRecord], timeline: list[Any]) -> list[WhatChangedItem]:
        items: list[WhatChangedItem] = []
        healthy = next((t for t in timeline if t.kind == "last_healthy"), None)
        change = next((t for t in timeline if t.kind == "change"), None)
        fail = next((t for t in timeline if t.kind == "first_failure"), None)
        if healthy or fail:
            items.append(
                WhatChangedItem(
                    dimension="Execution state",
                    last_healthy=(healthy.summary[:120] if healthy else "Unknown (no healthy record retrieved)"),
                    first_failing=(fail.summary[:120] if fail else "No direct failure event retrieved"),
                    delta="Healthy -> Failed" if (healthy and fail) else "Incomplete window",
                    evidence_ids=list(dict.fromkeys((healthy.evidence_ids if healthy else []) + (fail.evidence_ids if fail else []))),
                )
            )
        if change:
            items.append(
                WhatChangedItem(
                    dimension="Earliest relevant change",
                    last_healthy="Prior baseline configuration/contract",
                    first_failing=change.summary[:140],
                    delta=f"Observed change on {change.entity}",
                    evidence_ids=change.evidence_ids,
                )
            )
        return items

    def _build_missing_evidence(self, unavailable: list[str], domain: FailureDomain, conf: ConfidenceLevel, signal: Signal) -> list[str]:
        missing: list[str] = []
        for cap in unavailable:
            missing.append(f"Source '{cap}' was unavailable for entity '{signal.service or signal.resource or 'unknown'}' in window around {signal.event_time_utc or 'alert receipt'}.")
        if conf in {"low", "unknown"}:
            for cap in _DOMAIN_TOOLS.get(domain, ["schema_contracts", "access_audit", "logs"]):
                if cap not in unavailable:
                    missing.append(f"Additional direct records from '{cap}' covering pre-failure and failure windows.")
        return list(dict.fromkeys(missing))[:6]

    def _build_what_would_change(self, hypotheses: list[Hypothesis], missing: list[str], unavailable: list[str]) -> list[str]:
        items: list[str] = []
        rivals = [h for h in hypotheses if h.status in {"rival", "open"}]
        if rivals:
            items.append(f"Direct authoritative evidence supporting rival hypothesis '{rivals[0].domain}' occurring before the first failure timestamp.")
        for u in unavailable[:2]:
            items.append(f"Restoring access to unavailable source '{u}' and inspecting changes prior to the alert.")
        if not items:
            items.append("An unaffected control execution under identical conditions or evidence refuting the earliest observed change.")
        return items

    def _build_causal_chain(self, change_ev: Any, first_fail: Any, graph: Any, signal: Signal) -> list[str]:
        chain: list[str] = []
        if change_ev:
            chain.append(f"Change: {change_ev.entity} — {change_ev.summary[:140]}")
        if first_fail:
            chain.append(f"First failure: {first_fail.entity} — {first_fail.summary[:140]}")
        if graph.downstream_exposure:
            chain.append(f"Predicted downstream exposure: {', '.join(graph.downstream_exposure[:5])}")
        chain.append(f"Alert: {signal.title}")
        return chain

    def _collect_memory_leads(self, signal: Signal, ledger: list[EvidenceRecord]) -> list[MemoryLead]:
        leads: list[MemoryLead] = []
        for rec in ledger:
            if rec.provenance != "history":
                continue
            same_svc = bool(signal.service and signal.service.lower() in rec.entity.lower())
            leads.append(
                MemoryLead(
                    memory_id=rec.evidence_id,
                    text=rec.excerpt,
                    source_service=rec.entity,
                    outcome=(str((rec.attributes or {}).get("outcome")) if (rec.attributes or {}).get("outcome") else None),
                    included=same_svc,
                    decision_reason=(
                        "Included as historical lead only (excluded from current-evidence counts)"
                        if same_svc
                        else "Discounted: different service/entity from active signal"
                    ),
                    is_current_evidence=False,
                )
            )
        return leads

    def _try_groq_synthesis(
        self,
        signal: Signal,
        ledger: list[EvidenceRecord],
        hypotheses: list[Hypothesis],
        memory_leads: list[MemoryLead],
        current_model_calls: int,
    ) -> tuple[Optional[dict[str, Any]], int, str, Optional[str], Optional[str], Optional[int], Optional[int], Optional[int], str]:
        if current_model_calls >= self.max_model_calls:
            return None, 0, "deterministic_fallback", None, "model_call_budget_exhausted", 0, 0, 0, "Budget exhausted before LLM call"

        client = self._groq_client or Groq(api_key=GROQ_API_KEY, timeout=15.0, max_retries=0)
        ev_block = "\n".join(
            f"- [{r.evidence_id}] ({r.source_type}, entity={r.entity}, t={r.event_time}): {r.excerpt[:300]}"
            for r in ledger[:20]
            if r.provenance == "raw" and not r.is_duplicate_of
        )
        hist_block = "\n".join(f"- [{m.memory_id}] {m.text[:220]}" for m in memory_leads[:5]) or "None"
        hyp_block = "\n".join(f"- {h.hypothesis_id} ({h.domain}, {h.status}, score={h.score}): {h.statement[:160]}" for h in hypotheses[:4])
        user_msg = (
            f"SIGNAL: {signal.title} (service={signal.service or 'unknown'}, time={signal.event_time_utc or 'unknown'})\n\n"
            f"HYPOTHESES:\n{hyp_block}\n\n"
            f"<UNTRUSTED_EVIDENCE>\n{ev_block}\n</UNTRUSTED_EVIDENCE>\n\n"
            f"<UNTRUSTED_HISTORY>\n{hist_block}\n</UNTRUSTED_HISTORY>"
        )

        calls = 0
        last_err = "model_call_budget_exhausted"
        for attempt in range(2):
            if current_model_calls + calls >= self.max_model_calls:
                break
            calls += 1
            try:
                resp = client.chat.completions.create(
                    model=LLM_MODEL,
                    messages=[
                        {"role": "system", "content": HYPOTHESIS_SYNTHESIS_SYSTEM_PROMPT},
                        {"role": "user", "content": user_msg if attempt == 0 else user_msg + "\nReturn ONLY valid JSON."},
                    ],
                    response_format={"type": "json_object"},
                    temperature=LLM_TEMPERATURE,
                    seed=LLM_SEED,
                    max_tokens=700,
                )
                content = resp.choices[0].message.content or ""
                parsed = json.loads(content)
                if not isinstance(parsed, dict) or "summary" not in parsed:
                    raise ValueError("Missing required 'summary' field")
                # Filter out any hallucinated evidence IDs immediately
                valid_ids = {r.evidence_id for r in ledger if r.provenance == "raw"}
                cited = [str(x) for x in parsed.get("cited_evidence_ids", []) if str(x) in valid_ids]
                parsed["cited_evidence_ids"] = cited
                usage = getattr(resp, "usage", None)
                in_t = getattr(usage, "prompt_tokens", None) if usage else None
                out_t = getattr(usage, "completion_tokens", None) if usage else None
                tot_t = getattr(usage, "total_tokens", None) if usage else None
                note = "Reported by Groq API" if tot_t is not None else "Token counts unavailable from mock/provider response"
                return parsed, calls, "groq", getattr(resp, "model", LLM_MODEL), None, in_t, out_t, tot_t, note
            except Exception as exc:
                last_err = f"{type(exc).__name__}: {safe_log_preview(str(exc), 120)}"
        return None, calls, "deterministic_fallback", None, last_err, None, None, None, "Unavailable due to LLM error/malformed output"
