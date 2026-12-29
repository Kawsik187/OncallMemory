"""
Level 2 advisory Proposal builder, canonical ApprovalPackage freezer, and
authenticated human-only review state machine.
Enforces advisory_only=True, execution_enabled=False, and ZERO external writes.
"""
from __future__ import annotations

import hashlib
import uuid
from typing import Optional

from app.config import REVIEWER_TOKEN_HASHES
from app.db import AppDatabase
from app.v1_models import (
    ApprovalPackage,
    InvestigationRecord,
    InvestigationState,
    PackageIdentity,
    PackageInvestigation,
    Proposal,
    ReviewDecisionRecord,
    ReviewDecisionRequest,
    ReviewSection,
    RiskItem,
    RollbackPlan,
    ValidationCheck,
    canonical_sha256,
    utc_now_iso,
)

# Plain-language advisory templates keyed strictly by failure domain (never by scenario/service names)
_DOMAIN_PROPOSALS: dict[str, tuple[str, str, list[str], str, str]] = {
    "schema_contract": (
        "Coordinate with the upstream data producer to restore the missing required field or deploy a backward-compatible consumer schema mapping after peer review.",
        "Addresses the confirmed contract mismatch between upstream producer output and downstream consumer column expectations.",
        ["Restore prior producer contract version (preferred fast reversal)", "Add temporary backward-compatible alias/default mapping in consumer", "Defer and hold downstream SLA consumers until schema owner confirms"],
        "low",
        "None expected if executed as additive/backward-compatible change; brief rerun window otherwise",
    ),
    "identity_permissions_connectivity": (
        "Have an authorized IAM administrator restore the minimum read-only permission binding or renew the expired TLS client certificate after reviewing the audit trail.",
        "Directly restores the revoked or expired credential causing authorization/handshake denials on the affected resource.",
        ["Restore exact prior least-privilege IAM binding", "Issue replacement short-lived certificate via authorized CA workflow", "Defer and escalate to security/IAM owner for manual review"],
        "low",
        "Minimal once credential propagation finishes (typically seconds to minutes)",
    ),
    "sql_transformation": (
        "Ask the transformation owner to review and patch the failing SQL expression (e.g., safe division/type-cast guard) in a staging test before promoting.",
        "Eliminates the deterministic SQL error triggered on the affected data partition.",
        ["Guard expression against zero/null/cast edge cases", "Quarantine offending source rows pending review", "Defer job schedule and notify downstream consumers"],
        "low",
        "No service downtime; requires one bounded backfill rerun",
    ),
    "pipeline_orchestration": (
        "Have the pipeline operator inspect blocked upstream sensors/worker capacity and perform a manual targeted rerun only after confirming dependencies are healthy.",
        "Clears stalled orchestration state without blind retries that amplify contention.",
        ["Adjust worker concurrency/slot allocation after capacity review", "Clear stuck upstream dependency wait", "Defer non-critical DAG tasks to protect SLA window"],
        "medium",
        "Backlog drain delay possible during catch-up",
    ),
    "gcp_service_config": (
        "Have the platform owner review and restore the prior service timeout and scaling quota configuration in the cloud configuration repository.",
        "Reverses the restrictive runtime config causing request timeouts and scaling caps.",
        ["Restore previous known-good timeout and max-instance settings", "Request temporary quota adjustment via authorized cloud console", "Defer and shift traffic to healthy control region if available"],
        "low",
        "Rolling revision update without full outage if traffic splitting is available",
    ),
    "infrastructure_change": (
        "Have the infrastructure owner revert the verified offending rollout/port change through standard change control and confirm against the healthy control.",
        "Restores the known-good network/routing target confirmed unaffected in the control region.",
        ["Revert the specific changed configuration attribute via change control", "Drain affected node/region toward healthy control", "Defer pending maintenance window if blast radius is contained"],
        "low",
        "Brief connection reset window possible during rollout reversal",
    ),
    "api_limits_dependencies": (
        "Coordinate with the owning service team to enable conservative backoff/cached fallback handling and confirm upstream rate-limit recovery before resuming full traffic.",
        "Reduces upstream retry pressure and isolates external HTTP 429/503/504 failures.",
        ["Honor Retry-After headers and reduce outbound request rate temporarily", "Serve stale-while-revalidate cached responses where safe", "Defer non-urgent outbound calls until upstream vendor recovers"],
        "low",
        "Temporary feature degradation possible while rate limits cool down",
    ),
    "source_data_quality": (
        "Have data stewards quarantine the anomalous source batch and confirm upstream feed remediation before re-enabling downstream consumption.",
        "Prevents null bursts or duplicate keys from corrupting downstream summaries.",
        ["Hold affected partition and alert upstream feed owner", "Reprocess using last verified clean snapshot", "Defer downstream publish with explicit freshness warning"],
        "low",
        "Freshness delay until clean source batch arrives",
    ),
    "application_framework": (
        "Have the owning engineering team review the offending commit/exception path and prepare a tested bugfix or rollback to the previous known-good release.",
        "Addresses the application-level exception or resource leak directly.",
        ["Revert to prior verified release via standard release process", "Ship targeted null-guard / resource-cleanup patch through CI", "Defer non-critical traffic while capturing diagnostic profiles"],
        "medium",
        "Standard rolling release restart window",
    ),
}


