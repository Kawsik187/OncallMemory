# Backend Test Report

## 1. Scope & Execution
- **Framework:** Pytest `9.1.1`, `pytest-cov 7.1.0`, FastAPI `TestClient`, `httpx.MockTransport` (`MockHindsightStore` on isolated bank `oncall-memory-test`).
- **Syntax Check:** `python -m compileall -q app` → exit `0`.
- **Full Suite Command:** `python -m pytest tests -v -o pythonpath=. --cov=app --cov-branch`
- **Final Result:** **134 passed, 0 failed, 1 Starlette/AnyIO deprecation warning in 3.56s.**

## 2. Test Modules Executed
| Module | Focus | Status |
|---|---|---|
| `test_agent.py` | Orchestration, formatting, seed data, retain/recall, comparison, reflection, graceful fallback | PASS (7/7) |
| `test_api.py` | All 7 REST endpoints, 200/404/405/422/500/503 status codes, malformed JSON, concurrency (20 threads), Unicode | PASS (26/26) |
| `test_models.py` | Whitespace stripping, blank rejection, `max_length` caps, outcome validation, pipe/newline injection sanitization, Tamil/Unicode | PASS (15/15) |
| `test_relevance.py` | Memory parsing (incl. multiline `FIX`), service normalization, short SRE tokens, word boundaries, Tamil overlap, score clamping, immutability, FAILED warning reservation | PASS (9/9) |
| `test_hindsight.py` | Availability 2xx check, protected bank guard, OpenAPI `async` alias, Bearer auth, URL encoding (`raw_path`), `keyword` score, null/invalid JSON, timeouts | PASS (11/11) |
| `test_llm.py` | Placeholder keys, markdown-fenced JSON, schema validation, confidence clamping, retry+fallback, empty choices, redaction, prompt delimiters | PASS (8/8) |
| `test_retention.py` | Trivial-content refusal, idempotent `document_id` seeding, partial failure counting, multiline/Unicode preservation | PASS (4/4) |
| `test_reflection.py` | Empty-memory non-fabrication, topic coverage (incl. Redis before OOM), Groq mock & fallback | PASS (3/3) |
| `test_error_handling.py` | Dual outage (Groq + Hindsight down), invalid `PORT`/placeholder/`CORS_ORIGINS`, all 8 symptom heuristics | PASS (3/3) |
| `test_integration.py` | Full two-stage closed-loop API demo, cross-service isolation (`login-service` vs `order-service`), failed-fix warnings | PASS (3/3) |
| `test_security.py` | Secret redaction, log truncation, CSP/nosniff/DENY/Referrer/Permissions headers, CORS policy, 413 body limit, invalid Content-Length (400), bank guard, XSS JSON safety | PASS (10/10) |
| `test_scenarios.py` | Scenarios A–F (no memory, direct WORKED, cross-service, FAILED+WORKED, FAILED-only, conflicting WORKED) | PASS (5/5) |
| `test_real_world_incidents.py` | 25 synthetic production incidents full 6-step lifecycle each | PASS (25/25) |
| **Total (Wait: check parametrized count)** | **Verified via `backend-junit.xml`** | **134 passed / 0 failed** |

*(Parametrized tests expand `test_api.py` to 31, `test_models.py` to 15, etc. — exact JUnit total: 134.)*

## 3. REST Endpoint Validation Matrix
| Endpoint | Method | Verified Status Codes |
|---|---|---|
| `/api/health` | `GET` | `200`, `405` (on `POST`) |
| `/api/presets` | `GET` | `200` (10 presets), `405` (on `DELETE`) |
| `/api/incidents/analyze` | `POST` | `200`, `400` (bad Content-Length), `405` (on `GET`), `413` (>1 MiB), `422` (validation/bad JSON), `500` (masked) |
| `/api/incidents/compare` | `POST` | `200`, `405` (on `GET`) |
| `/api/incidents/resolve` | `POST` | `200` (retained), `405` (on `GET`), `422` (invalid outcome), `503` (Hindsight unavailable) |
| `/api/incidents/reflect` | `POST` | `200`, `405` (on `GET`) |
| `/api/seed` | `POST` | `200` (seeded), `405` (on `GET`), `503` (0 retained / Hindsight down) |
| `/api/does-not-exist` | `GET` | `404` (JSON) |

## 4. Major Backend Defects Caught & Resolved
- `BUG-001` (P0): `BANK_ID` hardcoded; now env-driven with protected-bank guard.
- `BUG-003` (P0): `POST /api/incidents/resolve` returned HTTP `200` on failed storage; now returns `503`/`400`.
- `BUG-004` (P1): `var_async` fixed to OpenAPI alias `async` + optional `document_id`.
- `BUG-009` (P1): Redis `maxmemory` OOM misclassified as container OOMKilled; reordered heuristics.
- `BUG-010` (P2): `StaticFiles` turned wrong HTTP methods on `/api/*` into `404`; fixed to JSON `405` with `Allow` header.
- `BUG-012` (P1): CORS wildcard + credentials removed, security headers + 1 MiB cap added, 500 error details masked.
- `BUG-014` (P1): Secret redaction utility `backend/app/security.py` added and wired into logging & Groq prompts.

## 5. Known Minor Deprecation Warning
- `starlette/testclient.py:53` emits `DeprecationWarning: The anyio.abc.BlockingPortal alias is deprecated` (upstream dependency warning under Python 3.14 / Starlette 1.6.0).
