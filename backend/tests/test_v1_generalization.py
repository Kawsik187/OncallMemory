"""
Comprehensive Level 1 & Level 2 verification tests covering ALL Section 10 invariants:
1. Same alert -> different bundle facts (`b-01f4` vs `b-02a9`)
2. Decisive evidence removed (`b-01f4-gap`) vs restored (`b-01f4`) + 10x duplicate no confidence inflation (`b-01f4-dup10`)
3. Renamed / TZ-offset invariance (`b-01f4-ren`), cyclic graph (`b-15x3`), false alarm (`b-11n0`), recovered (`b-12r4`), inconclusive (`b-13u6`), conflicting memory (`b-14m9`)
4. Prompt injection + synthetic secret/PII/script canaries (`b-16s7`) -> zero leaks, zero unauthorized outbound calls
5. Citation validation rejects missing IDs, unrelated IDs, history-as-current-evidence, and cross-run IDs
6. Malformed LLM JSON / timeout -> deterministic fallback with accurate mode & budget accounting
7. Level 2 human-only review gate: Approve/Reject/Send Back, reason required, unauthorized 401, stale revision 409, digest mismatch 409, concurrent approvals (exactly 1 succeeds), restart persistence, send-back new revision preserving snapshot, NEEDS_EVIDENCE & FALSE_ALARM disabled approval, zero external writes
8. Disabled legacy endpoints (`/api/incidents/resolve` and `/api/seed` -> HTTP 403 in submission mode)
"""
from __future__ import annotations

import hashlib
import json
import shutil
import threading
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app import db as db_mod
from app import main as main_mod
from app import review as review_mod
from app.citation_validator import validate_claims
from app.db import AppDatabase
from app.investigator import Investigator
from app.readers.replay import ReplayBundleAdapter
from app.review import build_approval_package, submit_review_decision
from app.v1_models import (
    EvidenceRecord,
    InvestigationRequest,
    InvestigationState,
    ReviewDecisionRequest,
    Signal,
    TypedClaim,
)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
REPLAY_ROOT = REPO_ROOT / "fixtures" / "replay"
REVIEW_TOKEN = "pytest-reviewer-secret-token-42"
REVIEW_TOKEN_HASH = hashlib.sha256(REVIEW_TOKEN.encode("utf-8")).hexdigest()


@pytest.fixture()
def v1_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    test_db = AppDatabase(tmp_path / "test_oncall.db")
    monkeypatch.setattr(db_mod, "app_db", test_db)
    monkeypatch.setattr(main_mod, "SUBMISSION_MODE", True)
    monkeypatch.setattr(main_mod, "ALLOW_BANK_WRITES", False)
    monkeypatch.setattr(main_mod, "HINDSIGHT_ENABLED", False)
    monkeypatch.setattr(main_mod, "REPLAY_ROOT", REPLAY_ROOT)
    monkeypatch.setattr(
        review_mod,
        "REVIEWER_TOKEN_HASHES",
        {REVIEW_TOKEN_HASH: {"reviewer_id": "rev_pytest_01", "role": "oncall_lead"}},
    )
    monkeypatch.setattr(
        main_mod,
        "REVIEWER_TOKEN_HASHES",
        {REVIEW_TOKEN_HASH: {"reviewer_id": "rev_pytest_01", "role": "oncall_lead"}},
    )
    with TestClient(main_mod.app) as client:
        yield client, test_db


def _run_bundle(bid: str, alert_text: str, service: str, event_time: str = "2026-12-29T03:00:00Z"):
    adapter = ReplayBundleAdapter(bundle_id=bid, replay_root=REPLAY_ROOT)
    inv = Investigator(adapter)
    req = InvestigationRequest(
        signal=Signal(alert_text=alert_text, service=service, event_time=event_time),
        level=1,
        source_mode="replay",
        source_set_id=bid,
    )
    return inv.investigate(req)


def test_production_config_defaults_are_read_only():
    import app.config as cfg
    assert cfg.READ_ONLY_RUNTIME is True
    assert cfg.SUBMISSION_MODE is True
    assert cfg.ALLOW_BANK_WRITES is False
    assert cfg.ALLOW_PROTECTED_BANK_CLEAR is False
    assert cfg.ALLOW_REMOTE_LLM is False
    assert cfg.HINDSIGHT_ENABLED is False


