# OnCall Memory — Level 1 Report (run-7a3e5831ab0f)

- **State:** `DIAGNOSIS_COMPLETE`
- **Source mode:** `replay` (b-01f4-ren)
- **Advisory only:** `true` | **Execution enabled:** `false` | **Monitored system writes:** `0`
- **Created (UTC):** `2026-12-29T05:03:28.045356+00:00` | **Stop reason:** `sufficient_corroborated_evidence`

## Verdict & Detection
- **Verdict:** `INCIDENT` | **Severity:** `SEV2` | **Domain:** `schema_contract`
- **Recovered before close:** `False` | **Detection confidence:** `high`
- **Explanation:** Confirmed sustained breach or failed execution(s) (1 breached metric record(s), 1 failed run(s)).

## Diagnosis
- **Root cause:** tbl_omega_77 (schema_contracts): Contract v4.0 -&gt; v4.1 removed required field 'zone_tag_alpha' | action=contract_change | added_fields=['zone_ref_new'] | removed_fields=['zone_tag_alpha']
- **Cause confidence:** `high` — Direct authoritative evidence corroborated across 3 independent source types (job_status, logs, schema_contracts) with no major unresolved conflict (duplicates excluded).
- **Where:** proc_zeta_42 | **When:** `2026-12-29T02:50:00+00:00`
- **Trigger:** tbl_omega_77: Contract v4.0 -&gt; v4.1 removed required field 'zone_tag_alpha' | action=contract_change | added_fields=['zone_ref_new'] | removed_fields=['zone_tag_alpha']

