# OnCall Memory — Level 1 Report (run-b1b1a3ff4a33)

- **State:** `DIAGNOSIS_COMPLETE`
- **Source mode:** `replay` (b-02a9)
- **Advisory only:** `true` | **Execution enabled:** `false` | **Monitored system writes:** `0`
- **Created (UTC):** `2026-12-29T05:03:28.012064+00:00` | **Stop reason:** `sufficient_corroborated_evidence`

## Verdict & Detection
- **Verdict:** `INCIDENT` | **Severity:** `SEV2` | **Domain:** `identity_permissions_connectivity`
- **Recovered before close:** `False` | **Detection confidence:** `high`
- **Explanation:** Confirmed sustained breach or failed execution(s) (1 breached metric record(s), 1 failed run(s)).

## Diagnosis
- **Root cause:** svc-regional-reader (access_audit): IAM binding revoked roles/bigquery.dataViewer for svc-regional-reader on hub_manifest_v2 | action=role_revoked | result=REVOKED | permission=roles/bigquery.dataViewer
- **Cause confidence:** `high` — Direct authoritative evidence corroborated across 3 independent source types (access_audit, job_status, logs) with no major unresolved conflict (duplicates excluded).
- **Where:** regional-summary-job | **When:** `2026-12-29T02:50:00+00:00`
- **Trigger:** svc-regional-reader: IAM binding revoked roles/bigquery.dataViewer for svc-regional-reader on hub_manifest_v2 | action=role_revoked | result=REVOKED | permission=roles/bigquery.data

### Causal Chain
1. Change: svc-regional-reader — IAM binding revoked roles/bigquery.dataViewer for svc-regional-reader on hub_manifest_v2 | action=role_revoked | result=REVOKED | permission
2. First failure: svc-regional-reader — ACCESS DENIED (403 PERMISSION_DENIED) for svc-regional-reader reading hub_manifest_v2 | action=read_attempt | result=PERMISSION_DENIED | per
3. Alert: Regional shipment summary is late

### Hypotheses & Alternatives
- **`hyp-1` (identity_permissions_connectivity, leading, score=19.5):** svc-regional-reader (access_audit): IAM binding revoked roles/bigquery.dataViewer for svc-regional-reader on hub_manifest_v2 | action=role_revoked | result=REVOKED | permission=roles/bigquery.dataViewer
  - Support IDs: `ev-009, ev-013, ev-014, ev-015` | Counter IDs: `none`
- **`hyp-2` (schema_contract, disproved, score=0.0):** Ruled-out candidate: schema_contract (contradicted by direct current observations)
  - Support IDs: `none` | Counter IDs: `ev-016`
- **`hyp-3` (infrastructure_change, disproved, score=0.0):** Ruled-out candidate: infrastructure_change (contradicted by direct current observations)
  - Support IDs: `none` | Counter IDs: `ev-017`