def build_approval_package(
    record: InvestigationRecord,
    *,
    package_id: Optional[str] = None,
    revision: int = 1,
    trace_reference: Optional[str] = None,
) -> ApprovalPackage:
    """Builds a frozen Level 2 ApprovalPackage reusing Level 1 evidence and diagnosis."""
    if not record.detection or not record.diagnosis or not record.dependencies or not record.usage:
        raise ValueError("Cannot build ApprovalPackage from incomplete Level 1 investigation")

    pkg_id = package_id or f"pkg-{record.run_id}-{revision}"
    input_digest = canonical_sha256(record.signal.model_dump(mode="json"))
    ev_digest = canonical_sha256([e.model_dump(mode="json") for e in record.evidence_ledger])
    verdict = record.detection.verdict
    conf = record.diagnosis.cause_confidence
    domain = record.detection.domain

    if verdict == "FALSE_ALARM":
        proposal = Proposal(
            proposal_kind="no_action",
            recommended_intervention=None,
            why_addresses_mechanism="Alert was verified within normal baseline expectations with no confirmed failure; taking production action would introduce unnecessary risk.",
            affected_resources=[record.diagnosis.where],
            prerequisites=[],
            reviewer_role="oncall_lead",
            alternatives=["Monitor next evaluation window", "Adjust alert threshold/suppression rule via normal change review if noise recurs"],
            expected_impact="Zero production change; preserves system stability.",
            risks=[RiskItem(risk="Missed subtle degradation outside measured window", likelihood="low", consequence="low", mitigation="Continue baseline monitoring and re-investigate if threshold breaches sustainably")],
            mitigations=["Verify alert auto-clears across next two polling intervals"],
            remaining_uncertainty=["Assumes available baseline samples represent current seasonal cadence"],
            dependencies=[],
            reversibility="yes",
            anticipated_downtime="None",
            factual_premise_ids=[eid for c in record.detection.claims for eid in c.support_ids],
            assumptions=["Monitoring collectors were healthy during the window"],
            unresolved_questions=[],
            validation_plan=[
                ValidationCheck(
                    baseline=str(record.detection.measurements.get("baseline_mean")),
                    metric_or_check=record.signal.metric or "alert_status",
                    target="Remain within configured threshold",
                    is_proposed_threshold=True,
                    observation_window="Next 30 minutes",
                    expected_result="Zero sustained threshold breaches or failed runs",
                    failure_threshold="Any breached metric across 2+ consecutive samples",
                    owner="oncall_engineer",
                )
            ],
            rollback_plan=RollbackPlan(
                reversible="yes",
                previous_known_good_reference="Current state (no change proposed)",
                triggers=[],
                restoration_sequence=["No restoration needed because no change is proposed"],
                data_reconciliation="Not applicable",
                post_rollback_checks=["Not applicable"],
            ),
            human_steps_plain_language=["Close or acknowledge the alert as a verified false alarm after verifying dashboard stability."],
        )
        review_status = "NO_ACTION_FALSE_ALARM"
        allowed: list = []
    elif verdict == "INCONCLUSIVE" or conf in {"unknown", "low"} or not record.diagnosis.root_cause:
        proposal = Proposal(
            proposal_kind="needs_evidence",
            recommended_intervention=None,
            why_addresses_mechanism="Current evidence is weak, missing, or conflicting; proposing a speculative remediation would violate operational safety.",
            affected_resources=[record.diagnosis.where],
            prerequisites=["Restore access to missing evidence sources listed below"],
            reviewer_role="oncall_lead",
            alternatives=["Gather missing read-only evidence before deciding", "Escalate to owning service team for live inspection"],
            expected_impact="Prevents speculative changes while resolving uncertainty.",
            risks=[RiskItem(risk="Extended diagnosis duration while awaiting missing telemetry", likelihood="medium", consequence="medium", mitigation="Prioritize the specific missing read requests below")],
            mitigations=["Escalate promptly if customer impact grows"],
            remaining_uncertainty=record.diagnosis.missing_evidence,
            dependencies=record.unavailable_sources,
            reversibility="unknown",
            anticipated_downtime="Unknown until root cause is confirmed",
            factual_premise_ids=[eid for c in record.diagnosis.claims for eid in c.support_ids],
            assumptions=[],
            unresolved_questions=record.diagnosis.what_would_change_conclusion,
            validation_plan=[],
            rollback_plan=RollbackPlan(
                reversible="unknown",
                previous_known_good_reference=None,
                triggers=["Any confirmed customer-facing outage escalation"],
                restoration_sequence=["Previous known-good state is unknown; create a verified recovery plan before any change"],
                data_reconciliation="Not applicable until an intervention is scoped",
                post_rollback_checks=["Re-run read-only investigation once missing evidence arrives"],
                recovery_plan_note="Human recovery plan required before executing any future intervention.",
            ),
            human_steps_plain_language=[f"Collect missing read-only evidence: {item}" for item in (record.diagnosis.missing_evidence or ["Logs and upstream change history"])],
        )
        review_status = "NEEDS_EVIDENCE"
        allowed = []
    else:
        rec_text, why_text, alts, likelihood, downtime = _DOMAIN_PROPOSALS.get(
            domain,
            (
                "Have the owning engineer inspect the corroborated mechanism and apply the smallest reversible corrective step through standard change control.",
                "Targets the corroborated failure mechanism identified in Level 1 evidence.",
                ["Apply targeted fix in staging first", "Revert recent relevant change if verified", "Defer and monitor"],
                "medium",
                "Unknown until owner scopes exact change",
            ),
        )
        premise_ids = list(dict.fromkeys([eid for c in record.diagnosis.claims if c.validated for eid in c.support_ids]))
        affected = list(dict.fromkeys([record.diagnosis.where] + record.diagnosis.confirmed_blast_radius))
        change_ref = next((t.summary[:120] for t in record.timeline if t.kind == "change"), None)

        proposal = Proposal(
            proposal_kind="intervention",
            recommended_intervention=rec_text,
            why_addresses_mechanism=why_text,
            affected_resources=affected,
            prerequisites=[
                "Peer review and explicit authorization by designated reviewer role",
                "Verify current system state matches frozen Level 1 evidence snapshot",
                "Confirm no concurrent maintenance or conflicting deployments are in progress",
            ],
            reviewer_role="oncall_lead",
            alternatives=alts,
            expected_impact=f"Expected to restore normal behavior on {', '.join(affected[:3])}; predicted downstream exposure: {', '.join(record.diagnosis.possible_blast_radius[:4]) or 'none mapped'}.",
            risks=[
                RiskItem(risk="Incomplete mitigation if secondary hidden dependency exists", likelihood=likelihood, consequence="medium", mitigation="Monitor validation window closely and verify control execution"),  # type: ignore[arg-type]
                RiskItem(risk="Unintended regression during human change application", likelihood="low", consequence="high", mitigation="Follow staged change control and prepare rollback before starting"),
            ],
            mitigations=[
                "Execute smallest reversible change first",
                "Verify unaffected control remains healthy throughout",
                "Retain human oversight; automated execution is disabled",
            ],
            remaining_uncertainty=record.diagnosis.missing_evidence + ([f"Cause confidence capped at '{conf}': {record.diagnosis.confidence_rationale}"] if conf != "high" else []),
            dependencies=record.dependencies.upstream_triggers + record.dependencies.downstream_exposure,
            reversibility="yes" if domain in {"schema_contract", "identity_permissions_connectivity", "gcp_service_config", "infrastructure_change"} else "partial",
            anticipated_downtime=downtime,
            factual_premise_ids=premise_ids,
            assumptions=[
                "Frozen evidence snapshot reflects the active state of affected resources",
                "Proposed validation thresholds are advisory targets, not confirmed formal SLOs",
            ],
            unresolved_questions=record.diagnosis.what_would_change_conclusion,
            validation_plan=[
                ValidationCheck(
                    baseline=f"{record.detection.measurements.get('signal_value')} {record.signal.unit or ''}".strip(),
                    metric_or_check=record.signal.metric or "primary_error_indicator",
                    target=f"Return below {record.detection.thresholds.get('configured_threshold') or 'baseline'} {record.signal.unit or ''}".strip(),
                    is_proposed_threshold=True,
                    observation_window="30 minutes post-change",
                    expected_result="Sustained healthy baseline and succeeding job runs with zero matching mechanism errors",
                    failure_threshold="Any repeat of the cited mechanism error or sustained threshold breach",
                    owner="service_owner",
                ),
                ValidationCheck(
                    baseline="Failed recent execution(s)",
                    metric_or_check="Job / endpoint execution status",
                    target="2 consecutive clean runs / 0 mechanism errors",
                    is_proposed_threshold=True,
                    observation_window="Next 2 scheduled cycles",
                    expected_result="Clean completion with expected row/response counts",
                    failure_threshold="1 failed run matching the original error signature",
                    owner="oncall_engineer",
                ),
            ],
            rollback_plan=RollbackPlan(
                reversible="yes" if domain in {"schema_contract", "identity_permissions_connectivity", "gcp_service_config", "infrastructure_change"} else "partial",
                previous_known_good_reference=(f"State prior to: {change_ref}" if change_ref else "Unknown — verify last known-good version before applying change"),
                triggers=[
                    "Validation metric breaches failure threshold within 30 minutes",
                    "New error signature appears on affected or downstream exposed entities",
                ],
                restoration_sequence=[
                    "Pause further rollout or dependent batch reruns",
                    "Restore previous known-good contract, permission binding, or configuration through authorized human workflow",
                    "Confirm rollback status across primary entity and control",
                ],
                data_reconciliation="Inspect any partial/delayed partitions generated during the incident window and re-run only verified idempotent batches after human review.",
                post_rollback_checks=[
                    "Confirm metric returns to baseline distribution",
                    "Confirm zero new error signatures in logs/audit stream",
                ],
                recovery_plan_note=(None if change_ref else "Previous exact revision unknown; confirm snapshot/backup before applying."),
            ),
            human_steps_plain_language=[
                "Confirm the Level 1 cited evidence matches the current system state.",
                rec_text,
                "Observe the validation metrics for the full 30-minute window (validation has NOT occurred yet).",
                "Initiate the documented rollback sequence manually if any trigger fires (rollback has NOT occurred yet).",
            ],
        )
        review_status = "AWAITING_HUMAN_APPROVAL"
        allowed = ["APPROVE", "REJECT", "SEND_BACK"]

    pkg = ApprovalPackage(
        identity=PackageIdentity(
            package_id=pkg_id,
            revision=revision,
            run_id=record.run_id,
            input_digest=input_digest,
            evidence_snapshot_digest=ev_digest,
            package_digest="",
        ),
        investigation=PackageInvestigation(
            signal=record.signal,
            source_mode=record.source_mode,
            source_set_id=record.source_set_id,
            detection=record.detection,
            timeline=record.timeline,
            dependencies=record.dependencies,
            diagnosis=record.diagnosis,
            evidence_ledger=record.evidence_ledger,
            memory_leads=record.memory_leads,
            memory_comparison=record.memory_comparison,
            gaps=record.diagnosis.missing_evidence,
            unavailable_sources=record.unavailable_sources,
            prompt_injection_flags=record.prompt_injection_flags,
            trace_reference=trace_reference or f"/api/v1/investigations/{record.run_id}/events",
            usage=record.usage,
        ),
        proposal=proposal,
        review=ReviewSection(
            status=review_status,  # type: ignore[arg-type]
            reviewer_role="oncall_lead",
            allowed_decisions=allowed,
            advisory_only=True,
            execution_enabled=False,
            decision_history=[],
        ),
    )
    pkg.identity.package_digest = pkg.compute_digest()
    return pkg