### Causal Chain
1. Change: tbl_omega_77 — Contract v4.0 -&gt; v4.1 removed required field 'zone_tag_alpha' | action=contract_change | added_fields=['zone_ref_new'] | removed_fields=['zo
2. First failure: proc_zeta_42 — 2026-12-28T22:50:00-04:00 ERROR service=proc_zeta_42 SchemaMismatchError: missing required column 'zone_tag_alpha' reading tbl_omega_77
3. Alert: rpt_delta_19 output delayed

### Hypotheses & Alternatives
- **`hyp-1` (schema_contract, leading, score=14.0):** tbl_omega_77 (schema_contracts): Contract v4.0 -&gt; v4.1 removed required field 'zone_tag_alpha' | action=contract_change | added_fields=['zone_ref_new'] | removed_fields=['zone_tag_alpha']
  - Support IDs: `ev-009, ev-012, ev-014` | Counter IDs: `none`
- **`hyp-2` (identity_permissions_connectivity, disproved, score=0.0):** Ruled-out candidate: identity_permissions_connectivity (contradicted by direct current observations)
  - Support IDs: `none` | Counter IDs: `ev-015`

## Timeline (UTC)
- `2026-12-29T01:30:00+00:00` [last_healthy, observed] **proc_zeta_42**: Healthy baseline lag_mins=6.0 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0 (refs: `ev-001`)
- `2026-12-29T01:40:00+00:00` [last_healthy, observed] **proc_zeta_42**: Healthy baseline lag_mins=6.2 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0 (refs: `ev-002`)
- `2026-12-29T01:50:00+00:00` [last_healthy, observed] **proc_zeta_42**: Healthy baseline lag_mins=5.8 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0 (refs: `ev-003`)
- `2026-12-29T02:00:00+00:00` [last_healthy, observed] **proc_zeta_42**: Healthy baseline lag_mins=6.1 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0 (refs: `ev-004`)
- `2026-12-29T02:10:00+00:00` [last_healthy, observed] **proc_zeta_42**: Healthy baseline lag_mins=6.3 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0 (refs: `ev-005`)
- `2026-12-29T02:20:00+00:00` [last_healthy, observed] **proc_zeta_42**: Healthy baseline lag_mins=5.9 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0 (refs: `ev-006`)
- `2026-12-29T02:30:00+00:00` [last_healthy, observed] **proc_zeta_42**: Last healthy execution ok | status=succeeded (refs: `ev-008`)
- `2026-12-29T02:38:00+00:00` [change, observed] **tbl_omega_77**: Contract v4.0 -&gt; v4.1 removed required field 'zone_tag_alpha' | action=contract_change | added_fields=['zone_ref_new'] | removed_fields=['zone_tag_alpha'] (refs: `ev-012`)
- `2026-12-29T02:40:00+00:00` [observation, observed] **tbl_omega_77**: Drift: column 'zone_tag_alpha' missing in payload | status=warning (refs: `ev-013`)
- `2026-12-29T02:48:00+00:00` [last_healthy, observed] **sa-kappa-91**: Read ALLOWED on tbl_omega_77 | result=ALLOWED (refs: `ev-015`)
- `2026-12-29T02:50:00+00:00` [first_failure, tied] **proc_zeta_42**: 2026-12-28T22:50:00-04:00 ERROR service=proc_zeta_42 SchemaMismatchError: missing required column 'zone_tag_alpha' reading tbl_omega_77 (refs: `ev-014`)
- `2026-12-29T02:50:00+00:00` [propagation, tied] **proc_zeta_42**: Execution failed: schema mismatch | status=failed (refs: `ev-009`)
- `2026-12-29T03:00:00+00:00` [propagation, tied] **proc_zeta_42**: Observed lag_mins=55.0 minutes (threshold=15.0 minutes, sustained 18m) | status=breached | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0 (refs: `ev-007`)
- `2026-12-29T03:00:00+00:00` [alert, tied] **proc_zeta_42**: Alert received: rpt_delta_19 output delayed (refs: `signal`)
- `unknown` [observation, inferred] **rpt_delta_19**: proc_zeta_42 produces rpt_delta_19 | from=proc_zeta_42 | to=rpt_delta_19 | relation=job_produces_table | ordering_basis=observed (refs: `ev-010`)
- `unknown` [observation, inferred] **proc_zeta_42**: tbl_omega_77 feeds proc_zeta_42 | from=tbl_omega_77 | to=proc_zeta_42 | relation=dataset_feeds_job | ordering_basis=observed (refs: `ev-011`)

## Dependency Graph
- **Has cycle:** `False` | **Upstream triggers:** `tbl_omega_77` | **Downstream exposure:** `none`
- `proc_zeta_42` —[job_produces_table, observed]→ `rpt_delta_19` (refs: `ev-010`)
- `tbl_omega_77` —[dataset_feeds_job, observed]→ `proc_zeta_42` (refs: `ev-011`)

## Evidence Appendix (Sanitized)
- **`ev-001`** `raw` `metrics_and_baselines` `bundle:b-01f4-ren/metrics_and_baselines.csv#row:2` (proc_zeta_42, `2026-12-29T01:30:00+00:00`): Healthy baseline lag_mins=6.0 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0
- **`ev-002`** `raw` `metrics_and_baselines` `bundle:b-01f4-ren/metrics_and_baselines.csv#row:3` (proc_zeta_42, `2026-12-29T01:40:00+00:00`): Healthy baseline lag_mins=6.2 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0
- **`ev-003`** `raw` `metrics_and_baselines` `bundle:b-01f4-ren/metrics_and_baselines.csv#row:4` (proc_zeta_42, `2026-12-29T01:50:00+00:00`): Healthy baseline lag_mins=5.8 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0
- **`ev-004`** `raw` `metrics_and_baselines` `bundle:b-01f4-ren/metrics_and_baselines.csv#row:5` (proc_zeta_42, `2026-12-29T02:00:00+00:00`): Healthy baseline lag_mins=6.1 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0
- **`ev-005`** `raw` `metrics_and_baselines` `bundle:b-01f4-ren/metrics_and_baselines.csv#row:6` (proc_zeta_42, `2026-12-29T02:10:00+00:00`): Healthy baseline lag_mins=6.3 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0
- **`ev-006`** `raw` `metrics_and_baselines` `bundle:b-01f4-ren/metrics_and_baselines.csv#row:7` (proc_zeta_42, `2026-12-29T02:20:00+00:00`): Healthy baseline lag_mins=5.9 minutes (threshold=15.0 minutes, samples=24) | status=healthy | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0
- **`ev-007`** `raw` `metrics_and_baselines` `bundle:b-01f4-ren/metrics_and_baselines.csv#row:8` (proc_zeta_42, `2026-12-29T03:00:00+00:00`): Observed lag_mins=55.0 minutes (threshold=15.0 minutes, sustained 18m) | status=breached | baseline_mean=6.05 | baseline_std=0.25 | threshold=15.0
- **`ev-008`** `raw` `job_status` `bundle:b-01f4-ren/job_status.json#record:1` (proc_zeta_42, `2026-12-29T07:30:00+05:00`): Last healthy execution ok | status=succeeded
- **`ev-009`** `raw` `job_status` `bundle:b-01f4-ren/job_status.json#record:2` (proc_zeta_42, `2026-12-28T22:50:00-04:00`): Execution failed: schema mismatch | status=failed
- **`ev-010`** `raw` `lineage` `bundle:b-01f4-ren/lineage.json#record:1` (rpt_delta_19, `no-time`): proc_zeta_42 produces rpt_delta_19 | from=proc_zeta_42 | to=rpt_delta_19 | relation=job_produces_table | ordering_basis=observed
- **`ev-011`** `raw` `lineage` `bundle:b-01f4-ren/lineage.json#record:2` (proc_zeta_42, `no-time`): tbl_omega_77 feeds proc_zeta_42 | from=tbl_omega_77 | to=proc_zeta_42 | relation=dataset_feeds_job | ordering_basis=observed
- **`ev-012`** `raw` `schema_contracts` `bundle:b-01f4-ren/schema_contracts.json#record:1` (tbl_omega_77, `2026-12-29T07:38:00+05:00`): Contract v4.0 -&gt; v4.1 removed required field 'zone_tag_alpha' | action=contract_change | added_fields=['zone_ref_new'] | removed_fields=['zone_tag_alpha']
- **`ev-013`** `raw` `data_quality` `bundle:b-01f4-ren/data_quality.json#record:1` (tbl_omega_77, `2026-12-29T07:40:00+05:00`): Drift: column 'zone_tag_alpha' missing in payload | status=warning
- **`ev-014`** `raw` `logs` `bundle:b-01f4-ren/logs.log#line:1` (proc_zeta_42, `2026-12-28T22:50:00-04:00`): 2026-12-28T22:50:00-04:00 ERROR service=proc_zeta_42 SchemaMismatchError: missing required column 'zone_tag_alpha' reading tbl_omega_77
- **`ev-015`** `raw` `access_audit` `bundle:b-01f4-ren/access_audit.json#record:1` (sa-kappa-91, `2026-12-28T22:48:00-04:00`): Read ALLOWED on tbl_omega_77 | result=ALLOWED
