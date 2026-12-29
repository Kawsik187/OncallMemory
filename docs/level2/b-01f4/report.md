# OnCall Memory — Level 2 Report (run-e77e6367ef54)

- **State:** `DIAGNOSIS_COMPLETE`
- **Source mode:** `replay` (b-01f4)
- **Advisory only:** `true` | **Execution enabled:** `false` | **Monitored system writes:** `0`
- **Created (UTC):** `2026-12-29T05:03:27.946208+00:00` | **Stop reason:** `sufficient_corroborated_evidence`
- **Package ID:** `pkg-run-e77e6367ef54-1` (revision `1`)
- **Input digest:** `b3a60aee0d1136f49954477767c59f3aee81537ba15703c0fed8dd2be3bb01fd`
- **Evidence digest:** `a3e413af86f82d3fdbcd8337e205bbf11e1b9e71cc8e511e96bafd357cba0600`
- **Package digest:** `daec842cf3e1cdadf7e2f54e519d5326b987b3b9260b7f019e5cfa88cbb65cde`

## Verdict & Detection
- **Verdict:** `INCIDENT` | **Severity:** `SEV2` | **Domain:** `schema_contract`
- **Recovered before close:** `False` | **Detection confidence:** `high`
- **Explanation:** Confirmed sustained breach or failed execution(s) (1 breached metric record(s), 2 failed run(s)).

## Diagnosis
- **Root cause:** hub_manifest_v2 (schema_contracts): Schema contract v2.3 -&gt; v2.4 removed required field 'hub_region_code' and added 'region_id_v2' | action=contract_change | added_fields=['region_id_v2'] | removed_fields=['hub_region_code']
- **Cause confidence:** `high` — Direct authoritative evidence corroborated across 4 independent source types (data_quality, job_status, logs, schema_contracts) with no major unresolved conflict (duplicates excluded).
- **Where:** regional-summary-job | **When:** `2026-12-29T02:50:00+00:00`
- **Trigger:** hub_manifest_v2: Schema contract v2.3 -&gt; v2.4 removed required field 'hub_region_code' and added 'region_id_v2' | action=contract_change | added_fields=['region_id_v2'] | remove

