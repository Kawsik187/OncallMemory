"""Local SQLite persistence with versioned migrations, separate from monitored sources."""
from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, Optional

from app.config import DATABASE_PATH, RETENTION_MAX_RUNS
from app.v1_models import (
    ApprovalPackage,
    EvidenceRecord,
    InvestigationRecord,
    InvestigationState,
    ReviewDecisionRecord,
    TraceEvent,
    utc_now_iso,
)

_MIGRATIONS: list[tuple[int, str]] = [
    (
        1,
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            applied_at_utc TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS runs (
            run_id TEXT PRIMARY KEY,
            level INTEGER NOT NULL,
            state TEXT NOT NULL,
            source_mode TEXT NOT NULL,
            source_set_id TEXT,
            dedup_key TEXT,
            fingerprint TEXT,
            created_at_utc TEXT NOT NULL,
            updated_at_utc TEXT NOT NULL,
            stop_reason TEXT,
            payload_json TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_runs_created ON runs(created_at_utc DESC);
        CREATE INDEX IF NOT EXISTS idx_runs_dedup ON runs(dedup_key);

        CREATE TABLE IF NOT EXISTS trace_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id TEXT NOT NULL,
            seq INTEGER NOT NULL,
            time_utc TEXT NOT NULL,
            event_json TEXT NOT NULL,
            UNIQUE(run_id, seq),
            FOREIGN KEY(run_id) REFERENCES runs(run_id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_trace_run_seq ON trace_events(run_id, seq);

        CREATE TABLE IF NOT EXISTS evidence_records (
            run_id TEXT NOT NULL,
            evidence_id TEXT NOT NULL,
            digest TEXT NOT NULL,
            provenance TEXT NOT NULL,
            record_json TEXT NOT NULL,
            PRIMARY KEY(run_id, evidence_id),
            FOREIGN KEY(run_id) REFERENCES runs(run_id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS approval_packages (
            package_id TEXT NOT NULL,
            revision INTEGER NOT NULL,
            run_id TEXT NOT NULL,
            status TEXT NOT NULL,
            package_digest TEXT NOT NULL,
            created_at_utc TEXT NOT NULL,
            package_json TEXT NOT NULL,
            PRIMARY KEY(package_id, revision),
            FOREIGN KEY(run_id) REFERENCES runs(run_id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_pkg_run ON approval_packages(run_id, revision DESC);

        CREATE TABLE IF NOT EXISTS review_decisions (
            decision_id TEXT PRIMARY KEY,
            package_id TEXT NOT NULL,
            revision INTEGER NOT NULL,
            package_digest TEXT NOT NULL,
            reviewer_id TEXT NOT NULL,
            reviewer_role TEXT NOT NULL,
            decision TEXT NOT NULL,
            comment TEXT NOT NULL,
            decided_at_utc TEXT NOT NULL,
            record_json TEXT NOT NULL,
            FOREIGN KEY(package_id, revision) REFERENCES approval_packages(package_id, revision) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_decisions_pkg ON review_decisions(package_id, revision);
        """,
    ),
]


class AppDatabase:
    def __init__(self, db_path: Path = DATABASE_PATH) -> None:
        self.db_path = Path(db_path)
        self._lock = threading.Lock()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._migrate()
        self.mark_interrupted_on_startup()

    @contextmanager
    def _connect(self, immediate: bool = False) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        try:
            if immediate:
                conn.execute("BEGIN IMMEDIATE;")
            else:
                conn.execute("BEGIN;")
            yield conn
            if conn.in_transaction:
                conn.execute("COMMIT;")
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK;")
            raise
        finally:
            conn.close()

    def _migrate(self) -> None:
        with self._lock:
            with self._connect(immediate=True) as conn:
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, applied_at_utc TEXT NOT NULL)"
                )
                applied = {
                    int(r["version"])
                    for r in conn.execute("SELECT version FROM schema_migrations").fetchall()
                }
                for ver, sql in _MIGRATIONS:
                    if ver not in applied:
                        conn.executescript(sql)
                        # executescript commits implicitly; re-insert migration marker safely
                        conn.execute(
                            "INSERT OR IGNORE INTO schema_migrations(version, applied_at_utc) VALUES (?, ?)",
                            (ver, utc_now_iso()),
                        )

    def mark_interrupted_on_startup(self) -> int:
        """Marks any lingering in-progress runs as INTERRUPTED after an unclean restart."""
        in_progress = (
            InvestigationState.INTAKE.value,
            InvestigationState.VERIFY.value,
            InvestigationState.CLASSIFY.value,
            InvestigationState.PLAN.value,
            InvestigationState.RETRIEVE.value,
            InvestigationState.COMPARE_HYPOTHESES.value,
            InvestigationState.VERIFY_CLAIMS.value,
            InvestigationState.DIAGNOSE.value,
            InvestigationState.EXPORT.value,
            InvestigationState.PROPOSE.value,
        )
        placeholders = ",".join("?" for _ in in_progress)
        now = utc_now_iso()
        with self._lock:
            with self._connect(immediate=True) as conn:
                rows = conn.execute(
                    f"SELECT run_id, payload_json FROM runs WHERE state IN ({placeholders})",
                    in_progress,
                ).fetchall()
                for row in rows:
                    payload = json.loads(row["payload_json"])
                    payload["state"] = InvestigationState.INTERRUPTED.value
                    payload["updated_at_utc"] = now
                    payload["stop_reason"] = "Process restarted before run completed"
                    conn.execute(
                        "UPDATE runs SET state = ?, updated_at_utc = ?, stop_reason = ?, payload_json = ? WHERE run_id = ?",
                        (InvestigationState.INTERRUPTED.value, now, payload["stop_reason"], json.dumps(payload), row["run_id"]),
                    )
                return len(rows)

    def save_run(self, record: InvestigationRecord) -> None:
        payload_json = record.model_dump_json()
        with self._lock:
            with self._connect(immediate=True) as conn:
                conn.execute(
                    """
                    INSERT INTO runs (
                        run_id, level, state, source_mode, source_set_id,
                        dedup_key, fingerprint, created_at_utc, updated_at_utc,
                        stop_reason, payload_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(run_id) DO UPDATE SET
                        state=excluded.state,
                        updated_at_utc=excluded.updated_at_utc,
                        stop_reason=excluded.stop_reason,
                        payload_json=excluded.payload_json
                    """,
                    (
                        record.run_id,
                        record.level,
                        record.state.value,
                        record.source_mode,
                        record.source_set_id,
                        record.signal.dedup_key,
                        record.signal.fingerprint,
                        record.created_at_utc,
                        record.updated_at_utc,
                        record.stop_reason,
                        payload_json,
                    ),
                )
        self._prune_old_runs()

    def _prune_old_runs(self) -> None:
        with self._lock:
            with self._connect(immediate=True) as conn:
                count_row = conn.execute("SELECT COUNT(*) AS c FROM runs").fetchone()
                total = int(count_row["c"]) if count_row else 0
                if total > RETENTION_MAX_RUNS:
                    excess = total - RETENTION_MAX_RUNS
                    conn.execute(
                        "DELETE FROM runs WHERE run_id IN (SELECT run_id FROM runs ORDER BY created_at_utc ASC LIMIT ?)",
                        (excess,),
                    )

    def get_run(self, run_id: str) -> Optional[InvestigationRecord]:
        with self._connect() as conn:
            row = conn.execute("SELECT payload_json FROM runs WHERE run_id = ?", (run_id,)).fetchone()
            if not row:
                return None
            return InvestigationRecord.model_validate_json(row["payload_json"])

    def list_runs(self, limit: int = 50) -> list[dict[str, Any]]:
        limit = max(1, min(200, limit))
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT run_id, level, state, source_mode, source_set_id, dedup_key, created_at_utc, updated_at_utc, stop_reason, payload_json FROM runs ORDER BY created_at_utc DESC LIMIT ?",
                (limit,),
            ).fetchall()
            out: list[dict[str, Any]] = []
            for r in rows:
                payload = json.loads(r["payload_json"])
                sig = payload.get("signal") or {}
                det = payload.get("detection") or {}
                out.append({
                    "run_id": r["run_id"],
                    "level": r["level"],
                    "state": r["state"],
                    "source_mode": r["source_mode"],
                    "source_set_id": r["source_set_id"],
                    "dedup_key": r["dedup_key"],
                    "title": sig.get("title", ""),
                    "service": sig.get("service"),
                    "verdict": det.get("verdict"),
                    "severity": det.get("severity"),
                    "created_at_utc": r["created_at_utc"],
                    "updated_at_utc": r["updated_at_utc"],
                    "stop_reason": r["stop_reason"],
                })
            return out

    def append_trace_event(self, run_id: str, event: TraceEvent) -> None:
        with self._lock:
            with self._connect(immediate=True) as conn:
                conn.execute(
                    "INSERT OR REPLACE INTO trace_events(run_id, seq, time_utc, event_json) VALUES (?, ?, ?, ?)",
                    (run_id, event.seq, event.time_utc, event.model_dump_json()),
                )

    def get_trace_events(self, run_id: str, after_seq: int = 0) -> list[TraceEvent]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT event_json FROM trace_events WHERE run_id = ? AND seq > ? ORDER BY seq ASC",
                (run_id, after_seq),
            ).fetchall()
            return [TraceEvent.model_validate_json(r["event_json"]) for r in rows]

    def save_evidence(self, records: list[EvidenceRecord]) -> None:
        if not records:
            return
        with self._lock:
            with self._connect(immediate=True) as conn:
                for rec in records:
                    conn.execute(
                        """
                        INSERT OR REPLACE INTO evidence_records(run_id, evidence_id, digest, provenance, record_json)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (rec.run_id, rec.evidence_id, rec.digest, rec.provenance, rec.model_dump_json()),
                    )

    def get_evidence(self, run_id: str, evidence_id: str) -> Optional[EvidenceRecord]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT record_json FROM evidence_records WHERE run_id = ? AND evidence_id = ?",
                (run_id, evidence_id),
            ).fetchone()
            return EvidenceRecord.model_validate_json(row["record_json"]) if row else None

    def list_evidence(self, run_id: str) -> list[EvidenceRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT record_json FROM evidence_records WHERE run_id = ? ORDER BY evidence_id ASC",
                (run_id,),
            ).fetchall()
            return [EvidenceRecord.model_validate_json(r["record_json"]) for r in rows]

    def save_package(self, pkg: ApprovalPackage) -> None:
        with self._lock:
            with self._connect(immediate=True) as conn:
                conn.execute(
                    """
                    INSERT INTO approval_packages(package_id, revision, run_id, status, package_digest, created_at_utc, package_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(package_id, revision) DO NOTHING
                    """,
                    (
                        pkg.identity.package_id,
                        pkg.identity.revision,
                        pkg.identity.run_id,
                        pkg.review.status,
                        pkg.identity.package_digest,
                        pkg.identity.generated_at_utc,
                        pkg.model_dump_json(),
                    ),
                )

    def get_latest_package(self, package_id: str) -> Optional[ApprovalPackage]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT package_json FROM approval_packages WHERE package_id = ? ORDER BY revision DESC LIMIT 1",
                (package_id,),
            ).fetchone()
            if not row:
                return None
            pkg = ApprovalPackage.model_validate_json(row["package_json"])
            decisions = self._list_decisions_conn(conn, package_id)
            pkg.review.decision_history = decisions
            return pkg

    def get_package_revisions(self, package_id: str) -> list[ApprovalPackage]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT package_json FROM approval_packages WHERE package_id = ? ORDER BY revision ASC",
                (package_id,),
            ).fetchall()
            return [ApprovalPackage.model_validate_json(r["package_json"]) for r in rows]

    def _list_decisions_conn(self, conn: sqlite3.Connection, package_id: str) -> list[ReviewDecisionRecord]:
        rows = conn.execute(
            "SELECT record_json FROM review_decisions WHERE package_id = ? ORDER BY decided_at_utc ASC",
            (package_id,),
        ).fetchall()
        return [ReviewDecisionRecord.model_validate_json(r["record_json"]) for r in rows]

    def record_decision_atomic(
        self,
        package_id: str,
        expected_revision: int,
        expected_digest: str,
        decision_record: ReviewDecisionRecord,
        new_status: str,
        new_run_state: InvestigationState,
    ) -> tuple[bool, str, Optional[ApprovalPackage]]:
        """
        Atomically validates revision, digest, and current package status before recording a human decision.
        Prevents stale revisions, duplicate conflicting approvals, and race conditions.
        """
        with self._lock:
            with self._connect(immediate=True) as conn:
                row = conn.execute(
                    "SELECT revision, status, package_digest, run_id, package_json FROM approval_packages WHERE package_id = ? ORDER BY revision DESC LIMIT 1",
                    (package_id,),
                ).fetchone()
                if not row:
                    return False, "NOT_FOUND", None

                current_rev = int(row["revision"])
                current_status = str(row["status"])
                current_digest = str(row["package_digest"])
                run_id = str(row["run_id"])

                if current_rev != expected_revision:
                    return False, f"STALE_REVISION: expected revision {expected_revision}, current revision is {current_rev}", None
                if current_digest != expected_digest:
                    return False, "DIGEST_MISMATCH: package digest does not match current frozen snapshot", None
                if current_status != "AWAITING_HUMAN_APPROVAL":
                    return False, f"INVALID_STATE: package is in '{current_status}', not AWAITING_HUMAN_APPROVAL", None

                # Update status atomically with conditional check
                pkg = ApprovalPackage.model_validate_json(row["package_json"])
                pkg.review.status = new_status  # type: ignore[assignment]
                decisions = self._list_decisions_conn(conn, package_id)
                decisions.append(decision_record)
                pkg.review.decision_history = decisions
                pkg.review.allowed_decisions = []

                conn.execute(
                    "INSERT INTO review_decisions(decision_id, package_id, revision, package_digest, reviewer_id, reviewer_role, decision, comment, decided_at_utc, record_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        decision_record.decision_id,
                        package_id,
                        expected_revision,
                        expected_digest,
                        decision_record.reviewer_id,
                        decision_record.reviewer_role,
                        decision_record.decision,
                        decision_record.comment,
                        decision_record.decided_at_utc,
                        decision_record.model_dump_json(),
                    ),
                )
                cur = conn.execute(
                    "UPDATE approval_packages SET status = ?, package_json = ? WHERE package_id = ? AND revision = ? AND status = 'AWAITING_HUMAN_APPROVAL'",
                    (new_status, pkg.model_dump_json(), package_id, expected_revision),
                )
                if cur.rowcount != 1:
                    raise RuntimeError("Concurrent review conflict detected")

                # Sync run record state
                run_row = conn.execute("SELECT payload_json FROM runs WHERE run_id = ?", (run_id,)).fetchone()
                if run_row:
                    run_payload = json.loads(run_row["payload_json"])
                    run_payload["state"] = new_run_state.value
                    run_payload["updated_at_utc"] = decision_record.decided_at_utc
                    run_payload["approval_package"] = pkg.model_dump(mode="json")
                    conn.execute(
                        "UPDATE runs SET state = ?, updated_at_utc = ?, payload_json = ? WHERE run_id = ?",
                        (new_run_state.value, decision_record.decided_at_utc, json.dumps(run_payload), run_id),
                    )
                return True, "OK", pkg


# Default singleton initialized lazily / overridden in tests
app_db: Optional[AppDatabase] = None


def get_db() -> AppDatabase:
    global app_db
    if app_db is None:
        app_db = AppDatabase(DATABASE_PATH)
    return app_db
