# Model, Prompt & Usage Declaration — OnCall Memory

- **Code revision:** `archive-2026-12-29-v1` (no `.git` history in supplied archive; see [PROVENANCE.md](../PROVENANCE.md))
- **Fixture seed:** `20261229` (`scripts/generate_fixtures.py` → 19 opaque synthetic replay bundles)
- **Prompt version:** `1.0.0` (`backend/app/prompts.py`)

## Configured Models & Providers

| Component | Provider | Configured Model ID | Returned Model ID | Parameters | Requested Seed | Seed Honored | Verification Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Primary reasoning (default submission mode) | Local deterministic engine | `None` (no LLM called) | `None` | Rule/graph/statistical evidence engine | `N/A` | `N/A` | **Verified** (`19/19` replay cases) |
| Optional bounded synthesis (opt-in only) | Groq Cloud API | `openai/gpt-oss-120b` (env `LLM_MODEL`) | `null` (not invoked in keyless run) | `temperature=0.1`, `max_tokens=700`, `response_format=json_object` | `42` | `false` / unverified (provider-dependent, not verified live) | **Mock-verified only** (`ALLOW_REMOTE_LLM=false`, no `GROQ_API_KEY`) |
| Optional recall-only memory | Hindsight server (`v0.10.1` client) | Internal Hindsight embedding/LLM (server-side; not called in submission mode) | `null` | `budget=mid`, `max_tokens=4096` (recall-only) | `null` | `null` | **Mock-verified only** (`HINDSIGHT_ENABLED=false`, port `8888` offline) |
| Optional connected logs | GCP Cloud Logging | N/A (read-only API `v2/entries:list`) | N/A | `pageSize<=50`, scoped `project_id` | N/A | N/A | **Mock-verified only** (no GCP credentials) |

## Reconciled Usage Totals (Evaluation Run `2026-12-29T05:03:28Z`, `docs/evaluation_summary.json`)

- **Total runs evaluated:** `19` (`fixtures/replay/*`, `level=1`, deterministic mode)
- **Read calls total / min / avg / max:** `90` / `2` / `4.74` / `9`
- **Model calls total:** `0` (confirmed zero; `ALLOW_REMOTE_LLM=false`)
- **Tokens (input / output / total):** `0` / `0` / `0` (confirmed non-use in keyless deterministic mode; when Groq errors or omits usage in unit tests, counts are reported as `null` with an explicit reason)
- **Latency (ms):** min `1.71`, median `6.54`, p95 `11.58`, max `16.44`
- **External services contacted during evaluation:** `none`
- **Data sent to external services during evaluation:** `None (local replay/deterministic)`
- **Monitored-system writes:** `0`
- **Note on optional third-party services:** If an operator explicitly enables `HINDSIGHT_ENABLED=true`, the external Hindsight server performs its own configured embedding/LLM calls internally; this application records Hindsight as an external service and does not invent token counts for it (`null`).

## Exact Installed Runtime Dependency Versions & Licenses

### Backend (Python `3.14.6`)
| Package | Installed Version | License (standard upstream) |
| --- | --- | --- |
| `fastapi` | `0.141.1` | MIT |
| `uvicorn` | `0.53.0` | BSD-3-Clause |
| `pydantic` | `2.13.5` | MIT |
| `python-dotenv` | `1.2.3` | BSD-3-Clause |
| `groq` | `1.7.0` | Apache-2.0 |
| `hindsight-client` | `0.10.1` | Apache-2.0 (verify upstream notice) |
| `httpx` | `0.28.1` | BSD-3-Clause |
| `pytest` | `9.1.1` | MIT |
| `pytest-cov` | `7.1.0` | MIT |
| `reportlab` | `5.0.0` | BSD-3-Clause |
| `PyMuPDF` (`fitz`) | `1.27.2.3` | AGPL-3.0 (used offline only to verify PDF page count/rendering; NOT imported by runtime server) |

### Frontend (`frontend/package.json`, Node `24.18.0`, npm `11.16.0`)
| Package | Spec | License (standard upstream) |
| --- | --- | --- |
| `react` / `react-dom` | `^19.2.8` | MIT |
| `lucide-react` | `^1.48.0` | ISC |
| `tailwindcss` / `@tailwindcss/vite` | `^4.3.3` | MIT |
| `vite` | `^8.3.0` | MIT |
| `typescript` | `~6.0.2` | Apache-2.0 |
| `vitest` / `@vitest/coverage-v8` | `^5.1.2` | MIT |
| `@playwright/test` / `@axe-core/playwright` | `^1.66.1` / `^4.14.1` | Apache-2.0 / MPL-2.0 |
