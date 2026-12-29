export type SourceMode = 'replay' | 'live_demo' | 'connected';
export type ConfidenceLevel = 'high' | 'medium' | 'low' | 'unknown';
export type SeverityLevel = 'SEV1' | 'SEV2' | 'SEV3' | 'SEV4' | 'UNKNOWN' | 'NOT_APPLICABLE';
export type Verdict = 'INCIDENT' | 'FALSE_ALARM' | 'INCONCLUSIVE';

export interface SignalInput {
  alert_text: string;
  event_id?: string | null;
  source?: string | null;
  event_time?: string | null;
  environment?: string | null;
  service?: string | null;
  resource?: string | null;
  metric?: string | null;
  value?: number | null;
  unit?: string | null;
  threshold?: number | null;
  trace_id?: string | null;
  job_id?: string | null;
  title?: string | null;
  description?: string;
  symptoms?: string;
  error_logs?: string;
  attributes?: Record<string, unknown>;
}

export interface SignalNormalized extends SignalInput {
  title: string;
  received_at_utc: string;
  event_time_utc: string | null;
  inferred_fields: string[];
  fingerprint: string;
  dedup_key: string;
}

export interface InvestigationRequestPayload {
  signal: SignalInput;
  level: 1 | 2;
  source_mode: SourceMode;
  source_set_id?: string | null;
  use_memory?: boolean;
  compare_memory?: boolean;
}

export interface EvidenceRecord {
  evidence_id: string;
  run_id: string;
  source_type: string;
  locator: string;
  record_range: string;
  entity: string;
  event_time: string | null;
  retrieval_time: string;
  tool_call_id: string;
  excerpt: string;
  measured_value: number | null;
  unit: string | null;
  window: string | null;
  digest: string;
  provenance: 'raw' | 'derived' | 'history';
  derived_from: string[];
  computation: string | null;
  is_duplicate_of: string | null;
  attributes: Record<string, unknown>;
}

export interface TypedClaim {
  claim_id: string;
  text: string;
  kind: 'detection' | 'impact' | 'timeline' | 'graph_edge' | 'causal_link' | 'diagnosis' | 'gap' | 'hypothesis';
  support_ids: string[];
  counter_ids: string[];
  limitations: string[];
  validated: boolean;
  validation_note: string | null;
}

export interface Hypothesis {
  hypothesis_id: string;
  statement: string;
  domain: string;
  predicted_observations: string[];
  disconfirming_tests: string[];
  missing_facts: string[];
  support_ids: string[];
  counter_ids: string[];
  status: 'leading' | 'rival' | 'disproved' | 'open' | 'inconclusive';
  rationale: string;
  score: number;
}

export interface GraphNode {
  node_id: string;
  label: string;
  kind: string;
  status: 'healthy' | 'degraded' | 'failed' | 'exposed' | 'changed' | 'unknown';
  evidence_ids: string[];
}

export interface GraphEdge {
  edge_id: string;
  source: string;
  target: string;
  relation: string;
  ordering_basis: 'observed' | 'inferred';
  evidence_ids: string[];
}

export interface CausalGraph {
  nodes: GraphNode[];
  edges: GraphEdge[];
  upstream_triggers: string[];
  downstream_exposure: string[];
  has_cycle: boolean;
  cycle_nodes: string[];
}

export interface TimelineEvent {
  event_id: string;
  event_time_utc: string | null;
  observed_at_utc: string;
  kind: string;
  entity: string;
  summary: string;
  ordering_basis: 'observed' | 'inferred' | 'tied';
  evidence_ids: string[];
}

export interface DetectionResult {
  verdict: Verdict;
  severity: SeverityLevel;
  severity_rationale: string;
  domain: string;
  detection_confidence: ConfidenceLevel;
  recovered: boolean;
  windows: Record<string, unknown>;
  measurements: Record<string, unknown>;
  thresholds: Record<string, unknown>;
  explanation: string;
  claims: TypedClaim[];
}

export interface WhatChangedItem {
  dimension: string;
  last_healthy: string;
  first_failing: string;
  delta: string;
  evidence_ids: string[];
}

export interface Diagnosis {
  what_failed: string;
  where: string;
  when: string;
  why: string | null;
  root_cause: string | null;
  trigger: string | null;
  underlying_mechanism: string | null;
  downstream_symptoms: string[];
  causal_chain: string[];
  confirmed_blast_radius: string[];
  possible_blast_radius: string[];
  alternatives: Hypothesis[];
  what_changed: WhatChangedItem[];
  detection_confidence: ConfidenceLevel;
  cause_confidence: ConfidenceLevel;
  confidence_rationale: string;
  missing_evidence: string[];
  next_safe_reads: string[];
  what_would_change_conclusion: string[];
  claims: TypedClaim[];
}

export interface MemoryLead {
  memory_id: string;
  text: string;
  source_service: string | null;
  outcome: string | null;
  included: boolean;
  decision_reason: string;
  conflicts_with_current: boolean;
  is_current_evidence: boolean;
}

export interface MemoryComparisonSummary {
  enabled: boolean;
  extra_read_calls: number;
  extra_elapsed_ms: number;
  hypotheses_with_memory: string[];
  hypotheses_without_memory: string[];
  delta_note: string;
}

export interface TraceEvent {
  seq: number;
  time_utc: string;
  stage: string;
  question: string;
  selected_tool: string | null;
  safe_parameters: Record<string, unknown>;
  result_summary: string;
  evidence_ids: string[];
  hypothesis_changes: string[];
  rationale: string;
  elapsed_ms: number;
  stop_reason: string | null;
}

export interface ToolCallStat {
  tool: string;
  calls: number;
  failures: number;
  unavailable: number;
}