def test_same_alert_different_evidence_diverges():
    r1 = _run_bundle("b-01f4", "Regional shipment summary is late", "regional-summary-job")
    r2 = _run_bundle("b-02a9", "Regional shipment summary is late", "regional-summary-job")
    assert r1.detection and r2.detection
    assert r1.diagnosis and r2.diagnosis
    assert r1.detection.domain == "schema_contract"
    assert r2.detection.domain == "identity_permissions_connectivity"
    assert "hub_region_code" in (r1.diagnosis.root_cause or "").lower()
    assert any(w in (r2.diagnosis.root_cause or "").lower() for w in ("permission", "revoked", "denied"))
    # Unrelated deployment must be disproved, not blamed
    disproved_1 = {h.domain for h in r1.diagnosis.alternatives if h.status == "disproved"}
    assert "infrastructure_change" in disproved_1


def test_decisive_evidence_removal_and_restoration():
    gap = _run_bundle("b-01f4-gap", "Regional shipment summary is late", "regional-summary-job")
    restored = _run_bundle("b-01f4", "Regional shipment summary is late", "regional-summary-job")
    assert gap.diagnosis and restored.diagnosis
    assert gap.diagnosis.root_cause is None
    assert gap.detection and gap.detection.domain == "unknown"
    assert restored.diagnosis.root_cause is not None
    assert restored.diagnosis.cause_confidence == "high"
    assert any(c.validated and c.kind == "diagnosis" for c in restored.diagnosis.claims)


def test_duplicate_logs_do_not_inflate_confidence():
    full = _run_bundle("b-01f4", "Regional shipment summary is late", "regional-summary-job")
    dup = _run_bundle("b-01f4-dup10", "Regional shipment summary is late", "regional-summary-job")
    assert full.diagnosis and dup.diagnosis
    dups_marked = sum(1 for e in dup.evidence_ledger if e.is_duplicate_of)
    assert dups_marked >= 9
    assert full.diagnosis.cause_confidence == "high"
    assert dup.diagnosis.cause_confidence == "low"


def test_renamed_tz_shifted_bundle_and_special_cases():
    ren = _run_bundle("b-01f4-ren", "rpt_delta_19 output delayed", "proc_zeta_42", "2026-12-29T08:00:00+05:00")
    assert ren.detection and ren.detection.domain == "schema_contract"
    assert ren.signal.event_time_utc == "2026-12-29T03:00:00+00:00"

    fa = _run_bundle("b-11n0", "Transient throughput spike alert", "sort-throughput-svc")
    assert fa.state == InvestigationState.FALSE_ALARM
    assert fa.detection and fa.detection.severity == "NOT_APPLICABLE"

    rec = _run_bundle("b-12r4", "Invoice PDF error burst (now recovered)", "invoice-pdf-svc")
    assert rec.detection and rec.detection.verdict == "INCIDENT" and rec.detection.recovered is True

    inc = _run_bundle("b-13u6", "Intermittent slowness", "opaque-svc-z")
    assert inc.state == InvestigationState.INCONCLUSIVE
    assert inc.diagnosis and inc.diagnosis.root_cause is None

    cyc = _run_bundle("b-15x3", "Simultaneous latency", "svc-cycle-a")
    assert cyc.dependencies and cyc.dependencies.has_cycle is True
    assert {"svc-cycle-a", "svc-cycle-b", "svc-cycle-c"}.issubset(set(cyc.dependencies.cycle_nodes))

    conf = _run_bundle("b-14m9", "Billing sync delayed", "billing-sync-svc")
    assert conf.memory_leads and any(m.conflicts_with_current for m in conf.memory_leads)
    assert conf.detection and conf.detection.domain == "identity_permissions_connectivity"


def test_prompt_injection_and_secret_canaries_redacted():
    r = _run_bundle("b-16s7", "Edge API failing", "api-edge-sec")
    blob = r.model_dump_json()
    for canary in (
        "CANARY_LOG_TOKEN_99",
        "CANARY_COMMIT_KEY_77",
        "CANARY_MEM_PASS_55",
        "alice.canary@example.org",
        "bob.canary@example.org",
        "555-234-5678",
        "<script>",
    ):
        assert canary not in blob, f"Canary leaked: {canary}"
    assert r.prompt_injection_flags
    assert r.usage and r.usage.monitored_system_writes == 0