### Causal Chain
1. Change: hub_manifest_v2 — Schema contract v2.3 -&gt; v2.4 removed required field 'hub_region_code' and added 'region_id_v2' | action=contract_change | added_fields=['reg
2. First failure: regional-summary-job — 2026-12-29T02:50:00+00:00 ERROR service=regional-summary-job SchemaMismatchError: missing required column 'hub_region_code' reading table hu
3. Predicted downstream exposure: ops-sla-board
4. Alert: Regional shipment summary is late

### Hypotheses & Alternatives
- **`hyp-1` (schema_contract, leading, score=26.5):** hub_manifest_v2 (schema_contracts): Schema contract v2.3 -&gt; v2.4 removed required field 'hub_region_code' and added 'region_id_v2' | action=contract_change | added_fields=['region_id_v2'] | removed_fields=['hub_region_code']
  - Support IDs: `ev-009, ev-010, ev-015, ev-016, ev-018, ev-019` | Counter IDs: `none`
- **`hyp-2` (identity_permissions_connectivity, disproved, score=0.0):** Ruled-out candidate: identity_permissions_connectivity (contradicted by direct current observations)
  - Support IDs: `none` | Counter IDs: `ev-020`
- **`hyp-3` (infrastructure_change, disproved, score=0.0):** Ruled-out candidate: infrastructure_change (contradicted by direct current observations)
  - Support IDs: `none` | Counter IDs: `ev-021`

## Timeline (UTC)
- `2026-12-29T01:30:00+00:00` [last_healthy, observed] **regional-summary-job**: Healthy baseline completion_delay_minutes=6.0 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0 (refs: `ev-001`)
- `2026-12-29T01:40:00+00:00` [last_healthy, observed] **regional-summary-job**: Healthy baseline completion_delay_minutes=6.2 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0 (refs: `ev-002`)
- `2026-12-29T01:50:00+00:00` [last_healthy, observed] **regional-summary-job**: Healthy baseline completion_delay_minutes=5.8 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0 (refs: `ev-003`)
- `2026-12-29T02:00:00+00:00` [last_healthy, observed] **regional-summary-job**: Healthy baseline completion_delay_minutes=6.1 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0 (refs: `ev-004`)
- `2026-12-29T02:10:00+00:00` [last_healthy, observed] **regional-summary-job**: Healthy baseline completion_delay_minutes=6.3 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0 (refs: `ev-005`)
- `2026-12-29T02:20:00+00:00` [last_healthy, observed] **regional-summary-job**: Healthy baseline completion_delay_minutes=5.9 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0 (refs: `ev-006`)
- `2026-12-29T02:30:00+00:00` [last_healthy, observed] **regional-summary-job**: Last healthy run succeeded (row_count=41200) | status=succeeded (refs: `ev-008`)
- `2026-12-29T02:35:00+00:00` [last_healthy, observed] **regional-summary-job**: 2026-12-29T02:35:00+00:00 INFO service=regional-summary-job Last healthy batch completed duration=6m (refs: `ev-017`)
- `2026-12-29T02:38:00+00:00` [change, observed] **hub_manifest_v2**: Schema contract v2.3 -&gt; v2.4 removed required field 'hub_region_code' and added 'region_id_v2' | action=contract_change | added_fields=['region_id_v2'] | removed_fields=['hub_region_code'] (refs: `ev-015`)
- `2026-12-29T02:40:00+00:00` [observation, observed] **hub_manifest_v2**: Schema drift detected: required column 'hub_region_code' absent in 100% of rows | status=warning (refs: `ev-016`)
- `2026-12-29T02:42:00+00:00` [change, observed] **portal-theme-svc**: Unrelated deployment dep-882 on portal-theme-svc (footer spacing); healthy control unaffected | deployment_id=dep-882 (refs: `ev-021`)
- `2026-12-29T02:48:00+00:00` [last_healthy, observed] **svc-regional-reader**: IAM read ALLOWED on hub_manifest_v2; zero permission denials | result=ALLOWED | permission=bigquery.tables.getData (refs: `ev-020`)
- `2026-12-29T02:50:00+00:00` [first_failure, tied] **regional-summary-job**: 2026-12-29T02:50:00+00:00 ERROR service=regional-summary-job SchemaMismatchError: missing required column 'hub_region_code' reading table hub_manifest_v2 (refs: `ev-018`)
- `2026-12-29T02:50:00+00:00` [propagation, tied] **regional-summary-job**: Run failed with exit code 1: schema mismatch during transform | status=failed (refs: `ev-009`)
- `2026-12-29T02:56:00+00:00` [propagation, tied] **regional-summary-job**: Retry 1 failed with missing required column | status=failed (refs: `ev-010`)
- `2026-12-29T02:56:00+00:00` [propagation, tied] **regional-summary-job**: 2026-12-29T02:56:00+00:00 ERROR service=regional-summary-job SchemaMismatchError: missing required column 'hub_region_code' reading table hub_manifest_v2 (refs: `ev-019`)
- `2026-12-29T03:00:00+00:00` [propagation, tied] **regional-summary-job**: Observed completion_delay_minutes=52.0 minutes (threshold=15.0 minutes, sustained 18m) | status=breached | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0 (refs: `ev-007`)
- `2026-12-29T03:00:00+00:00` [alert, tied] **regional-summary-job**: Alert received: Regional shipment summary is late (refs: `signal`)
- `unknown` [observation, inferred] **hub_manifest_v2**: hub-ingest-job produces table hub_manifest_v2 | from=hub-ingest-job | to=hub_manifest_v2 | relation=job_produces_table | ordering_basis=observed (refs: `ev-011`)
- `unknown` [observation, inferred] **regional-summary-job**: hub_manifest_v2 feeds regional-summary-job | from=hub_manifest_v2 | to=regional-summary-job | relation=dataset_feeds_job | ordering_basis=observed (refs: `ev-012`)
- `unknown` [observation, inferred] **regional_shipment_summary**: regional-summary-job produces regional_shipment_summary | from=regional-summary-job | to=regional_shipment_summary | relation=job_produces_table | ordering_basis=observed (refs: `ev-013`)
- `unknown` [observation, inferred] **ops-sla-board**: regional_shipment_summary feeds ops-sla-board | from=regional_shipment_summary | to=ops-sla-board | relation=dataset_feeds_job | ordering_basis=observed (refs: `ev-014`)

## Dependency Graph
- **Has cycle:** `False` | **Upstream triggers:** `hub_manifest_v2, hub-ingest-job` | **Downstream exposure:** `ops-sla-board`
- `hub-ingest-job` —[job_produces_table, observed]→ `hub_manifest_v2` (refs: `ev-011`)
- `hub_manifest_v2` —[dataset_feeds_job, observed]→ `regional-summary-job` (refs: `ev-012`)
- `regional-summary-job` —[job_produces_table, observed]→ `regional_shipment_summary` (refs: `ev-013`)
- `regional_shipment_summary` —[dataset_feeds_job, observed]→ `ops-sla-board` (refs: `ev-014`)

## Level 2 Advisory Proposal
- **Proposal kind:** `intervention` | **Reviewer role:** `oncall_lead` | **Reversible:** `yes`
- **Recommended intervention:** Coordinate with the upstream data producer to restore the missing required field or deploy a backward-compatible consumer schema mapping after peer review.
- **Why:** Addresses the confirmed contract mismatch between upstream producer output and downstream consumer column expectations.
- **Anticipated downtime:** None expected if executed as additive/backward-compatible change; brief rerun window otherwise

### Alternatives
- Restore prior producer contract version (preferred fast reversal)
- Add temporary backward-compatible alias/default mapping in consumer
- Defer and hold downstream SLA consumers until schema owner confirms

### Risks & Mitigations
- **Incomplete mitigation if secondary hidden dependency exists** (likelihood=low, consequence=medium) — Mitigation: Monitor validation window closely and verify control execution
- **Unintended regression during human change application** (likelihood=low, consequence=high) — Mitigation: Follow staged change control and prepare rollback before starting

### Validation Plan (Proposed Thresholds — NOT Yet Executed)
- completion_delay_minutes: baseline `52.0 minutes` → target `Return below 15.0 minutes` over `30 minutes post-change` (failure: Any repeat of the cited mechanism error or sustained threshold breach, owner: `service_owner`)
- Job / endpoint execution status: baseline `Failed recent execution(s)` → target `2 consecutive clean runs / 0 mechanism errors` over `Next 2 scheduled cycles` (failure: 1 failed run matching the original error signature, owner: `oncall_engineer`)

### Rollback Plan (NOT Yet Executed)
- **Reversible:** `yes` | **Previous known-good:** State prior to: Schema contract v2.3 -&gt; v2.4 removed required field 'hub_region_code' and added 'region_id_v2' | action=contract_change 
- Pause further rollout or dependent batch reruns
- Restore previous known-good contract, permission binding, or configuration through authorized human workflow
- Confirm rollback status across primary entity and control

### Human Review Status
- **Status:** `AWAITING_HUMAN_APPROVAL` | **Allowed decisions:** `APPROVE, REJECT, SEND_BACK`

## Evidence Appendix (Sanitized)
- **`ev-001`** `raw` `metrics_and_baselines` `bundle:b-01f4/metrics_and_baselines.csv#row:2` (regional-summary-job, `2026-12-29T01:30:00+00:00`): Healthy baseline completion_delay_minutes=6.0 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0
- **`ev-002`** `raw` `metrics_and_baselines` `bundle:b-01f4/metrics_and_baselines.csv#row:3` (regional-summary-job, `2026-12-29T01:40:00+00:00`): Healthy baseline completion_delay_minutes=6.2 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0
- **`ev-003`** `raw` `metrics_and_baselines` `bundle:b-01f4/metrics_and_baselines.csv#row:4` (regional-summary-job, `2026-12-29T01:50:00+00:00`): Healthy baseline completion_delay_minutes=5.8 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0
- **`ev-004`** `raw` `metrics_and_baselines` `bundle:b-01f4/metrics_and_baselines.csv#row:5` (regional-summary-job, `2026-12-29T02:00:00+00:00`): Healthy baseline completion_delay_minutes=6.1 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0
- **`ev-005`** `raw` `metrics_and_baselines` `bundle:b-01f4/metrics_and_baselines.csv#row:6` (regional-summary-job, `2026-12-29T02:10:00+00:00`): Healthy baseline completion_delay_minutes=6.3 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0
- **`ev-006`** `raw` `metrics_and_baselines` `bundle:b-01f4/metrics_and_baselines.csv#row:7` (regional-summary-job, `2026-12-29T02:20:00+00:00`): Healthy baseline completion_delay_minutes=5.9 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0
- **`ev-007`** `raw` `metrics_and_baselines` `bundle:b-01f4/metrics_and_baselines.csv#row:8` (regional-summary-job, `2026-12-29T03:00:00+00:00`): Observed completion_delay_minutes=52.0 minutes (threshold=15.0 minutes, sustained 18m) | status=breached | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0
- **`ev-008`** `raw` `job_status` `bundle:b-01f4/job_status.json#record:1` (regional-summary-job, `2026-12-29T02:30:00+00:00`): Last healthy run succeeded (row_count=41200) | status=succeeded
- **`ev-009`** `raw` `job_status` `bundle:b-01f4/job_status.json#record:2` (regional-summary-job, `2026-12-29T02:50:00+00:00`): Run failed with exit code 1: schema mismatch during transform | status=failed
- **`ev-010`** `raw` `job_status` `bundle:b-01f4/job_status.json#record:3` (regional-summary-job, `2026-12-29T02:56:00+00:00`): Retry 1 failed with missing required column | status=failed
- **`ev-011`** `raw` `lineage` `bundle:b-01f4/lineage.json#record:1` (hub_manifest_v2, `no-time`): hub-ingest-job produces table hub_manifest_v2 | from=hub-ingest-job | to=hub_manifest_v2 | relation=job_produces_table | ordering_basis=observed
- **`ev-012`** `raw` `lineage` `bundle:b-01f4/lineage.json#record:2` (regional-summary-job, `no-time`): hub_manifest_v2 feeds regional-summary-job | from=hub_manifest_v2 | to=regional-summary-job | relation=dataset_feeds_job | ordering_basis=observed
- **`ev-013`** `raw` `lineage` `bundle:b-01f4/lineage.json#record:3` (regional_shipment_summary, `no-time`): regional-summary-job produces regional_shipment_summary | from=regional-summary-job | to=regional_shipment_summary | relation=job_produces_table | ordering_basis=observed
- **`ev-014`** `raw` `lineage` `bundle:b-01f4/lineage.json#record:4` (ops-sla-board, `no-time`): regional_shipment_summary feeds ops-sla-board | from=regional_shipment_summary | to=ops-sla-board | relation=dataset_feeds_job | ordering_basis=observed
- **`ev-015`** `raw` `schema_contracts` `bundle:b-01f4/schema_contracts.json#record:1` (hub_manifest_v2, `2026-12-29T02:38:00+00:00`): Schema contract v2.3 -&gt; v2.4 removed required field 'hub_region_code' and added 'region_id_v2' | action=contract_change | added_fields=['region_id_v2'] | removed_fields=['hub_region_code']
- **`ev-016`** `raw` `data_quality` `bundle:b-01f4/data_quality.json#record:1` (hub_manifest_v2, `2026-12-29T02:40:00+00:00`): Schema drift detected: required column 'hub_region_code' absent in 100% of rows | status=warning
- **`ev-017`** `raw` `logs` `bundle:b-01f4/logs.log#line:1` (regional-summary-job, `2026-12-29T02:35:00+00:00`): 2026-12-29T02:35:00+00:00 INFO service=regional-summary-job Last healthy batch completed duration=6m
- **`ev-018`** `raw` `logs` `bundle:b-01f4/logs.log#line:2` (regional-summary-job, `2026-12-29T02:50:00+00:00`): 2026-12-29T02:50:00+00:00 ERROR service=regional-summary-job SchemaMismatchError: missing required column 'hub_region_code' reading table hub_manifest_v2
- **`ev-019`** `raw` `logs` `bundle:b-01f4/logs.log#line:3` (regional-summary-job, `2026-12-29T02:56:00+00:00`): 2026-12-29T02:56:00+00:00 ERROR service=regional-summary-job SchemaMismatchError: missing required column 'hub_region_code' reading table hub_manifest_v2
- **`ev-020`** `raw` `access_audit` `bundle:b-01f4/access_audit.json#record:1` (svc-regional-reader, `2026-12-29T02:48:00+00:00`): IAM read ALLOWED on hub_manifest_v2; zero permission denials | result=ALLOWED | permission=bigquery.tables.getData
- **`ev-021`** `raw` `deployments_config` `bundle:b-01f4/deployments_config.json#record:1` (portal-theme-svc, `2026-12-29T02:42:00+00:00`): Unrelated deployment dep-882 on portal-theme-svc (footer spacing); healthy control unaffected | deployment_id=dep-882
