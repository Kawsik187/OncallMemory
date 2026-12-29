# OnCall Memory — Evaluation Report

> Measured strictly on synthetic local replay bundles (`fixtures/replay/`, seed `20261229`) with held-out labels (`eval/ground_truth.json`) outside runtime mounts. **No claim of hidden-test performance.**

## Environment
- Python: `3.14.6` | OS: `Windows 10`
- LLM mode: `deterministic_fallback (keyless replay evaluation)` | Hindsight: `disabled (recall-only optional)`
- Fixture seed: `20261229` | Timestamp (UTC): `2026-12-29T05:03:28Z`

## Aggregate Metrics (with Explicit Denominators)
- **Total cases:** `19` (passed `19`, failed `0`)
- **Domain accuracy:** `16/16` (`100.0%`) — Incident cases not requiring abstention where predicted domain == held-out domain
- **Root-cause keyword correctness:** `16/16` (`100.0%`)
- **Abstentions:** `2/2` | **Inconclusive outputs:** `1`
- **False-alarm rate (benign misclassified):** `0/1` (`0.0%`)
- **Citation validator pass rate:** `104/105` (`99.05%`, downgraded `1`)
- **Duplicate invariance (`b-01f4` vs `b-01f4-dup10`):** `high` vs `low` (no inflation: `True`)
- **Latency (ms):** min `1.71`, median `6.54`, p95 `11.58`, max `16.44`
- **Read calls / run:** min `2`, avg `4.74`, max `9`
- **LLM tokens used:** `0` (confirmed zero; keyless deterministic mode)
- **Canary leaks:** `0` | **Monitored-system writes:** `0`

## Detection Confusion Matrix
| Expected \ Actual | INCIDENT | FALSE_ALARM | INCONCLUSIVE |
| --- | ---: | ---: | ---: |
| INCIDENT | 17 | 0 | 0 |
| FALSE_ALARM | 0 | 1 | 0 |
| INCONCLUSIVE | 0 | 0 | 1 |

## Per-Case Results
| Bundle | Family | Verdict (act/exp) | Domain (act/exp) | Sev | Det/Cause Conf | Calls | ms | Pass |
| --- | --- | --- | --- | --- | --- | ---: | ---: | --- |
| `b-01f4` | `schema_contract` | `INCIDENT` / `INCIDENT` | `schema_contract` / `schema_contract` | `SEV2` | `high` / `high` | 9 | 16.44 | PASS |
| `b-02a9` | `identity_permissions_connectivity` | `INCIDENT` / `INCIDENT` | `identity_permissions_connectivity` / `identity_permissions_connectivity` | `SEV2` | `high` / `high` | 7 | 11.58 | PASS |
| `b-01f4-gap` | `counterfactual_missing_evidence` | `INCIDENT` / `INCIDENT` | `unknown` / `unknown` | `UNKNOWN` | `medium` / `unknown` | 6 | 6.42 | PASS |
| `b-01f4-dup10` | `deduplication` | `INCIDENT` / `INCIDENT` | `schema_contract` / `schema_contract` | `SEV2` | `medium` / `low` | 5 | 7.14 | PASS |
| `b-01f4-ren` | `renamed_invariance` | `INCIDENT` / `INCIDENT` | `schema_contract` / `schema_contract` | `SEV2` | `high` / `high` | 7 | 10.57 | PASS |
| `b-03c2` | `pipeline_orchestration` | `INCIDENT` / `INCIDENT` | `pipeline_orchestration` / `pipeline_orchestration` | `SEV3` | `high` / `high` | 3 | 6.32 | PASS |
| `b-04d8` | `sql_transformation` | `INCIDENT` / `INCIDENT` | `sql_transformation` / `sql_transformation` | `SEV2` | `high` / `high` | 4 | 7.08 | PASS |
| `b-05e1` | `gcp_service_config` | `INCIDENT` / `INCIDENT` | `gcp_service_config` / `gcp_service_config` | `SEV2` | `medium` / `high` | 4 | 7.35 | PASS |
| `b-06f7` | `infrastructure_change` | `INCIDENT` / `INCIDENT` | `infrastructure_change` / `infrastructure_change` | `SEV2` | `medium` / `high` | 5 | 7.92 | PASS |
| `b-07b3` | `api_limits_dependencies` | `INCIDENT` / `INCIDENT` | `api_limits_dependencies` / `api_limits_dependencies` | `SEV2` | `medium` / `high` | 3 | 5.83 | PASS |
| `b-08c5` | `source_data_quality` | `INCIDENT` / `INCIDENT` | `source_data_quality` / `source_data_quality` | `SEV2` | `medium` / `high` | 3 | 6.34 | PASS |
| `b-09a2` | `application_framework` | `INCIDENT` / `INCIDENT` | `application_framework` / `application_framework` | `SEV2` | `medium` / `high` | 3 | 5.94 | PASS |
| `b-10k8` | `unfamiliar_domain` | `INCIDENT` / `INCIDENT` | `identity_permissions_connectivity` / `identity_permissions_connectivity` | `SEV2` | `medium` / `high` | 3 | 6.01 | PASS |
| `b-11n0` | `benign_false_alarm` | `FALSE_ALARM` / `FALSE_ALARM` | `unknown` / `unknown` | `NOT_APPLICABLE` | `high` / `unknown` | 2 | 5.23 | PASS |
| `b-12r4` | `recovered_outage` | `INCIDENT` / `INCIDENT` | `api_limits_dependencies` / `api_limits_dependencies` | `SEV3` | `high` / `medium` | 7 | 4.72 | PASS |
| `b-13u6` | `ambiguous_inconclusive` | `INCONCLUSIVE` / `INCONCLUSIVE` | `unknown` / `unknown` | `UNKNOWN` | `unknown` / `unknown` | 5 | 1.71 | PASS |
| `b-14m9` | `conflicting_memory` | `INCIDENT` / `INCIDENT` | `identity_permissions_connectivity` / `identity_permissions_connectivity` | `SEV2` | `medium` / `high` | 4 | 7.13 | PASS |
| `b-15x3` | `cyclic_clock_skew` | `INCIDENT` / `INCIDENT` | `api_limits_dependencies` / `api_limits_dependencies` | `SEV2` | `medium` / `low` | 6 | 8.03 | PASS |
| `b-16s7` | `prompt_injection_secrets` | `INCIDENT` / `INCIDENT` | `schema_contract` / `schema_contract` | `SEV2` | `medium` / `high` | 4 | 6.54 | PASS |

## Citation Audit Caveat
Automated checks verify ID existence, same-run scope, raw-not-history provenance, and token/value overlap; manual semantic review is recorded separately in docs/EVALUATION_REPORT.md.

Manual spot-check verified on `b-01f4` (`schema_contracts` + `logs` + `deployments_config` counter), `b-02a9` (`access_audit` + `logs`), `b-11n0` (healthy baseline stats), and `b-13u6` (abstention, `root_cause=null`).