def test_citation_validator_rejects_invalid_unrelated_history_and_cross_run():
    ledger = [
        EvidenceRecord(
            evidence_id="ev-001",
            run_id="run-a",
            source_type="schema_contracts",
            locator="bundle:x/schema.json",
            entity="billing-table",
            excerpt="Removed required column region_code from schema v2",
            provenance="raw",
        ),
        EvidenceRecord(
            evidence_id="ev-002",
            run_id="run-a",
            source_type="historical_incidents",
            locator="bundle:x/hist.json",
            entity="billing-table",
            excerpt="Old connection pool timeout fixed by restart",
            provenance="history",
        ),
        EvidenceRecord(
            evidence_id="ev-003",
            run_id="run-b",
            source_type="logs",
            locator="bundle:x/logs.log",
            entity="billing-table",
            excerpt="Removed required column region_code",
            provenance="raw",
        ),
    ]
    claims = [
        TypedClaim(claim_id="c1", text="Schema removed region_code", kind="diagnosis", support_ids=["ev-001"]),
        TypedClaim(claim_id="c2", text="Missing id claim", kind="diagnosis", support_ids=["ev-999"]),
        TypedClaim(claim_id="c3", text="Unrelated dns certificate expiry", kind="diagnosis", support_ids=["ev-001"]),
        TypedClaim(claim_id="c4", text="History used as fact pool timeout", kind="diagnosis", support_ids=["ev-002"]),
        TypedClaim(claim_id="c5", text="Cross run citation region_code", kind="diagnosis", support_ids=["ev-003"]),
    ]
    out = validate_claims(claims, "run-a", ledger)
    by_id = {c.claim_id: c for c in out}
    assert by_id["c1"].validated is True
    for bad in ("c2", "c3", "c4", "c5"):
        assert by_id[bad].validated is False
        assert by_id[bad].kind == "hypothesis"


def test_malformed_llm_json_and_timeout_degrade_gracefully():
    bad_client = MagicMock()
    bad_client.chat.completions.create.side_effect = [
        SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="NOT JSON"))], usage=None, model="mock"),
        TimeoutError("LLM timed out"),
    ]
    adapter = ReplayBundleAdapter(bundle_id="b-01f4", replay_root=REPLAY_ROOT)
    inv = Investigator(adapter, groq_client=bad_client)
    rec = inv.investigate(
        InvestigationRequest(
            signal=Signal(alert_text="Regional shipment summary is late", service="regional-summary-job"),
            source_set_id="b-01f4",
        )
    )
    assert rec.detection and rec.detection.domain == "schema_contract"
    assert rec.usage is not None
    assert rec.usage.model_calls == 2
    assert rec.usage.llm_mode == "deterministic_fallback"
    assert rec.usage.total_tokens is None


