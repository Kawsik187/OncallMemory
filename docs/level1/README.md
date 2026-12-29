# Level 1 Checkpoint — OnCall Memory

Verified standalone Level 1 (read-only diagnosis, zero recommendations) checkpoint produced from real runs on `2026-12-29`.

## Start Command (Level 1 Backend + Static UI)

Windows PowerShell:
```powershell
$env:SUBMISSION_MODE = "true"
$env:ALLOW_REMOTE_LLM = "false"
$env:HINDSIGHT_ENABLED = "false"
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Send a Level 1 investigation (`level: 1` ends at `DIAGNOSIS_COMPLETE`, `FALSE_ALARM`, or `INCONCLUSIVE` with no recommendation):
```powershell
$body = @{
  level = 1
  source_mode = "replay"
  source_set_id = "b-01f4"
  signal = @{
    alert_text = "Regional shipment summary is late"
    service = "regional-summary-job"
    resource = "regional_shipment_summary"
    metric = "completion_delay_minutes"
    value = 52
    unit = "minutes"
    threshold = 15
    event_time = "2026-12-29T03:00:00+00:00"
  }
} | ConvertTo-Json -Depth 5
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/investigations" -Method POST -ContentType "application/json" -Body $body
```

## Verified Checkpoint Exports in This Folder

| Bundle | Scenario | Output Directory | Key Verified Result |
| --- | --- | --- | --- |
| `b-01f4` | Supported incident | `docs/level1/b-01f4/` | `INCIDENT`, `SEV2`, `schema_contract`, `high`/`high` confidence, `ev-015` + `ev-018` cited, unrelated deploy `ev-021` disproved |
| `b-02a9` | Same alert, different cause | `docs/level1/b-02a9/` | `INCIDENT`, `SEV2`, `identity_permissions_connectivity`, `access_audit` cited |
| `b-11n0` | False alarm | `docs/level1/b-11n0/` | `FALSE_ALARM`, `NOT_APPLICABLE`, early branch exit |
| `b-13u6` | Uncertain / sparse telemetry | `docs/level1/b-13u6/` | `INCONCLUSIVE`, `UNKNOWN`, `root_cause = null` |
| `b-01f4-ren` | Renamed unseen bundle | `docs/level1/b-01f4-ren/` | `INCIDENT`, `schema_contract`, TZ-offset normalized to UTC |

Each directory contains: `report.json`, `report.md`, `trace.jsonl`, and `usage.json`.
Reproduce all checkpoint exports with:
```powershell
python eval/run_eval.py --write-docs
```
