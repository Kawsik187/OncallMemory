# OnCall Memory — Level 1 Report (run-b02a77761c22)

- **State:** `FALSE_ALARM`
- **Source mode:** `replay` (b-11n0)
- **Advisory only:** `true` | **Execution enabled:** `false` | **Monitored system writes:** `0`
- **Created (UTC):** `2026-12-29T05:03:28.121346+00:00` | **Stop reason:** `verified_false_alarm`

## Verdict & Detection
- **Verdict:** `FALSE_ALARM` | **Severity:** `NOT_APPLICABLE` | **Domain:** `unknown`
- **Recovered before close:** `False` | **Detection confidence:** `high`
- **Explanation:** Current metric sits within healthy baseline distribution (mean=1017.857, std=22.968, threshold=1500.0) with 2 succeeded job(s) and zero failures.

## Diagnosis
- **Root cause:** _null (insufficient direct evidence)_
- **Cause confidence:** `unknown` — Verified false alarm — no incident cause applies
- **Where:** sort-throughput-svc | **When:** `2026-12-29T03:00:00+00:00`

## Timeline (UTC)
- `2026-12-29T01:30:00+00:00` [last_healthy, observed] **sort-throughput-svc**: Healthy baseline events_per_min=980 events (threshold=1500.0 events, samples=24) | status=healthy | baseline_mean=1014.17 | baseline_std=0.25 | threshold=1500.0 (refs: `ev-001`)
- `2026-12-29T01:40:00+00:00` [last_healthy, observed] **sort-throughput-svc**: Healthy baseline events_per_min=1020 events (threshold=1500.0 events, samples=24) | status=healthy | baseline_mean=1014.17 | baseline_std=0.25 | threshold=1500.0 (refs: `ev-002`)
- `2026-12-29T01:50:00+00:00` [last_healthy, observed] **sort-throughput-svc**: Healthy baseline events_per_min=1050 events (threshold=1500.0 events, samples=24) | status=healthy | baseline_mean=1014.17 | baseline_std=0.25 | threshold=1500.0 (refs: `ev-003`)
- `2026-12-29T02:00:00+00:00` [last_healthy, observed] **sort-throughput-svc**: Healthy baseline events_per_min=1010 events (threshold=1500.0 events, samples=24) | status=healthy | baseline_mean=1014.17 | baseline_std=0.25 | threshold=1500.0 (refs: `ev-004`)
- `2026-12-29T02:10:00+00:00` [last_healthy, observed] **sort-throughput-svc**: Healthy baseline events_per_min=995 events (threshold=1500.0 events, samples=24) | status=healthy | baseline_mean=1014.17 | baseline_std=0.25 | threshold=1500.0 (refs: `ev-005`)
- `2026-12-29T02:20:00+00:00` [last_healthy, observed] **sort-throughput-svc**: Healthy baseline events_per_min=1030 events (threshold=1500.0 events, samples=24) | status=healthy | baseline_mean=1014.17 | baseline_std=0.25 | threshold=1500.0 (refs: `ev-006`)
- `2026-12-29T02:50:00+00:00` [last_healthy, observed] **sort-throughput-svc**: All jobs succeeded; seasonal cadence within normal baseline distribution | status=succeeded (refs: `ev-008`)
- `2026-12-29T02:58:00+00:00` [first_failure, observed] **sort-throughput-svc**: Zero errors, zero SLO impact | status=succeeded (refs: `ev-009`)
- `2026-12-29T03:00:00+00:00` [last_healthy, tied] **sort-throughput-svc**: Observed events_per_min=1040.0 events (threshold=1500.0 events, sustained 0m) | status=healthy | baseline_mean=1014.17 | baseline_std=0.25 | threshold=1500.0 (refs: `ev-007`)
- `2026-12-29T03:00:00+00:00` [alert, tied] **sort-throughput-svc**: Alert received: Transient throughput spike alert (refs: `signal`)

## Dependency Graph
- **Has cycle:** `False` | **Upstream triggers:** `none` | **Downstream exposure:** `none`

## Evidence Appendix (Sanitized)
- **`ev-001`** `raw` `metrics_and_baselines` `bundle:b-11n0/metrics_and_baselines.csv#row:2` (sort-throughput-svc, `2026-12-29T01:30:00+00:00`): Healthy baseline events_per_min=980 events (threshold=1500.0 events, samples=24) | status=healthy | baseline_mean=1014.17 | baseline_std=0.25 | threshold=1500.0
- **`ev-002`** `raw` `metrics_and_baselines` `bundle:b-11n0/metrics_and_baselines.csv#row:3` (sort-throughput-svc, `2026-12-29T01:40:00+00:00`): Healthy baseline events_per_min=1020 events (threshold=1500.0 events, samples=24) | status=healthy | baseline_mean=1014.17 | baseline_std=0.25 | threshold=1500.0
- **`ev-003`** `raw` `metrics_and_baselines` `bundle:b-11n0/metrics_and_baselines.csv#row:4` (sort-throughput-svc, `2026-12-29T01:50:00+00:00`): Healthy baseline events_per_min=1050 events (threshold=1500.0 events, samples=24) | status=healthy | baseline_mean=1014.17 | baseline_std=0.25 | threshold=1500.0
- **`ev-004`** `raw` `metrics_and_baselines` `bundle:b-11n0/metrics_and_baselines.csv#row:5` (sort-throughput-svc, `2026-12-29T02:00:00+00:00`): Healthy baseline events_per_min=1010 events (threshold=1500.0 events, samples=24) | status=healthy | baseline_mean=1014.17 | baseline_std=0.25 | threshold=1500.0
- **`ev-005`** `raw` `metrics_and_baselines` `bundle:b-11n0/metrics_and_baselines.csv#row:6` (sort-throughput-svc, `2026-12-29T02:10:00+00:00`): Healthy baseline events_per_min=995 events (threshold=1500.0 events, samples=24) | status=healthy | baseline_mean=1014.17 | baseline_std=0.25 | threshold=1500.0
- **`ev-006`** `raw` `metrics_and_baselines` `bundle:b-11n0/metrics_and_baselines.csv#row:7` (sort-throughput-svc, `2026-12-29T02:20:00+00:00`): Healthy baseline events_per_min=1030 events (threshold=1500.0 events, samples=24) | status=healthy | baseline_mean=1014.17 | baseline_std=0.25 | threshold=1500.0
- **`ev-007`** `raw` `metrics_and_baselines` `bundle:b-11n0/metrics_and_baselines.csv#row:8` (sort-throughput-svc, `2026-12-29T03:00:00+00:00`): Observed events_per_min=1040.0 events (threshold=1500.0 events, sustained 0m) | status=healthy | baseline_mean=1014.17 | baseline_std=0.25 | threshold=1500.0
- **`ev-008`** `raw` `job_status` `bundle:b-11n0/job_status.json#record:1` (sort-throughput-svc, `2026-12-29T02:50:00+00:00`): All jobs succeeded; seasonal cadence within normal baseline distribution | status=succeeded
- **`ev-009`** `raw` `job_status` `bundle:b-11n0/job_status.json#record:2` (sort-throughput-svc, `2026-12-29T02:58:00+00:00`): Zero errors, zero SLO impact | status=succeeded
