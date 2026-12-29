# OnCall Memory

**Read-only adaptive incident investigation assistant** for Level 1 (single-signal diagnosis with verified citations) and Level 2 (frozen advisory proposal with authenticated human-only approval gate).

> **Safety Invariant:** `READ_ONLY_RUNTIME = true`, `advisory_only = true`, `execution_enabled = false`, `monitored_system_writes = 0` — before and after human approval. Legacy `/api/incidents/resolve` and `/api/seed` endpoints are disabled server-side (`HTTP 403`) in submission mode.

---

## Prerequisites

- **Option A (Local Python + Node):** Python `>=3.11` (verified on `3.14.6`), Node.js `>=20` (verified on `24.18.0`), npm `>=10`.
- **Option B (Docker Compose):** Docker Engine + Compose v2 (no `.env` file and no external volumes required).

---

## Quick Start (Keyless Replay — Clean Setup)

### Local (Windows PowerShell)

```powershell
# 1. Install backend deps
cd backend
python -m pip install -r requirements.txt

# 2. Build frontend (served by FastAPI at http://127.0.0.1:8000)
cd ..\frontend
npm ci
npm run build

# 3. Start OnCall Memory in safe read-only replay mode
cd ..\backend
$env:SUBMISSION_MODE = "true"
$env:ALLOW_REMOTE_LLM = "false"
$env:HINDSIGHT_ENABLED = "false"
$env:ENABLE_LOCAL_DEMO_REVIEWER = "true"   # optional: enables local token 'local-demo-reviewer-token' for Level 2 review demo
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open **`http://127.0.0.1:8000`**.

### Docker Compose (Clean Startup, Zero `.env` / Zero External Volumes)

```powershell
docker compose up --build
```

- Serves UI + API on `http://localhost:8000`.
- Mounts `./fixtures/replay` read-only at `/data/replay:ro`, physically separate from the managed writable `oncall-app-data` volume (`/app/data` SQLite + artifacts).
- `eval/` (held-out ground truth), `.env`, and tests are excluded via `.dockerignore`.
- Optional profiles:
  - Synthetic live producer: `docker compose --profile live-demo up --build`
  - Optional Hindsight recall-only service: `docker compose --profile hindsight up --build`

> **Verification note:** Docker CLI/daemon was not installed on the development host (`docker` unavailable); `docker-compose.yml` and `Dockerfile` are provided and reviewed statically, not built locally.

---

## Source Modes

1. **Replay (`replay`, keyless default):** Reads versioned read-only bundles from `REPLAY_ROOT` (`fixtures/replay/` by default). Supports JSON, JSONL, CSV, and plain-text logs. Rejects path traversal, symlink escapes, oversized files, and malformed payloads.
2. **Live demo (`live_demo`, synthetic loopback):** Reads from the standalone producer (`scripts/live_producer.py`) over allowlisted loopback HTTP GET. Never silently substitutes replay data.
   ```powershell
   python scripts/live_producer.py --port 8090
   ```
3. **Connected (`connected`, GCP Cloud Logging):** Read-only `POST https://logging.googleapis.com/v2/entries:list` scoped by `GCP_PROJECT_ID` and read-only bearer token `GCP_ACCESS_TOKEN` (minimum scope: `roles/logging.viewer`). Returns HTTP `503` if unconfigured; never substitutes replay data.

---

## Mapping a New Unseen Replay Bundle (Zero Code Edits)

Drop a folder under `fixtures/replay/<bundle-id>/` (or mount into `/data/replay/<bundle-id>:ro`) containing a `manifest.json`:

```json
{
  "manifest_version": "1.0",
  "bundle_id": "custom-01",
  "description": "Unseen synthetic incident bundle",
  "sources": {
    "metrics_and_baselines": { "path": "metrics.csv", "format": "csv", "available": true },
    "logs": { "path": "app.log", "format": "log", "available": true },
    "lineage": { "path": "lineage.json", "format": "json", "available": true },
    "schema_contracts": { "path": "schema.json", "format": "json", "available": false, "unavailable_reason": "Not exposed" }
  }
}
```

Optional field overrides per source: `entity_field`, `time_field`, `message_field`, `value_field`, `unit_field`, `window_field`.

---

## Level 2 Human-Only Review Flow