def authenticate_reviewer(bearer_token: Optional[str]) -> Optional[dict[str, str]]:
    """Verifies reviewer bearer token using SHA-256 hash comparison. Never logs tokens."""
    if not bearer_token:
        return None
    parts = bearer_token.strip().split(" ", 1)
    raw = parts[1].strip() if len(parts) == 2 and parts[0].lower() == "bearer" else bearer_token.strip()
    if not raw:
        return None
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return REVIEWER_TOKEN_HASHES.get(digest)


def submit_review_decision(
    db: AppDatabase,
    package_id: str,
    req: ReviewDecisionRequest,
    reviewer: dict[str, str],
) -> tuple[int, dict]:
    """
    Records a human-only review decision atomically.
    Returns (http_status, response_body).
    Never performs any external write or remediation action.
    """
    if req.decision in {"REJECT", "SEND_BACK"} and len((req.comment or "").strip()) < 5:
        return 422, {"detail": f"A reason (at least 5 characters) is required for {req.decision}."}

    current = db.get_latest_package(package_id)
    if current is None:
        return 404, {"detail": f"Approval package '{package_id}' not found."}

    if current.review.status != "AWAITING_HUMAN_APPROVAL":
        return 409, {"detail": f"Package '{package_id}' is in status '{current.review.status}' and cannot accept decisions."}

    if req.decision == "APPROVE":
        new_status = "APPROVED_ADVISORY"
        new_state = InvestigationState.APPROVED_ADVISORY
    elif req.decision == "REJECT":
        new_status = "REJECTED"
        new_state = InvestigationState.REJECTED
    else:
        new_status = "CHANGES_REQUESTED"
        new_state = InvestigationState.CHANGES_REQUESTED

    decision_rec = ReviewDecisionRecord(
        decision_id=f"dec-{uuid.uuid4().hex[:12]}",
        package_id=package_id,
        revision=req.revision,
        package_digest=req.package_digest,
        reviewer_id=reviewer["reviewer_id"],
        reviewer_role=reviewer["role"],
        decision=req.decision,
        comment=(req.comment or "").strip(),
        decided_at_utc=utc_now_iso(),
        message="Decision recorded. No changes applied.",
        external_writes=0,
    )

    ok, msg, updated = db.record_decision_atomic(
        package_id=package_id,
        expected_revision=req.revision,
        expected_digest=req.package_digest,
        decision_record=decision_rec,
        new_status=new_status,
        new_run_state=new_state,
    )
    if not ok:
        code = 404 if msg == "NOT_FOUND" else 409
        return code, {"detail": msg}

    return 200, {
        "decision": decision_rec.model_dump(mode="json"),
        "package": updated.model_dump(mode="json") if updated else None,
        "message": "Decision recorded. No changes applied.",
        "external_writes": 0,
    }


