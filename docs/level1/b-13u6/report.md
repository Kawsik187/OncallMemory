# OnCall Memory — Level 1 Report (run-48c4bbe4b71d)

- **State:** `INCONCLUSIVE`
- **Source mode:** `replay` (b-13u6)
- **Advisory only:** `true` | **Execution enabled:** `false` | **Monitored system writes:** `0`
- **Created (UTC):** `2026-12-29T05:03:28.167181+00:00` | **Stop reason:** `no_useful_new_reads`

## Verdict & Detection
- **Verdict:** `INCONCLUSIVE` | **Severity:** `UNKNOWN` | **Domain:** `unknown`
- **Recovered before close:** `False` | **Detection confidence:** `unknown`
- **Explanation:** Sparse or missing telemetry/baseline window; a missing source never proves health.

## Diagnosis
- **Root cause:** _null (insufficient direct evidence)_
- **Cause confidence:** `unknown` — No direct mechanism evidence retrieved; root_cause intentionally left null to prevent speculation.
- **Where:** opaque-svc-z | **When:** `2026-12-29T03:00:00+00:00`

### Causal Chain
1. Alert: Intermittent slowness reported on opaque-svc-z

### Hypotheses & Alternatives
- **`hyp-1` (unknown, inconclusive, score=0.0):** Undetermined root cause — insufficient differentiating evidence retrieved
  - Support IDs: `none` | Counter IDs: `none`

### Missing Evidence & Gaps
- Source 'schema_contracts' was unavailable for entity 'opaque-svc-z' in window around 2026-12-29T03:00:00+00:00.
- Source 'access_audit' was unavailable for entity 'opaque-svc-z' in window around 2026-12-29T03:00:00+00:00.
- Source 'logs' was unavailable for entity 'opaque-svc-z' in window around 2026-12-29T03:00:00+00:00.
- Source 'deployments_config' was unavailable for entity 'opaque-svc-z' in window around 2026-12-29T03:00:00+00:00.
- Additional direct records from 'job_status' covering pre-failure and failure windows.
- Additional direct records from 'lineage' covering pre-failure and failure windows.

## Timeline (UTC)
- `2026-12-29T02:50:00+00:00` [observation, observed] **opaque-svc-z**: Single sparse sample 800ms; missing baseline window | status=unknown | threshold=1000.0 (refs: `ev-001`)
- `2026-12-29T03:00:00+00:00` [alert, observed] **opaque-svc-z**: Alert received: Intermittent slowness reported on opaque-svc-z (refs: `signal`)

## Dependency Graph
- **Has cycle:** `False` | **Upstream triggers:** `none` | **Downstream exposure:** `none`

## Evidence Appendix (Sanitized)
- **`ev-001`** `raw` `metrics_and_baselines` `bundle:b-13u6/metrics_and_baselines.csv#row:2` (opaque-svc-z, `2026-12-29T02:50:00+00:00`): Single sparse sample 800ms; missing baseline window | status=unknown | threshold=1000.0
