# Database & Hindsight Memory Test Report

## 1. Storage Architecture Verified
- OncallMemory has **no separate SQL/NoSQL database** (`Postgres`, `MongoDB`, `Redis` are not used by the application code).
- Persistence is provided exclusively by **Hindsight v0.10.1** (`ghcr.io/vectorize-io/hindsight:latest`), which embeds `pg0` + `pgvector` inside its container and persists data in named Docker volume `hindsight-data` mounted at `/home/hindsight/.pg0`.

## 2. Critical Isolation Fix (`BUG-001`)
Before running any integration tests, code review discovered:
1. `backend/app/config.py:23` **hardcoded** `BANK_ID: str = "oncall-memory"`, ignoring `.env` / `BANK_ID`.
2. `backend/tests/test_scenarios.py:10` executed `hindsight_service.clear_bank()` unconditionally inside an `autouse=True` fixture.

**Mitigation Implemented:**
- Made `BANK_ID` read from environment (`os.getenv("BANK_ID") or "oncall-memory"`).
- Added a protected-bank refusal guard in `HindsightService.clear_bank()` (blocks deleting `"oncall-memory"` unless `ALLOW_PROTECTED_BANK_CLEAR=true`).
- Verified `MockHindsightStore` also returns HTTP `403` if any test ever attempts to access `"oncall-memory"`.
- Forced all pytest and E2E runs to bank `"oncall-memory-test"`.

## 3. OpenAPI v0.10.1 Schema Verification (`hindsight-client 0.10.1`)
Inspected installed Python OpenAPI models directly:
- **`RetainRequest`:** fields `["items", "async", "document_tags", "operation_id"]`.
  - **Defect Found (`BUG-004`, P1):** `hindsight_service.py` sent `"var_async": False` instead of the OpenAPI JSON alias **`"async": False`**. **Fixed.**
- **`RecallScores`:** fields `["final", "reranker", "semantic", "keyword"]`.
  - **Defect Found (`BUG-017`, P2):** `"keyword"` was omitted in score lookup and falsy `0.0` fell through. **Fixed.**
- **`MemoryItem`:** supports `document_id` — added deterministic SHA-256 `document_id` in `seed_data.py` for idempotent re-seeding.

## 4. Verified Test Coverage (Isolated Mock Hindsight Store)
| Area | Status | Notes |
|---|---|---|
| Availability check (`2xx` only, rejects `401/403/404/5xx`) | PASS | `test_hindsight.py` |
| Protected bank `clear_bank()` guard | PASS | Refuses without sending DELETE |
| URL encoding of `bank_id` | PASS | Verified on `request.url.raw_path` |
| Retain content validation (rejects trivial/malformed entries) | PASS | `test_retention.py` |
| Pipe & newline injection sanitization in canonical format | PASS | `test_models.py` |
| Idempotent re-seeding (`document_id` upsert) | PASS | 12 records after 2 consecutive seeds |
| Partial seed failure reporting (9 retained / 3 failed) | PASS | `test_retention.py` |
| Multiline `FIX` & Unicode/Tamil round-trip preservation | PASS | `test_api.py`, `test_retention.py` |
| Direct same-service vs cross-service analogy vs unrelated filtering | PASS | `test_relevance.py`, `test_scenarios.py` |
| Score clamping `[0.0, 1.0]`, `NaN` safety, deduplication | PASS | `test_relevance.py` |
| `FAILED` warning reservation (not crowded out by 4 `WORKED` matches) | PASS | `test_relevance.py` |
| Invalid JSON, `results: null`, `based_on: null`, consolidation prompt filtering | PASS | `test_hindsight.py` |
| Connection pooling (`httpx.Client` reuse) & timeouts | PASS | `test_hindsight.py` |

## 5. Blocked Live Database / Persistence Tests
The following could **NOT** be executed on this workstation and are honestly recorded as **BLOCKED**:
- **Live Hindsight v0.10.1 server (`localhost:8888`):** port `8888` closed and Docker is not installed.
- **TEMPR real embeddings (`BAAI/bge-small-en-v1.5`) & cross-encoder reranker (`ms-marco-MiniLM-L-6-v2`):** requires live Hindsight server.
- **Container & volume restart persistence (`hindsight-data`):** requires Docker daemon.
- **Large memory bank recall latency / eventual consistency polling:** mock tests are synchronous/in-memory; real `pg0` indexing latency must be benchmarked against a live container.