1. Select **`Level 2`** in the header and investigate a signal.
2. If evidence is sufficient, the run freezes at `AWAITING_HUMAN_APPROVAL` and creates an immutable `ApprovalPackage` with canonical SHA-256 `package_digest`. Weak/missing evidence produces `NEEDS_EVIDENCE` (approval disabled); benign alerts produce `NO_ACTION_FALSE_ALARM`.
3. Open the **`Review gate`** tab, enter the configured reviewer token (`DEMO_REVIEWER_TOKEN` or `local-demo-reviewer-token` when `ENABLE_LOCAL_DEMO_REVIEWER=true`), and record `APPROVE`, `REJECT` (reason required), or `SEND_BACK` (reason required; enables human-initiated revision 2 preserving revision 1).
4. Recording any decision outputs `"Decision recorded. No changes applied."` with `external_writes: 0`.

---

## Key API Endpoints

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Capabilities, modes, read-only flags, degraded deps (zero secrets) |
| `GET` | `/api/v1/bundles` | List discoverable read-only replay bundles |
| `GET` | `/api/v1/demo-examples` | Separated synthetic alert inputs (no answers/labels) |
| `POST` | `/api/v1/investigations` | Run Level 1 or Level 2 investigation from one signal |
| `GET` | `/api/v1/investigations/{id}` | Retrieve persisted investigation record |
| `GET` | `/api/v1/investigations/{id}/events` | Cursor-polled real `trace.jsonl` events (`?after_seq=0`) |
| `GET` | `/api/v1/investigations/{id}/events/stream` | SSE stream of real trace events |
| `GET` | `/api/v1/investigations/{id}/evidence/{eid}` | Exact sanitized evidence record (run-isolated) |
| `GET` | `/api/v1/investigations/{id}/export?format=json\|md\|html\|zip` | Sanitized download bundle + SHA-256 manifest |
| `GET` | `/api/v1/schemas/approval-package` | Generated JSON Schema for `ApprovalPackage` |
| `POST` | `/api/v1/packages/{id}/decisions` | Authenticated human-only review decision (`401`/`409`/`422`) |
| `POST` | `/api/v1/packages/{id}/revisions` | Human-initiated new revision after `SEND_BACK` |
| `POST` | `/api/incidents/resolve`, `/api/seed` | **Disabled (`HTTP 403`)** in submission mode |

---

## Test & Evaluation Commands

```powershell
# Backend pytest (all unit, API, security, generalization, adapter, export, review-gate tests)
cd backend
python -m pytest -v

# Held-out 19-bundle synthetic evaluation benchmark
cd ..
python eval/run_eval.py --write-docs

# Frontend lint, typecheck, build, Vitest
cd frontend
npm run lint
npm run build
npm test

# Playwright E2E + axe-core WCAG 2.2 AA (with backend running on 127.0.0.1:18000)
npx playwright test --project=chrome --project=msedge
```

---

## Key Documentation

- [PROVENANCE.md](PROVENANCE.md) — Starting archive inventory, reused vs new work, licenses, organizer clarification flag
- [docs/DESIGN_DOC.pdf](docs/DESIGN_DOC.pdf) — Four-page architecture, safety, evaluation & extension design document
- [docs/DEMO.md](docs/DEMO.md) — 90-second Level 1 + 3-minute full walkthrough & offline fallback
- [docs/EVALUATION_REPORT.md](docs/EVALUATION_REPORT.md) — Measured 19-bundle results, confusion matrix & denominators
- [docs/MODEL_AND_USAGE_DECLARATION.md](docs/MODEL_AND_USAGE_DECLARATION.md) — Exact versions, licenses, prompts, models, tokens & services
- [docs/SUBMISSION_CHECKLIST.md](docs/SUBMISSION_CHECKLIST.md) — Requirement mapping & Judge Q&A
- [docs/level1/README.md](docs/level1/README.md) — Independently runnable Level 1 checkpoint exports
- [docs/level2/](docs/level2/) — Sanitized Level 2 exports & integrity-manifest ZIPs
- [docs/schemas/approval_package.schema.json](docs/schemas/approval_package.schema.json) — Published ApprovalPackage JSON Schema

---

## Troubleshooting & Known Limitations

- **Connected mode returns `503`:** Set both `GCP_PROJECT_ID` and a read-only `GCP_ACCESS_TOKEN` (`roles/logging.viewer`). Replay is never substituted.
- **Reviewer button returns `401`:** Set `DEMO_REVIEWER_TOKEN` (or `ENABLE_LOCAL_DEMO_REVIEWER=true` for local demo only) and pass the same token in the UI.
- **Unverified external integrations in this workspace:** Live Groq API (`ALLOW_REMOTE_LLM=false`, no key), live Hindsight server (port `8888` closed), live GCP Cloud Logging (no creds), Docker daemon (CLI absent), Firefox/WebKit Playwright binaries.