def create_new_revision_after_send_back(
    db: AppDatabase,
    package_id: str,
    note: str = "",
) -> tuple[int, dict]:
    """Human-initiated new revision after SEND_BACK, preserving the prior immutable snapshot."""
    current = db.get_latest_package(package_id)
    if current is None:
        return 404, {"detail": f"Approval package '{package_id}' not found."}
    if current.review.status != "CHANGES_REQUESTED":
        return 409, {"detail": f"New revision requires status CHANGES_REQUESTED (current: {current.review.status})."}
    run = db.get_run(current.identity.run_id)
    if run is None:
        return 404, {"detail": "Underlying investigation run not found."}

    next_rev = current.identity.revision + 1
    new_pkg = build_approval_package(run, package_id=package_id, revision=next_rev)
    if note.strip():
        new_pkg.proposal.assumptions.append(f"Revision {next_rev} human note: {note.strip()[:300]}")
        new_pkg.identity.package_digest = new_pkg.compute_digest()

    db.save_package(new_pkg)
    # Preserve immutable prior decision history on the returned view & synced run snapshot
    new_pkg.review.decision_history = list(current.review.decision_history)
    run.state = InvestigationState.AWAITING_HUMAN_APPROVAL
    run.updated_at_utc = utc_now_iso()
    run.approval_package = new_pkg
    db.save_run(run)
    return 201, new_pkg.model_dump(mode="json")
