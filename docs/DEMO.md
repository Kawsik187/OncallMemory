# OnCall Memory — Live Demo Script

> All replay walkthroughs use **synthetic logistics data** (`fixtures/replay/`, seed `20261229`). Zero claim of access to FedEx production systems. No hidden-case knowledge is claimed.

## Offline Replay Fallback (Keyless, Zero External Dependencies)

If internet, Groq API, or GCP credentials are unavailable during judging, run locally without any `.env`:

```powershell
cd backend
$env:SUBMISSION_MODE = "true"
$env:ALLOW_REMOTE_LLM = "false"
$env:HINDSIGHT_ENABLED = "false"
$env:ENABLE_LOCAL_DEMO_REVIEWER = "true"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`. The header shows `Read-only`, `Replay (keyless)`, and `Deterministic`.

---

## 90-Second Level 1 Walkthrough

1. **0:00–0:15 — Empty Start & Read-Only Posture**
   - Point out empty alert input (no preset selected), `Read-only` badge, and zero `Seed`/`Resolve`/`Apply`/`Execute` buttons.
   - Explain: Level 1 takes **one alert signal**, reads evidence autonomously, tests rival theories, and stops after diagnosis.
2. **0:15–0:40 — First Alert (`b-01f4`)**
   - Click `Synthetic demo examples` → select `Regional shipment summary is late (b-01f4)` → click `Investigate (L1)`.
   - First viewport shows **`INCIDENT`**, **`SEV2`**, **`schema_contract`**, **`high`/`high`** confidence, `Writes: 0`.
   - Note `hyp-3 (infrastructure_change)` is **disproved** (`ev-021` unrelated deployment) and `hyp-2 (identity_permissions_connectivity)` is **disproved** (`ev-020` IAM allowed).
3. **0:40–1:00 — Trace Upstream & Open Exact Citation**
   - Click `Dependencies` tab: show `hub-ingest-job -> hub_manifest_v2 -> regional-summary-job -> regional_shipment_summary -> ops-sla-board` (downstream exposure).
   - Click `ev-015` button to open the slide-over **Citation inspector**: exact sanitized `schema_contracts.json#record:1` showing removed required field `hub_region_code`. Press `Escape` to close.
4. **1:00–1:30 — Same Alert, Different Evidence (`b-02a9`) & Abstention (`b-01f4-gap`)**
   - Select `b-02a9` (identical alert text `"Regional shipment summary is late"`): diagnosis switches to **`identity_permissions_connectivity`** backed by `access_audit`, proving conclusions follow retrieved evidence rather than alert keywords.
   - Optional 5-second bonus: pick `b-13u6` → **`INCONCLUSIVE`**, `root_cause = null`, explicit missing-source list.

---

## 3-Minute Full Level 1 + Level 2 Walkthrough

- **0:00–1:15:** Run the Level 1 walkthrough above (with toggle switched to **`Level 2`** for `b-01f4`).
- **1:15–2:00 — Frozen Level 2 Approval Package**
  - Click **`Review gate`** tab. Highlight `package_id`, `rev 1`, SHA-256 canonical `package_digest`, **`advisory_only: true`**, and **`execution_enabled: false`**.
  - Walk through: plain-language recommendation (never executable scripts/SQL), risks & mitigations, **Validation Plan** (*labeled Proposed Thresholds — NOT Yet Executed*), and **Rollback Plan** (*prior known-good reference, NOT Yet Executed*).
- **2:00–2:30 — Export Bundle & Integrity Manifest**
  - Click `JSON`, `MD`, `HTML`, and `ZIP` export links in the verdict header. Note the ZIP contains `report.json`, `report.md`, `report.html`, `trace.jsonl`, `usage.json`, `approval_package.schema.json`, and `manifest.json` SHA-256 hashes.
- **2:30–3:00 — Authenticated Human Review Gate (Zero External Writes)**
  - Show that anonymous clicks fail (`401`). Enter local demo reviewer token `local-demo-reviewer-token` (enabled only via `ENABLE_LOCAL_DEMO_REVIEWER=true`) and click **`Approve (advisory only)`**.
  - Point out: `"Decision recorded. No changes applied. (external writes: 0)"`. Status moves to `APPROVED_ADVISORY`. Refresh browser → decision remains persisted in local SQLite (`Persisted local runs`).
  - Point out safety: `/api/seed` and `/api/incidents/resolve` return HTTP `403` server-side in submission mode.