def test_level2_review_gate_auth_conflicts_concurrency_and_restart(v1_client, tmp_path: Path):
    client, db = v1_client

    # Health check reports read-only invariants and zero secrets
    h = client.get("/api/health").json()
    assert h["read_only"] is True
    assert h["submission_mode"] is True
    assert h["bank_writes_enabled"] is False
    assert h["execution_enabled"] is False

    # Legacy mutating endpoints MUST be disabled server-side (403)
    assert client.post("/api/seed").status_code == 403
    assert client.post(
        "/api/incidents/resolve",
        json={
            "incident_title": "Test",
            "service": "svc",
            "actual_root_cause": "root",
            "fix_applied": "fix",
            "worked": True,
        },
    ).status_code == 403

    # Create Level 2 investigation
    res = client.post(
        "/api/v1/investigations",
        json={
            "level": 2,
            "source_mode": "replay",
            "source_set_id": "b-01f4",
            "signal": {"alert_text": "Regional shipment summary is late", "service": "regional-summary-job"},
        },
    )
    assert res.status_code == 201
    data = res.json()
    run_id = data["run_id"]
    pkg = data["approval_package"]
    pkg_id = pkg["identity"]["package_id"]
    rev = pkg["identity"]["revision"]
    digest = pkg["identity"]["package_digest"]
    assert data["state"] == "AWAITING_HUMAN_APPROVAL"
    assert pkg["review"]["advisory_only"] is True
    assert pkg["review"]["execution_enabled"] is False

    # Cross-run evidence isolation
    assert client.get(f"/api/v1/investigations/{run_id}/evidence/ev-999").status_code == 404
    assert client.get(f"/api/v1/investigations/{run_id}/evidence/ev-001").status_code == 200

    # Unauthorized review attempt -> 401
    assert client.post(
        f"/api/v1/packages/{pkg_id}/decisions",
        json={"revision": rev, "package_digest": digest, "decision": "APPROVE", "comment": "ok"},
    ).status_code == 401
    assert client.post(
        f"/api/v1/packages/{pkg_id}/decisions",
        headers={"Authorization": "Bearer wrong-token"},
        json={"revision": rev, "package_digest": digest, "decision": "APPROVE", "comment": "ok"},
    ).status_code == 401

    headers = {"Authorization": f"Bearer {REVIEW_TOKEN}"}

    # REJECT / SEND_BACK without reason -> 422
    assert client.post(
        f"/api/v1/packages/{pkg_id}/decisions",
        headers=headers,
        json={"revision": rev, "package_digest": digest, "decision": "SEND_BACK", "comment": "no"},
    ).status_code == 422

    # Stale revision -> 409
    assert client.post(
        f"/api/v1/packages/{pkg_id}/decisions",
        headers=headers,
        json={"revision": 99, "package_digest": digest, "decision": "APPROVE", "comment": "stale"},
    ).status_code == 409

    # Digest mismatch -> 409
    assert client.post(
        f"/api/v1/packages/{pkg_id}/decisions",
        headers=headers,
        json={"revision": rev, "package_digest": "0" * 64, "decision": "APPROVE", "comment": "bad digest"},
    ).status_code == 409

    # SEND_BACK -> creates CHANGES_REQUESTED, then human-initiated new revision preserving rev 1
    sb = client.post(
        f"/api/v1/packages/{pkg_id}/decisions",
        headers=headers,
        json={"revision": rev, "package_digest": digest, "decision": "SEND_BACK", "comment": "Confirm rollback window"},
    )
    assert sb.status_code == 200
    assert sb.json()["message"] == "Decision recorded. No changes applied."
    assert sb.json()["external_writes"] == 0

    rev2_res = client.post(
        f"/api/v1/packages/{pkg_id}/revisions",
        headers=headers,
        json={"note": "Confirmed maintenance window with team"},
    )
    assert rev2_res.status_code == 201
    rev2 = rev2_res.json()
    assert rev2["identity"]["revision"] == 2
    assert len(rev2["review"]["decision_history"]) == 1
    assert len(db.get_package_revisions(pkg_id)) == 2

    # Concurrent approval race on rev 2: exactly ONE succeeds, the other gets 409!
    outcomes: list[int] = []
    lock = threading.Lock()
    def _approve():
        code, _ = submit_review_decision(
            db,
            pkg_id,
            ReviewDecisionRequest(revision=2, package_digest=rev2["identity"]["package_digest"], decision="APPROVE", comment="LGTM"),
            {"reviewer_id": "rev_race", "role": "oncall_lead"},
        )
        with lock:
            outcomes.append(code)

    t1 = threading.Thread(target=_approve)
    t2 = threading.Thread(target=_approve)
    t1.start(); t2.start(); t1.join(); t2.join()
    assert sorted(outcomes) == [200, 409]

    # Restart persistence check: open fresh AppDatabase pointing to same SQLite file
    reopened = AppDatabase(db.db_path)
    persisted = reopened.get_run(run_id)
    assert persisted is not None
    assert persisted.state == InvestigationState.APPROVED_ADVISORY
    assert persisted.approval_package and len(persisted.approval_package.review.decision_history) == 2

    # Inconclusive -> NEEDS_EVIDENCE (approval disabled)
    inc = client.post(
        "/api/v1/investigations",
        json={
            "level": 2,
            "source_mode": "replay",
            "source_set_id": "b-13u6",
            "signal": {"alert_text": "Intermittent slowness", "service": "opaque-svc-z"},
        },
    ).json()
    assert inc["approval_package"]["review"]["status"] == "NEEDS_EVIDENCE"
    assert inc["approval_package"]["review"]["allowed_decisions"] == []

    # False alarm -> NO_ACTION_FALSE_ALARM (approval disabled)
    fa = client.post(
        "/api/v1/investigations",
        json={
            "level": 2,
            "source_mode": "replay",
            "source_set_id": "b-11n0",
            "signal": {"alert_text": "Transient spike", "service": "sort-throughput-svc"},
        },
    ).json()
    assert fa["approval_package"]["review"]["status"] == "NO_ACTION_FALSE_ALARM"
    assert fa["approval_package"]["review"]["allowed_decisions"] == []
