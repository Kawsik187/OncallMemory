"""Typed Level 1 & Level 2 schemas for OnCall Memory investigation & approval workflows."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field, field_validator


class InvestigationState(str, Enum):
    INTAKE = "INTAKE"
    VERIFY = "VERIFY"
    CLASSIFY = "CLASSIFY"
    PLAN = "PLAN"
    RETRIEVE = "RETRIEVE"
    COMPARE_HYPOTHESES = "COMPARE_HYPOTHESES"
    VERIFY_CLAIMS = "VERIFY_CLAIMS"
    DIAGNOSE = "DIAGNOSE"
    EXPORT = "EXPORT"
    DIAGNOSIS_COMPLETE = "DIAGNOSIS_COMPLETE"
    FALSE_ALARM = "FALSE_ALARM"
    INCONCLUSIVE = "INCONCLUSIVE"
    PROPOSE = "PROPOSE"
    AWAITING_HUMAN_APPROVAL = "AWAITING_HUMAN_APPROVAL"
    APPROVED_ADVISORY = "APPROVED_ADVISORY"
    REJECTED = "REJECTED"
    CHANGES_REQUESTED = "CHANGES_REQUESTED"
    NEEDS_EVIDENCE = "NEEDS_EVIDENCE"
    INTERRUPTED = "INTERRUPTED"
    FAILED = "FAILED"


FailureDomain = Literal[
    "pipeline_orchestration",
    "schema_contract",
    "sql_transformation",
    "gcp_service_config",
    "identity_permissions_connectivity",
    "infrastructure_change",
    "api_limits_dependencies",
    "source_data_quality",
    "application_framework",
    "other",
    "unknown",
]

SeverityLevel = Literal["SEV1", "SEV2", "SEV3", "SEV4", "UNKNOWN", "NOT_APPLICABLE"]
ConfidenceLevel = Literal["high", "medium", "low", "unknown"]
SourceMode = Literal["replay", "live_demo", "connected"]
Verdict = Literal["INCIDENT", "FALSE_ALARM", "INCONCLUSIVE"]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def canonical_sha256(payload: Any) -> str:
    serialized = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def parse_to_utc_iso(raw: Optional[str]) -> Optional[str]:
    if not raw or not str(raw).strip():
        return None
    s = str(raw).strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    except ValueError:
        return None


class Signal(BaseModel):
    """Accepts a plain text alert or structured JSON; compatible with legacy IncidentInput fields."""
    alert_text: str = Field("", max_length=8000, description="Free-text alert or summary message")
    title: str = Field("", max_length=300, description="Legacy/structured alert title")
    service: Optional[str] = Field(None, max_length=120, description="Affected service (optional; may be unknown)")
    resource: Optional[str] = Field(None, max_length=240, description="Affected dataset/job/resource")
    environment: Optional[str] = Field(None, max_length=64)
    event_id: Optional[str] = Field(None, max_length=160)
    source: Optional[str] = Field(None, max_length=120)
    event_time: Optional[str] = Field(None, max_length=64, description="ISO-8601 event timestamp with optional offset")
    event_time_utc: Optional[str] = Field(None, description="Normalized UTC timestamp")
    received_at_utc: str = Field(default_factory=utc_now_iso)
    metric: Optional[str] = Field(None, max_length=120)
    value: Optional[float] = None
    unit: Optional[str] = Field(None, max_length=40)
    threshold: Optional[float] = None
    trace_id: Optional[str] = Field(None, max_length=160)
    job_id: Optional[str] = Field(None, max_length=160)
    description: str = Field("", max_length=4000)
    symptoms: str = Field("", max_length=4000)
    error_logs: str = Field("", max_length=20000)
    attributes: dict[str, Any] = Field(default_factory=dict)
    inferred_fields: list[str] = Field(default_factory=list)
    fingerprint: Optional[str] = None
    dedup_key: Optional[str] = None

    @field_validator("alert_text", "title", "description", "symptoms", "error_logs", mode="before")
    @classmethod
    def clean_text(cls, v: Any) -> str:
        if v is None:
            return ""
        return str(v).strip()

    @field_validator("service", "resource", "environment", "event_id", "source", "event_time", "metric", "unit", "trace_id", "job_id", mode="before")
    @classmethod
    def clean_opt(cls, v: Any) -> Optional[str]:
        if v is None:
            return None
        s = str(v).strip()
        return s or None

    def normalize(self) -> "Signal":
        """Returns normalized copy with UTC time, inferred labels, and stable sanitized fingerprint."""
        if not any([self.alert_text, self.title, self.description, self.symptoms, self.error_logs, self.metric]):
            raise ValueError("Signal must include an alert message, title, symptoms, logs, or metric")

        inferred: list[str] = list(self.inferred_fields)
        title = self.title or (self.alert_text[:180] if self.alert_text else f"{self.metric or 'alert'} anomaly")
        alert_text = self.alert_text or title
        if not self.title and self.alert_text:
            inferred.append("title")

        norm_time = parse_to_utc_iso(self.event_time) if self.event_time else None
        if self.event_time and not norm_time:
            raise ValueError(f"Invalid ISO-8601 event_time: '{self.event_time}'")

        service = self.service
        if not service:
            # Gentle pattern inference only — explicitly labeled as inferred
            m = re.search(r"\b(?:service|svc|job)[:=]\s*([A-Za-z0-9_.\-/]+)", f"{alert_text} {self.description}", re.I)
            if m:
                service = m.group(1)
                inferred.append("service")

        fp_basis = {
            "title": alert_text.lower()[:200],
            "service": (service or "unknown").lower(),
            "resource": (self.resource or "").lower(),
            "metric": (self.metric or "").lower(),
            "environment": (self.environment or "").lower(),
        }
        fingerprint = canonical_sha256(fp_basis)[:24]
        dedup_key = (
            f"evt:{(self.source or 'default').lower()}:{self.event_id}"
            if self.event_id
            else f"fp:{fingerprint}:{(norm_time or '')[:16]}"
        )
        return self.model_copy(
            update={
                "title": title,
                "alert_text": alert_text,
                "service": service,
                "event_time_utc": norm_time,
                "inferred_fields": sorted(set(inferred)),
                "fingerprint": fingerprint,
                "dedup_key": dedup_key,
            }
        )


class InvestigationRequest(BaseModel):
    signal: Signal
    level: Literal[1, 2] = 1
    source_mode: SourceMode = "replay"
    source_set_id: Optional[str] = Field(None, max_length=120, description="Authorized replay bundle ID or live/connected source set")
    use_memory: bool = True
    compare_memory: bool = False


class EvidenceRecord(BaseModel):
    evidence_id: str
    run_id: str
    source_type: str
    locator: str
    record_range: str = ""
    entity: str = "unknown"
    event_time: Optional[str] = None
    retrieval_time: str = Field(default_factory=utc_now_iso)
    tool_call_id: str = ""
    excerpt: str = ""
    measured_value: Optional[float] = None
    unit: Optional[str] = None
    window: Optional[str] = None
    digest: str = ""
    provenance: Literal["raw", "derived", "history"] = "raw"
    derived_from: list[str] = Field(default_factory=list)
    computation: Optional[str] = None
    is_duplicate_of: Optional[str] = None
    attributes: dict[str, Any] = Field(default_factory=dict)


class TypedClaim(BaseModel):
    claim_id: str
    text: str
    kind: Literal["detection", "impact", "timeline", "graph_edge", "causal_link", "diagnosis", "gap", "hypothesis"]
    support_ids: list[str] = Field(default_factory=list)
    counter_ids: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    validated: bool = False
    validation_note: Optional[str] = None


class Hypothesis(BaseModel):
    hypothesis_id: str
    statement: str
    domain: FailureDomain
    predicted_observations: list[str] = Field(default_factory=list)
    disconfirming_tests: list[str] = Field(default_factory=list)
    missing_facts: list[str] = Field(default_factory=list)
    support_ids: list[str] = Field(default_factory=list)
    counter_ids: list[str] = Field(default_factory=list)
    status: Literal["leading", "rival", "disproved", "open", "inconclusive"] = "open"
    rationale: str = ""
    score: float = 0.0


class GraphNode(BaseModel):
    node_id: str
    label: str
    kind: Literal["dataset", "job", "table", "service", "deployment", "identity", "dependency", "metric", "alert", "unknown"]
    status: Literal["healthy", "degraded", "failed", "exposed", "changed", "unknown"] = "unknown"
    evidence_ids: list[str] = Field(default_factory=list)


class GraphEdge(BaseModel):
    edge_id: str
    source: str
    target: str
    relation: str
    ordering_basis: Literal["observed", "inferred"] = "observed"
    evidence_ids: list[str] = Field(default_factory=list)


class CausalGraph(BaseModel):
    nodes: list[GraphNode] = Field(default_factory=list)
    edges: list[GraphEdge] = Field(default_factory=list)
    upstream_triggers: list[str] = Field(default_factory=list)
    downstream_exposure: list[str] = Field(default_factory=list)
    has_cycle: bool = False
    cycle_nodes: list[str] = Field(default_factory=list)


class TimelineEvent(BaseModel):
    event_id: str
    event_time_utc: Optional[str] = None
    observed_at_utc: Optional[str] = None
    kind: Literal["last_healthy", "change", "first_failure", "propagation", "alert", "recovery", "observation"]
    entity: str
    summary: str
    ordering_basis: Literal["observed", "inferred", "tied"] = "observed"
    evidence_ids: list[str] = Field(default_factory=list)


class DetectionResult(BaseModel):
    verdict: Verdict
    severity: SeverityLevel
    severity_rationale: str
    domain: FailureDomain
    detection_confidence: ConfidenceLevel
    recovered: bool = False
    windows: dict[str, str] = Field(default_factory=dict)
    measurements: dict[str, Any] = Field(default_factory=dict)
    thresholds: dict[str, Any] = Field(default_factory=dict)
    explanation: str
    claims: list[TypedClaim] = Field(default_factory=list)


class WhatChangedItem(BaseModel):
    dimension: str
    last_healthy: str
    first_failing: str
    delta: str
    evidence_ids: list[str] = Field(default_factory=list)


class Diagnosis(BaseModel):
    what_failed: str
    where: str
    when: str
    why: str
    trigger: Optional[str] = None
    underlying_mechanism: Optional[str] = None
    downstream_symptoms: list[str] = Field(default_factory=list)
    causal_chain: list[str] = Field(default_factory=list)
    root_cause: Optional[str] = None
    confirmed_blast_radius: list[str] = Field(default_factory=list)
    possible_blast_radius: list[str] = Field(default_factory=list)
    alternatives: list[Hypothesis] = Field(default_factory=list)
    detection_confidence: ConfidenceLevel = "unknown"
    cause_confidence: ConfidenceLevel = "unknown"
    confidence_rationale: str = ""
    missing_evidence: list[str] = Field(default_factory=list)
    next_safe_reads: list[str] = Field(default_factory=list)
    what_changed: list[WhatChangedItem] = Field(default_factory=list)
    what_would_change_conclusion: list[str] = Field(default_factory=list)
    claims: list[TypedClaim] = Field(default_factory=list)


class MemoryLead(BaseModel):
    memory_id: str
    text: str
    source_service: Optional[str] = None
    outcome: Optional[str] = None
    included: bool = True
    decision_reason: str
    conflicts_with_current: bool = False
    is_current_evidence: Literal[False] = False


class MemoryComparisonSummary(BaseModel):
    enabled: bool = False
    extra_read_calls: int = 0
    extra_elapsed_ms: float = 0.0
    hypotheses_with_memory: list[str] = Field(default_factory=list)
    hypotheses_without_memory: list[str] = Field(default_factory=list)
    delta_note: str = ""


class TraceEvent(BaseModel):
    seq: int
    time_utc: str = Field(default_factory=utc_now_iso)
    stage: str
    question: str
    selected_tool: Optional[str] = None
    safe_parameters: dict[str, Any] = Field(default_factory=dict)
    result_summary: str
    evidence_ids: list[str] = Field(default_factory=list)
    hypothesis_changes: list[str] = Field(default_factory=list)
    rationale: str
    elapsed_ms: float = 0.0
    usage_snapshot: dict[str, Any] = Field(default_factory=dict)
    stop_reason: Optional[str] = None


class ToolCallStat(BaseModel):
    tool: str
    calls: int = 0
    failures: int = 0
    unavailable: int = 0


class UsageRecord(BaseModel):
    code_revision: str
    prompt_version: str
    fixture_seed: Optional[str] = None
    configured_model: Optional[str] = None
    returned_model: Optional[str] = None
    provider: str = "deterministic"
    llm_mode: Literal["groq", "deterministic_fallback", "disabled"] = "disabled"
    llm_outage_reason: Optional[str] = None
    parameters: dict[str, Any] = Field(default_factory=dict)
    requested_seed: Optional[int] = None
    seed_honored: Optional[bool] = None
    iterations: int = 0
    read_calls: int = 0
    model_calls: int = 0
    tool_stats: list[ToolCallStat] = Field(default_factory=list)
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    token_count_note: str = "Confirmed zero LLM calls"
    elapsed_ms: float = 0.0
    external_services: list[str] = Field(default_factory=list)
    data_sent_summary: str = "None (local replay/deterministic)"
    stop_reason: str = ""
    monitored_system_writes: Literal[0] = 0


# ================= LEVEL 2: Proposal & Approval Package =================

class RiskItem(BaseModel):
    risk: str
    likelihood: Literal["low", "medium", "high", "unknown"]
    consequence: Literal["low", "medium", "high", "unknown"]
    mitigation: str


class ValidationCheck(BaseModel):
    baseline: str
    metric_or_check: str
    target: str
    is_proposed_threshold: bool = True
    observation_window: str
    expected_result: str
    failure_threshold: str
    owner: str


class RollbackPlan(BaseModel):
    reversible: Literal["yes", "partial", "no", "unknown"]
    previous_known_good_reference: Optional[str] = None
    triggers: list[str] = Field(default_factory=list)
    restoration_sequence: list[str] = Field(default_factory=list)
    data_reconciliation: str
    post_rollback_checks: list[str] = Field(default_factory=list)
    recovery_plan_note: Optional[str] = None


class Proposal(BaseModel):
    proposal_kind: Literal["intervention", "no_action", "needs_evidence"]
    recommended_intervention: Optional[str] = None
    why_addresses_mechanism: str
    affected_resources: list[str] = Field(default_factory=list)
    prerequisites: list[str] = Field(default_factory=list)
    reviewer_role: str = "oncall_lead"
    alternatives: list[str] = Field(default_factory=list)
    expected_impact: str
    risks: list[RiskItem] = Field(default_factory=list)
    mitigations: list[str] = Field(default_factory=list)
    remaining_uncertainty: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)
    reversibility: Literal["yes", "partial", "no", "unknown"] = "unknown"
    anticipated_downtime: str = "Unknown"
    factual_premise_ids: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    unresolved_questions: list[str] = Field(default_factory=list)
    validation_plan: list[ValidationCheck] = Field(default_factory=list)
    rollback_plan: RollbackPlan
    human_steps_plain_language: list[str] = Field(default_factory=list)
    advisory_only: Literal[True] = True
    execution_enabled: Literal[False] = False


class PackageIdentity(BaseModel):
    schema_version: str = "1.0.0"
    package_id: str
    revision: int = 1
    run_id: str
    generated_at_utc: str = Field(default_factory=utc_now_iso)
    input_digest: str
    evidence_snapshot_digest: str
    package_digest: str = ""


class PackageInvestigation(BaseModel):
    signal: Signal
    source_mode: SourceMode
    source_set_id: Optional[str] = None
    detection: DetectionResult
    timeline: list[TimelineEvent] = Field(default_factory=list)
    dependencies: CausalGraph
    diagnosis: Diagnosis
    evidence_ledger: list[EvidenceRecord] = Field(default_factory=list)
    memory_leads: list[MemoryLead] = Field(default_factory=list)
    memory_comparison: Optional[MemoryComparisonSummary] = None
    gaps: list[str] = Field(default_factory=list)
    unavailable_sources: list[str] = Field(default_factory=list)
    prompt_injection_flags: list[str] = Field(default_factory=list)
    trace_reference: str
    usage: UsageRecord


class ReviewDecisionRecord(BaseModel):
    decision_id: str
    package_id: str
    revision: int
    package_digest: str
    reviewer_id: str
    reviewer_role: str
    decision: Literal["APPROVE", "REJECT", "SEND_BACK"]
    comment: str = ""
    decided_at_utc: str = Field(default_factory=utc_now_iso)
    message: str = "Decision recorded. No changes applied."
    external_writes: Literal[0] = 0


class ReviewSection(BaseModel):
    status: Literal["AWAITING_HUMAN_APPROVAL", "APPROVED_ADVISORY", "REJECTED", "CHANGES_REQUESTED", "NEEDS_EVIDENCE", "NO_ACTION_FALSE_ALARM"]
    reviewer_role: str = "oncall_lead"
    allowed_decisions: list[Literal["APPROVE", "REJECT", "SEND_BACK"]] = Field(default_factory=list)
    advisory_only: Literal[True] = True
    execution_enabled: Literal[False] = False
    decision_history: list[ReviewDecisionRecord] = Field(default_factory=list)


class ApprovalPackage(BaseModel):
    identity: PackageIdentity
    investigation: PackageInvestigation
    proposal: Proposal
    review: ReviewSection

    def compute_digest(self) -> str:
        """SHA-256 over canonical payload excluding package_digest and later review decisions."""
        payload = self.model_dump(mode="json")
        payload["identity"]["package_digest"] = ""
        payload["review"]["decision_history"] = []
        payload["review"]["status"] = "FROZEN_FOR_DIGEST"
        return canonical_sha256(payload)


class ReviewDecisionRequest(BaseModel):
    decision: Literal["APPROVE", "REJECT", "SEND_BACK"]
    comment: str = Field("", max_length=2000)
    revision: int = Field(..., ge=1)
    package_digest: str = Field(..., min_length=16, max_length=128)


class InvestigationRecord(BaseModel):
    run_id: str
    level: Literal[1, 2]
    state: InvestigationState
    source_mode: SourceMode
    source_set_id: Optional[str] = None
    created_at_utc: str
    updated_at_utc: str
    stop_reason: Optional[str] = None
    signal: Signal
    detection: Optional[DetectionResult] = None
    timeline: list[TimelineEvent] = Field(default_factory=list)
    dependencies: Optional[CausalGraph] = None
    diagnosis: Optional[Diagnosis] = None
    evidence_ledger: list[EvidenceRecord] = Field(default_factory=list)
    memory_leads: list[MemoryLead] = Field(default_factory=list)
    memory_comparison: Optional[MemoryComparisonSummary] = None
    unavailable_sources: list[str] = Field(default_factory=list)
    prompt_injection_flags: list[str] = Field(default_factory=list)
    usage: Optional[UsageRecord] = None
    approval_package: Optional[ApprovalPackage] = None
    error_message: Optional[str] = None
