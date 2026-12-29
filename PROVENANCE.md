# Provenance & Code Inventory — OnCall Memory

**Hackathon:** IITM FedEx SMART Center Hackathon  
**Audit Date:** 2026-12-29 (IST)  
**Repository State:** Supplied archive (`OncallMemory-main`), **no `.git` directory present** — original commit history, authorship dates, and root project license file were not included in the checkout.

> [!IMPORTANT]
> **Organizer Clarification Flag:** Because the starting checkout lacks `.git` history and predates the hackathon session (existing archive files carried timestamps of `2026-09-29`), eligibility of reused starter files **must be confirmed with the organizers**. If organizers prohibit reuse of the supplied base, only the newly built modules and standalone fixtures listed below may be isolated into a clean submission folder. Dates and authorship are never altered or misrepresented.

---

## 1. Starting Archive (Reused / Adapted Base)

| Path | Original Role | Action Taken in Hackathon Build | License / Notes |
|---|---|---|---|
| `backend/app/config.py` | Env config (hardcoded `BANK_ID`) | Adapted: env-driven config, read-only & budget controls, reviewer auth config | No root LICENSE in archive |
| `backend/app/models.py` | Legacy `IncidentInput` / `IncidentResolution` Pydantic models | Preserved for backward compatibility; extended validation & sanitization | No root LICENSE in archive |
| `backend/app/relevance.py` | Memory parsing & service matching | Adapted: recall-only relevance, Unicode/short tokens, score clamping | No root LICENSE in archive |
| `backend/app/hindsight_service.py` | Hindsight HTTP client (had retain/clear/create) | Hardened: **recall-only** in submission mode; `retain`/`clear_bank` disabled at runtime | No root LICENSE in archive |
| `backend/app/llm_service.py` | Groq client & scenario fallback | Adapted: secret redaction, prompt framing, quarantined canned fallbacks | No root LICENSE in archive |
| `backend/app/agent.py` | Legacy orchestrator | Evolved to delegate/coordinate alongside new `investigator.py` | No root LICENSE in archive |
| `backend/app/main.py` | FastAPI app serving API + `frontend/dist` | Adapted: `/api/v1/*` registered before static mount; `/resolve` & `/seed` disabled server-side (`403`) | No root LICENSE in archive |
| `backend/app/seed_data.py` | 12 synthetic seed incidents | Quarantined from runtime submission build (`POST /api/seed` disabled) | No root LICENSE in archive |
| `frontend/src/api.ts`, `types.ts`, `App.tsx`, `components/*` | React 19 + TS + Tailwind v4 UI | Redesigned with `unslop` matte graphite system; adapted for Level 1/2 empty-signal intake, live trace, citation drawer, and human-only approval gate | No root LICENSE in archive |
| `Dockerfile`, `docker-compose.yml`, `frontend/nginx.conf` | Containerization | Adapted: keyless clean startup (no external volume / `.env` required), read-only fixture mounts, optional profiles, non-root runner | No root LICENSE in archive |
| `README.md`, `SYSTEM_DOCUMENTATION.md`, `WORKFLOW_AND_TEST_CASES.md` | Original docs | `README.md` updated for Level 1/2 reproducible setup; legacy docs preserved | No root LICENSE in archive |
| `backend/tests/test_agent.py`, `test_relevance.py`, `test_scenarios.py` | Original tests (had destructive `clear_bank`) | Isolated to mock Hindsight bank `oncall-memory-test`; never touch live banks | No root LICENSE in archive |

## 2. Newly Built During This Session (2026-12-29)

- **Core backend investigation engine:**
  - `backend/app/security.py` — PII/secret redaction, nested sanitizer, run-scoped pseudonymization, traversal/symlink guard, outbound host/operation allowlist
  - `backend/app/v1_models.py` — strict Level 1 & Level 2 Pydantic schemas (`Signal`, `EvidenceRecord`, `TypedClaim`, `Hypothesis`, `CausalGraph`, `TimelineEvent`, `Diagnosis`, `ApprovalPackage`, `ReviewDecision*`)
  - `backend/app/db.py` — local SQLite store with schema migrations, WAL mode, atomic revision locking, startup interruption recovery
  - `backend/app/prompts.py` — versioned prompt templates (`1.0.0`)
  - `backend/app/readers/` — `base.py`, `replay.py` (versioned read-only bundle reader), `live_demo.py` (synthetic producer reader), `gcp_logging.py` (authorized GCP Cloud Logging `entries.list` read-only adapter)
  - `backend/app/citation_validator.py` — semantic + structural citation validator & anti-hallucination downgrader
  - `backend/app/graph_timeline.py` — directed typed causal graph with cycle detection & observed/inferred timeline builder
  - `backend/app/investigator.py` — bounded adaptive state machine (Level 1 diagnosis + Level 2 frozen advisory proposal)
  - `backend/app/exporter.py` — JSON, Markdown, print-friendly HTML, offline evidence appendix, `trace.jsonl`, `usage.json`, JSON Schema, and integrity-manifest ZIP exporter
  - `backend/app/review.py` — authenticated local human approval gate (atomic revision check, immutable audit log, zero external writes)
- **Live synthetic producer & fixtures:**
  - `scripts/live_producer.py` — separate local synthetic telemetry emitter
  - `fixtures/replay/*` — 18 opaque read-only synthetic evidence bundles covering all failure families, benign anomaly, recovered outage, ambiguous case, conflicting memory, cyclic graph, clock skew, unavailable source, prompt injection & secret canaries
  - `eval/ground_truth.json` & `eval/run_eval.py` — held-out labels **physically separated outside runtime mounts** + single evaluation CLI
- **Frontend Level 1 & Level 2 Console:**
  - Adapted `Header.tsx`, `IncidentInputForm.tsx`, `App.tsx`, `api.ts`, `types.ts`, plus new investigation views (`InvestigationView.tsx`, `CitationDrawer.tsx`, `DependencyGraph.tsx`, `ReviewPanel.tsx`, `TracePanel.tsx`)
- **Documentation, schemas, checkpoints & QA:**
  - `docs/schemas/approval_package.schema.json`, `docs/level1/*`, `docs/level2/*`, `docs/DEMO.md`, `docs/DESIGN_DOC.pdf` (4-page verified PDF), `docs/EVALUATION_REPORT.md`, `docs/MODEL_AND_USAGE_DECLARATION.md`, `docs/SUBMISSION_CHECKLIST.md`, `qa-reports/*`
- **Automated tests:**
  - `backend/tests/test_v1_*.py`, `backend/tests/test_generalization.py`, `backend/tests/test_security.py`, `frontend/tests/*`, `performance/load_tests/*`

## 3. Third-Party Open-Source Dependencies & Licenses

Detailed pinned versions and licenses are recorded in `docs/MODEL_AND_USAGE_DECLARATION.md`. Core stack licenses: React/Vite/Tailwind/TypeScript/Vitest (MIT), Lucide React (ISC), Playwright/FastAPI/Uvicorn/Pydantic/HTTPX (MIT/BSD-3-Clause), Groq SDK (Apache-2.0), ReportLab (BSD-3-Clause), PyMuPDF (AGPL-3.0, used only locally to verify PDF page count — not bundled in runtime container).

## 4. Open Questions for Organizers
1. Please confirm eligibility of reusing the supplied `OncallMemory-main` base repository (no `.git` history, archive timestamps `2026-09-29`).
2. Confirm whether external optional recall via Hindsight Cloud/Docker or Groq API keys will be permitted during live venue judging, or if replay-only offline judging applies.
3. Confirm final venue problem bundle format so only a new adapter/manifest mapping is needed.
