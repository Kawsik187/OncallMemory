# OnCall Memory — Submission Checklist & Judge Q&A

## Requirement Checklist

| Requirement | Status | Evidence / Path |
| --- | --- | --- |
| Level 1 independent runnable checkpoint | Verified | `docs/level1/README.md`, `docs/level1/b-01f4/`, `b-02a9/`, `b-11n0/`, `b-13u6/`, `b-01f4-ren/` |
| Single signal intake (no preset auto-selected, blank start) | Verified | `frontend/src/App.tsx`, `docs/screenshots/01_landing_empty.png`, `frontend/tests/integration/App.test.tsx` |
| Read-only runtime invariant (`writes=0` before & after approval) | Verified | `backend/app/config.py`, `backend/tests/test_v1_generalization.py`, `docs/EVALUATION_REPORT.md` |
| Legacy `resolve` and `seed` disabled server-side (`403`) | Verified | `backend/app/main.py`, `test_level2_review_gate_auth_conflicts_concurrency_and_restart` |
| Three source modes (`replay`, `live_demo`, `connected`) | Verified (replay live; live_demo + GCP mock-verified) | `backend/app/readers/`, `scripts/live_producer.py`, `backend/tests/test_adapters_and_exports.py` |
| Bounded adaptive state machine with stop reasons | Verified | `backend/app/investigator.py`, `trace.jsonl` exports |
| Directed causal graph + cycle detection + UTC timeline | Verified | `backend/app/graph_timeline.py`, `b-15x3` cycle test |
| Server-side structural + semantic citation validator | Verified | `backend/app/citation_validator.py`, `test_citation_validator_*` |
| Untrusted input defense, secret/PII/script redaction, outbound allowlist | Verified | `backend/app/security.py`, `b-16s7` (`0` canary leaks) |
| Versioned `ApprovalPackage` + JSON Schema + canonical SHA-256 digest | Verified | `backend/app/v1_models.py`, `docs/schemas/approval_package.schema.json` |
| Atomic human-only review gate (`Approve`/`Reject`/`Send Back`, no auto-apply) | Verified | `backend/app/db.py`, `backend/app/review.py`, concurrent race test `[200, 409]` |
| SQLite persistence across refresh & restart + `INTERRUPTED` recovery | Verified | `backend/app/db.py`, restart persistence test |
| Sanitized exports (`json`, `md`, `html`, `zip` with manifest SHA-256) | Verified | `backend/app/exporter.py`, `docs/level2/`, `test_export_zip_*` |
| Held-out evaluation harness (`eval/run_eval.py`) | Verified | `19/19` synthetic cases passed (`docs/EVALUATION_REPORT.md`) |
| Provenance & organizer eligibility notice | Documented | `PROVENANCE.md` (flagged for organizer review) |
| Model, prompts & usage declaration | Documented | `docs/MODEL_AND_USAGE_DECLARATION.md` |
| Clean `docker-compose.yml` (no `.env` / external volume required) | Implemented, Docker build unverified on host | `docker-compose.yml`, `Dockerfile`, `.dockerignore` |
| Four-page PDF design document | Generated & verified | `docs/DESIGN_DOC.pdf` |
| Demo walkthrough (90s Level 1 + 3m full) | Documented | `docs/DEMO.md` |
| Live Groq / Hindsight / GCP credentials & Docker daemon | Unverified (unavailable on host) | Disclosed honestly in handoff & reports |

---

## Short Judge Q&A

**Q1: How do you guarantee the agent never modifies production systems?**
`READ_ONLY_RUNTIME = True` is hardcoded; no mutation, shell, arbitrary SQL, or deploy tools exist anywhere in `Investigator` or `readers/`. Legacy `/api/incidents/resolve` and `/api/seed` return HTTP `403` in submission mode. Even after a human approves a Level 2 package, `execution_enabled` stays `false`, `external_writes` stays `0`, and the UI displays `"Decision recorded. No changes applied."`

**Q2: How do you prove it isn't pattern-matching on scenario names or alert text?**
`b-01f4` and `b-02a9` send the **exact same alert string** (`"Regional shipment summary is late"`). Depending purely on retrieved `schema_contracts` vs `access_audit` evidence, the verdict diverges between `schema_contract` and `identity_permissions_connectivity`. Removing decisive evidence (`b-01f4-gap`) drops `root_cause` to `null`. Renaming every entity and shifting timezone offsets (`b-01f4-ren`) yields the identical root-cause class normalized to UTC.

**Q3: Why did duplicate error logs (`b-01f4-dup10`) drop confidence to `low` instead of rising to `high`?**
`Investigator` deduplicates records by canonical content digest (`is_duplicate_of`) and counts only unique `raw` source types toward corroboration. Ten copies of one log line equal 1 uncorroborated source type; `high` confidence requires direct authoritative evidence plus independent corroboration with no major unresolved conflict.

**Q4: How is prompt injection or secret leakage handled?**
Logs, commits, memory text, and signals are treated strictly as untrusted data, scanned for instruction-override phrases (`prompt_injection_flags`), redacted for tokens/keys/URL creds/emails/phones/SSNs/cards/`<script>` tags before storage, tracing, model prompts, UI, and exports. Outbound calls pass `assert_outbound_allowed()` enforcing host + method/path allowlists (including POST read APIs like `logging.googleapis.com/v2/entries:list`).

**Q5: What happens when a live integration (Groq, Hindsight, GCP) is absent?**
Nothing is fabricated and replay data is never silently substituted for live/connected modes. Groq falls back transparently to deterministic analysis (`total_tokens: 0` when uncalled, `null` on errored/unreported calls). Unconfigured GCP returns HTTP `503`. Hindsight is optional and recall-only (`HINDSIGHT_ENABLED=false` by default).

**Q6: How was prior code handled regarding hackathon eligibility?**
See `PROVENANCE.md` for full transparency: the repository had no `.git` history and archive timestamps of `2026-09-29`, so we inventoried reused vs newly built files and explicitly flagged eligibility for organizer clarification.