## Timeline (UTC)
- `2026-12-29T01:30:00+00:00` [last_healthy, observed] **regional-summary-job**: Healthy baseline completion_delay_minutes=6.0 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0 (refs: `ev-001`)
- `2026-12-29T01:40:00+00:00` [last_healthy, observed] **regional-summary-job**: Healthy baseline completion_delay_minutes=6.2 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0 (refs: `ev-002`)
- `2026-12-29T01:50:00+00:00` [last_healthy, observed] **regional-summary-job**: Healthy baseline completion_delay_minutes=5.8 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0 (refs: `ev-003`)
- `2026-12-29T02:00:00+00:00` [observation, tied] **hub_manifest_v2**: Schema contract v2.3 unchanged; zero field removals or renames | action=unchanged (refs: `ev-016`)
- `2026-12-29T02:00:00+00:00` [last_healthy, tied] **regional-summary-job**: Healthy baseline completion_delay_minutes=6.1 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0 (refs: `ev-004`)
- `2026-12-29T02:10:00+00:00` [last_healthy, observed] **regional-summary-job**: Healthy baseline completion_delay_minutes=6.3 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0 (refs: `ev-005`)
- `2026-12-29T02:20:00+00:00` [last_healthy, observed] **regional-summary-job**: Healthy baseline completion_delay_minutes=5.9 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0 (refs: `ev-006`)
- `2026-12-29T02:30:00+00:00` [last_healthy, observed] **regional-summary-job**: Last healthy run succeeded | status=succeeded (refs: `ev-008`)
- `2026-12-29T02:44:00+00:00` [change, observed] **svc-regional-reader**: IAM binding revoked roles/bigquery.dataViewer for svc-regional-reader on hub_manifest_v2 | action=role_revoked | result=REVOKED | permission=roles/bigquery.dataViewer (refs: `ev-013`)
- `2026-12-29T02:46:00+00:00` [change, observed] **portal-theme-svc**: Unrelated deployment dep-883 on portal-theme-svc; unrelated to regional-summary-job | deployment_id=dep-883 (refs: `ev-017`)
- `2026-12-29T02:50:00+00:00` [first_failure, tied] **svc-regional-reader**: ACCESS DENIED (403 PERMISSION_DENIED) for svc-regional-reader reading hub_manifest_v2 | action=read_attempt | result=PERMISSION_DENIED | permission=bigquery.tables.getData (refs: `ev-014`)
- `2026-12-29T02:50:00+00:00` [propagation, tied] **regional-summary-job**: HTTP 403 PERMISSION_DENIED: Access Denied reading table hub_manifest_v2 with principal svc-regional-reader | status=ERROR (refs: `ev-015`)
- `2026-12-29T02:50:00+00:00` [propagation, tied] **regional-summary-job**: Run failed: authorization denied reading upstream dataset | status=failed (refs: `ev-009`)
- `2026-12-29T03:00:00+00:00` [propagation, tied] **regional-summary-job**: Observed completion_delay_minutes=49.0 minutes (threshold=15.0 minutes, sustained 18m) | status=breached | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0 (refs: `ev-007`)
- `2026-12-29T03:00:00+00:00` [alert, tied] **regional-summary-job**: Alert received: Regional shipment summary is late (refs: `signal`)
- `unknown` [observation, inferred] **regional-summary-job**: hub_manifest_v2 feeds regional-summary-job | from=hub_manifest_v2 | to=regional-summary-job | relation=dataset_feeds_job | ordering_basis=observed (refs: `ev-010`)
- `unknown` [observation, inferred] **regional_shipment_summary**: regional-summary-job produces regional_shipment_summary | from=regional-summary-job | to=regional_shipment_summary | relation=job_produces_table | ordering_basis=observed (refs: `ev-011`)
- `unknown` [observation, inferred] **hub_manifest_v2**: svc-regional-reader reads hub_manifest_v2 | from=svc-regional-reader | to=hub_manifest_v2 | relation=identity_reads_dataset | ordering_basis=observed (refs: `ev-012`)

## Dependency Graph
- **Has cycle:** `False` | **Upstream triggers:** `hub_manifest_v2, svc-regional-reader` | **Downstream exposure:** `none`
- `hub_manifest_v2` —[dataset_feeds_job, observed]→ `regional-summary-job` (refs: `ev-010`)
- `regional-summary-job` —[job_produces_table, observed]→ `regional_shipment_summary` (refs: `ev-011`)
- `svc-regional-reader` —[identity_reads_dataset, observed]→ `hub_manifest_v2` (refs: `ev-012`)

