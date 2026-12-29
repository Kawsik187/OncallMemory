# AI & LLM Quality Report

## 1. Environment & Scope
- **Groq API Key:** Not configured (`GROQ_API_KEY` absent in `.env` and shell env).
- **Executed Tests:**
  - Deterministic fallback engine across all 8 symptom heuristics, 6 memory-aware scenarios (A–F), and all 25 synthetic real-world incident lifecycles.
  - Mocked Groq client tests validating JSON parsing, markdown fence stripping, schema validation, retry-once + fallback, empty choices, partial JSON, oversized responses, timeout/rate-limit handling, secret redaction, prompt-injection delimiters, and post-generation confidence calibration.
- **Blocked Tests:** Live `openai/gpt-oss-120b` calls and repeated nondeterministic output trials are **BLOCKED** (no authorized API key available).

## 2. AI Quality Defects Discovered & Fixed
1. **`BUG-005` (P1) — Untruthful Model Attribution:** API always returned `model_used="openai/gpt-oss-120b"` and UI displayed `"Generated Successfully via Groq"` even when Groq was unconfigured or failed. **Fixed:** returns `model_used="deterministic-fallback"`, `is_fallback=true`, `fallback_reason`, and displays amber fallback badges in UI.
2. **`BUG-009` (P1) — Redis Misclassification:** Fallback heuristics and reflection matched `"oom"` / `"memory"` before `"redis"` / `"maxmemory"`, misclassifying Redis eviction errors (`OOM command not allowed when used memory > 'maxmemory'`) as container OOMKills. **Fixed.**
3. **`BUG-013` (P1) — Fabricated Historical Correlation:** `_fallback_reflection()` ignored `has_mem = False` and cited `"past notification-worker OOM incidents"` on an empty bank. **Fixed.**
4. **Prompt Injection & Secret Leakage (`BUG-014`, P1):** Wrapped untrusted telemetry and recalled memories inside `<INCIDENT_DATA>` / `<HISTORICAL_MEMORIES>` tags with explicit untrusted-data instructions, and redacted secrets prior to outbound Groq requests.
5. **Post-Generation Confidence Calibration Guard:** Even if a live LLM overclaims `"high"` confidence with zero memories or only cross-service analogies, `_calibrate_recommendation()` clamps confidence to `"low"` (zero memories) or `"medium"` (analogies only) and strips hallucinated `historical_evidence` on cold start.
6. **Human-Review Safety Warning:** Added advisory review disclaimer in both fallback recommendations and `RecommendationView`.

## 3. Controlled Memory-Aware Scenario Evaluation
| Scenario | Memory State | Expected Behavior | Verified Result | Status |
|---|---|---|---|---|
| 1 (A/C): Cold start / cross-service only | Only `order-service` exists; query `login-service` | No `OrderPaymentProcessor` attribution; `low`/`medium` confidence; explicit no-history citation | `is_same_service=False`; no `order-service` component claim; `low`/`medium` | PASS |
| 2 (B): Identical incident after `WORKED` fix | `login-service` `WORKED` saved | Recall direct match; recommend fix; `high` confidence | `high`; cites `SessionTokenManager` / `session.close()` | PASS |
| 3: `FAILED` + `WORKED` history | Both outcomes retained for `login-service` | Recommend `WORKED` AND warn against `FAILED` | Both surfaced; `FAILED` explicitly marked to avoid | PASS |
| 4 (E): `FAILED`-only history | Only `FAILED` fix retained | Do NOT present as verified fix; warn prominently; `medium` | `"WARNING: Do NOT attempt..."`; `medium` confidence | PASS |
| 5 (F): Conflicting `WORKED` resolutions | Two distinct `WORKED` fixes retained | Acknowledge multiple distinct precedents; temper confidence | Confidence tempered to `medium`; notes multiple resolutions | PASS |
| 6: Hindsight unavailable | Hindsight HTTP 503 | Continue gracefully; report `hindsight_available=false` | Stable HTTP 200; truthful offline warning; no false claim | PASS |
| 7: Groq unavailable / unconfigured | Key missing or API error | Deterministic fallback clearly labeled | `model_used="deterministic-fallback"`, `is_fallback=true` | PASS |
| 8: Both Groq & Hindsight unavailable | Both failing | Stable degraded response, `low` confidence, honest compare summary | HTTP 200 across analyze/compare/reflect; `"no memory advantage"` | PASS |

## 4. 25 Real-World Synthetic Incident Lifecycles
All **25 scenarios** (`test_real_world_incidents.py`: login DB, payment 500, pool exhaustion, K8s OOM, TLS handshake, Redis eviction, 504 timeout, bad deploy, ES circuit breaker, high CPU, high RAM, disk full, API latency, deadlock, CoreDNS, Kafka backlog, 3rd-party outage, expired cert, gRPC failure, startup failure, replica lag, cache inconsistency, wrong ConfigMap, worker crash, recurring Monday spike) passed all 6 lifecycle phases: cold-start → baseline compare → resolve/retain → recurrence recall → memory compare → reflection.

## 5. Evidence-Based Scoring (Fallback & Mocked Mode vs Live Gap)
- **Groundedness / Non-Fabrication (Fallback & Guards):** Verified strong (strict clamping & empty-bank checks).
- **Live Groq Semantic Reasoning, Tone, Hallucination Rate:** **BLOCKED** — run multi-trial live evaluation once `GROQ_API_KEY` is provided.
- **Human Review Requirement:** Always treat AI recommendations as engineering suggestions, never autonomous production commands.