export interface UsageRecord {
  code_revision: string;
  prompt_version: string;
  fixture_seed: string | null;
  configured_model: string | null;
  returned_model: string | null;
  provider: string;
  llm_mode: 'groq' | 'deterministic_fallback' | 'disabled';
  llm_outage_reason: string | null;
  parameters: Record<string, unknown>;
  requested_seed: number | null;
  seed_honored: boolean | null;
  iterations: number;
  read_calls: number;
  model_calls: number;
  tool_stats: ToolCallStat[];
  input_tokens: number | null;
  output_tokens: number | null;
  total_tokens: number | null;
  token_count_note: string;
  elapsed_ms: number;
  external_services: string[];
  data_sent_summary: string;
  stop_reason: string;
  monitored_system_writes: number;
}

export interface RiskItem {
  risk: string;
  likelihood: 'low' | 'medium' | 'high';
  consequence: 'low' | 'medium' | 'high';
  mitigation: string;
}

export interface ValidationCheck {
  baseline: string;
  metric_or_check: string;
  target: string;
  observation_window: string;
  expected_result: string;
  failure_threshold: string;
  owner: string;
  is_proposed_threshold: boolean;
}

export interface RollbackPlan {
  reversible: 'yes' | 'partial' | 'no' | 'unknown';
  triggers: string[];
  previous_known_good_reference: string | null;
  restoration_sequence: string[];
  data_reconciliation: string;
  post_rollback_checks: string[];
  recovery_plan_note?: string | null;
}

export interface Proposal {
  proposal_kind: 'intervention' | 'no_action' | 'needs_evidence';
  recommended_intervention: string | null;
  why_addresses_mechanism: string;
  affected_resources: string[];
  prerequisites: string[];
  reviewer_role: string;
  alternatives: string[];
  expected_impact: string;
  risks: RiskItem[];
  mitigations: string[];
  remaining_uncertainty: string[];
  dependencies: string[];
  reversibility: 'yes' | 'partial' | 'no' | 'unknown';
  anticipated_downtime: string;
  factual_premise_ids: string[];
  validation_plan: ValidationCheck[];
  rollback_plan: RollbackPlan;
  assumptions: string[];
  unresolved_questions: string[];
  human_steps_plain_language: string[];
  advisory_only: boolean;
  execution_enabled: boolean;
}

export interface ReviewDecisionRecord {
  decision_id: string;
  package_id: string;
  revision: number;
  package_digest: string;
  reviewer_id: string;
  reviewer_role: string;
  decision: 'APPROVE' | 'REJECT' | 'SEND_BACK';
  comment: string;
  decided_at_utc: string;
  message: string;
  external_writes: number;
}

export interface ApprovalPackage {
  identity: {
    schema_version: string;
    package_id: string;
    revision: number;
    run_id: string;
    generated_at_utc: string;
    input_digest: string;
    evidence_snapshot_digest: string;
    package_digest: string;
  };
  proposal: Proposal;
  review: {
    status: 'AWAITING_HUMAN_APPROVAL' | 'APPROVED_ADVISORY' | 'REJECTED' | 'CHANGES_REQUESTED' | 'NEEDS_EVIDENCE' | 'NO_ACTION_FALSE_ALARM';
    reviewer_role: string;
    allowed_decisions: Array<'APPROVE' | 'REJECT' | 'SEND_BACK'>;
    advisory_only: boolean;
    execution_enabled: boolean;
    decision_history: ReviewDecisionRecord[];
  };
}

export interface InvestigationRecord {
  run_id: string;
  level: 1 | 2;
  state: string;
  source_mode: SourceMode;
  source_set_id: string | null;
  created_at_utc: string;
  updated_at_utc: string;
  stop_reason: string | null;
  signal: SignalNormalized;
  detection: DetectionResult | null;
  timeline: TimelineEvent[];
  dependencies: CausalGraph | null;
  diagnosis: Diagnosis | null;
  evidence_ledger: EvidenceRecord[];
  memory_leads: MemoryLead[];
  memory_comparison: MemoryComparisonSummary | null;
  unavailable_sources: string[];
  prompt_injection_flags: string[];
  usage: UsageRecord | null;
  approval_package: ApprovalPackage | null;
}

export interface HealthStatus {
  status: string;
  read_only: boolean;
  submission_mode: boolean;
  bank_writes_enabled: boolean;
  advisory_only: boolean;
  execution_enabled: boolean;
  code_revision: string;
  prompt_version: string;
  llm_model: string;
  groq_configured: boolean;
  allow_remote_llm: boolean;
  model_mode: string;
  hindsight_enabled: boolean;
  hindsight_connected: boolean;
  hindsight_status: string;
  source_modes: {
    replay: { available: boolean; bundle_count: number };
    live_demo: { available: boolean; label: string };
    connected: { available: boolean; provider: string };
  };
  gcp_configured: boolean;
  reviewer_auth_configured: boolean;
  degraded_dependencies: string[];
}

export interface BundleSummary {
  bundle_id: string;
  folder: string;
  manifest_version: string;
  description: string;
  capabilities: string[];
  unavailable_capabilities: string[];
}

export interface DemoExample {
  id: string;
  label: string;
  source_mode: SourceMode;
  source_set_id: string;
  alert_text: string;
  service?: string;
  resource?: string;
  metric?: string;
  value?: number;
  unit?: string;
  threshold?: number;
}

export interface RunSummary {
  run_id: string;
  level: 1 | 2;
  state: string;
  source_mode: SourceMode;
  source_set_id: string | null;
  title: string;
  service: string | null;
  verdict: Verdict | null;
  severity: SeverityLevel | null;
  created_at_utc: string;
}