## Evidence Appendix (Sanitized)
- **`ev-001`** `raw` `metrics_and_baselines` `bundle:b-02a9/metrics_and_baselines.csv#row:2` (regional-summary-job, `2026-12-29T01:30:00+00:00`): Healthy baseline completion_delay_minutes=6.0 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0
- **`ev-002`** `raw` `metrics_and_baselines` `bundle:b-02a9/metrics_and_baselines.csv#row:3` (regional-summary-job, `2026-12-29T01:40:00+00:00`): Healthy baseline completion_delay_minutes=6.2 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0
- **`ev-003`** `raw` `metrics_and_baselines` `bundle:b-02a9/metrics_and_baselines.csv#row:4` (regional-summary-job, `2026-12-29T01:50:00+00:00`): Healthy baseline completion_delay_minutes=5.8 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0
- **`ev-004`** `raw` `metrics_and_baselines` `bundle:b-02a9/metrics_and_baselines.csv#row:5` (regional-summary-job, `2026-12-29T02:00:00+00:00`): Healthy baseline completion_delay_minutes=6.1 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0
- **`ev-005`** `raw` `metrics_and_baselines` `bundle:b-02a9/metrics_and_baselines.csv#row:6` (regional-summary-job, `2026-12-29T02:10:00+00:00`): Healthy baseline completion_delay_minutes=6.3 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0
- **`ev-006`** `raw` `metrics_and_baselines` `bundle:b-02a9/metrics_and_baselines.csv#row:7` (regional-summary-job, `2026-12-29T02:20:00+00:00`): Healthy baseline completion_delay_minutes=5.9 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0
- **`ev-007`** `raw` `metrics_and_baselines` `bundle:b-02a9/metrics_and_baselines.csv#row:8` (regional-summary-job, `2026-12-29T03:00:00+00:00`): Observed completion_delay_minutes=49.0 minutes (threshold=15.0 minutes, sustained 18m) | status=breached | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0
- **`ev-008`** `raw` `job_status` `bundle:b-02a9/job_status.json#record:1` (regional-summary-job, `2026-12-29T02:30:00+00:00`): Last healthy run succeeded | status=succeeded
- **`ev-009`** `raw` `job_status` `bundle:b-02a9/job_status.json#record:2` (regional-summary-job, `2026-12-29T02:50:00+00:00`): Run failed: authorization denied reading upstream dataset | status=failed
- **`ev-010`** `raw` `lineage` `bundle:b-02a9/lineage.json#record:1` (regional-summary-job, `no-time`): hub_manifest_v2 feeds regional-summary-job | from=hub_manifest_v2 | to=regional-summary-job | relation=dataset_feeds_job | ordering_basis=observed
- **`ev-011`** `raw` `lineage` `bundle:b-02a9/lineage.json#record:2` (regional_shipment_summary, `no-time`): regional-summary-job produces regional_shipment_summary | from=regional-summary-job | to=regional_shipment_summary | relation=job_produces_table | ordering_basis=observed
- **`ev-012`** `raw` `lineage` `bundle:b-02a9/lineage.json#record:3` (hub_manifest_v2, `no-time`): svc-regional-reader reads hub_manifest_v2 | from=svc-regional-reader | to=hub_manifest_v2 | relation=identity_reads_dataset | ordering_basis=observed
- **`ev-013`** `raw` `access_audit` `bundle:b-02a9/access_audit.json#record:1` (svc-regional-reader, `2026-12-29T02:44:00+00:00`): IAM binding revoked roles/bigquery.dataViewer for svc-regional-reader on hub_manifest_v2 | action=role_revoked | result=REVOKED | permission=roles/bigquery.dataViewer
- **`ev-014`** `raw` `access_audit` `bundle:b-02a9/access_audit.json#record:2` (svc-regional-reader, `2026-12-29T02:50:00+00:00`): ACCESS DENIED (403 PERMISSION_DENIED) for svc-regional-reader reading hub_manifest_v2 | action=read_attempt | result=PERMISSION_DENIED | permission=bigquery.tables.getData
- **`ev-015`** `raw` `logs` `bundle:b-02a9/logs.jsonl#line:1` (regional-summary-job, `2026-12-29T02:50:00+00:00`): HTTP 403 PERMISSION_DENIED: Access Denied reading table hub_manifest_v2 with principal svc-regional-reader | status=ERROR
- **`ev-016`** `raw` `schema_contracts` `bundle:b-02a9/schema_contracts.json#record:1` (hub_manifest_v2, `2026-12-29T02:00:00+00:00`): Schema contract v2.3 unchanged; zero field removals or renames | action=unchanged
- **`ev-017`** `raw` `deployments_config` `bundle:b-02a9/deployments_config.json#record:1` (portal-theme-svc, `2026-12-29T02:46:00+00:00`): Unrelated deployment dep-883 on portal-theme-svc; unrelated to regional-summary-job | deployment_id=dep-883
