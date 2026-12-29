# Changes Made Log

Every modification was incremental, reversible, and preserved the existing UI design, dark red/emerald palette, branding, and core business logic.

## Backend Application Files
- **Added `backend/app/security.py`**: Secret redaction (`redact_sensitive_text`) and safe truncated log preview (`safe_log_preview`).
- **Edited `backend/app/config.py`**: Made `BANK_ID` env-driven; added `is_secret_configured()`, safe `_parse_port()`, `_parse_cors_origins()`, `MAX_REQUEST_BODY_BYTES`, `ALLOW_PROTECTED_BANK_CLEAR`.
- **Edited `backend/app/models.py`**: Added whitespace-strip & non-empty validators, `max_length` bounds, pipe/newline sanitization in `to_hindsight_content()`, and optional truthful metadata fields (`is_fallback`, `fallback_reason`, `hindsight_message`, `model_used`).
- **Edited `backend/app/relevance.py`**: Multiline `FIX` (`re.DOTALL`), short SRE tokens (`db`, `oom`, `504`, `tls`, etc.), Unicode/Tamil tokenization, word-boundary overlap, score clamping `[0, 1]`, immutable `model_copy`, reserved `FAILED` warning slots, whitespace-normalized dedup.
- **Edited `backend/app/hindsight_service.py`**: Pooled `httpx.Client` with `close()`, URL-encoded `bank_id`, HTTP `2xx` availability & clear checks, protected-bank `clear_bank()` guard, fixed `var_async` → OpenAPI alias `async`, added `document_id` support, added `keyword` score & null/JSON guards, secret-redacted logging, timeout classification.
- **Edited `backend/app/llm_service.py`**: Groq `timeout=20.0` / `max_retries=1`, placeholder key guard, secret redaction + `<INCIDENT_DATA>` / `<HISTORICAL_MEMORIES>` delimiters, markdown-fence JSON parser, `generate_*_with_meta()` returning truthful `deterministic-fallback` metadata, post-generation confidence calibration guard, conflict/multiple-worked/failed-only fallback logic, reordered Redis/maxmemory before generic OOM/memory, removed fabricated `notification-worker` reference in empty-bank reflection, removed duplicate `"1. "` runbook prefixes.
- **Edited `backend/app/agent.py`**: Propagated truthful `model_used`/`is_fallback`/`fallback_reason`/`hindsight_message`; rewrote `compare()` `contrast_summary` to avoid claiming unverified improvement.
- **Edited `backend/app/seed_data.py`**: Used `hindsight_service.bank_id` dynamically; added deterministic SHA-256 `document_id` for idempotent re-seeding.
- **Edited `backend/app/main.py`**: Removed unused imports; added `lifespan` cleanup; restricted CORS (`CORS_ORIGINS`, `allow_credentials=False`); added security headers & 1 MiB body limit (`413`); added `/api/*` `405`/`404` JSON middleware fix for `StaticFiles` mount; masked 500 errors; returned HTTP `503`/`400` on failed resolve and HTTP `503` on 0/12 seed failure; used `is_secret_configured()` in `/api/health`.

## Frontend Application Files
- **Edited `frontend/src/types.ts`**: Added optional fallback/metadata fields, `ResolveResponse`, and `SeedResponse`.
- **Edited `frontend/src/api.ts`**: Typed `reflectIncident`/`resolveIncident`/`seedBank`, added timeout + `AbortSignal` support, formatted Pydantic `422` detail arrays, checked `data.success` in `resolveIncident`.
- **Edited `frontend/src/index.css`**: Defined missing `@keyframes fadeIn`/`.animate-fadeIn`, `overflow-x: clip`, `:focus-visible`, and `prefers-reduced-motion`.
- **Edited `frontend/src/components/Header.tsx`**: Distinguished Backend Offline vs Hindsight Fallback vs Connected, Groq vs Fallback badge, 3-state dismissible seed banner (`status`/`alert`).
- **Edited `frontend/src/components/IncidentInputForm.tsx`**: Made controlled/synced with `App`, added `htmlFor`/`id` labels, inline whitespace validation, Reflect button, loading disablement, improved WCAG contrast.
- **Edited `frontend/src/components/ResolveModal.tsx`**: Fixed Rules-of-Hooks crash (`useState` moved above early return), per-incident drafts, Escape/Tab focus trap/focus restoration, backdrop click, inline error banner (no false success), dynamic `bankId`.
- **Edited `frontend/src/components/RecommendationView.tsx`**: Truthful fallback badge, double-number stripping, human-review disclaimer, overflow-safe wrapping.
- **Edited `frontend/src/components/ComparisonView.tsx`**: Dynamic `bankId`, truthful evidence footer (cold-start / analogy / failed-only / worked / offline), overflow-safe wrapping.
- **Edited `frontend/src/components/HindsightRecallView.tsx`**: Structured `outcome` field support, singular/plural grammar, `role="alert"` offline banner, overflow-safe wrapping.
- **Edited `frontend/src/components/ReflectView.tsx`**: Truthful degraded/fallback badge, empty runbook handling, overflow-safe wrapping.
- **Edited `frontend/src/App.tsx`**: Fixed `oxlint` warnings, replaced blocking `alert()` with dismissible inline banner, added `AbortController` + `requestIdRef` + Cancel button, added View Switcher tabs, bound each view to its own `result.incident`, checked seed partial/total failures, added `aria-live="polite"` loading status and Retry Connection button.
- **Edited `frontend/package.json` & `frontend/package-lock.json`**: Ran `npm audit fix` (0 vulnerabilities), added Vitest/RTL/Playwright/axe-core dev dependencies and test scripts.

## Deployment, Docs & Test Suite Files
- **Edited**: `frontend/nginx.conf`, `docker-compose.yml`, `Dockerfile`, `backend/Dockerfile`, `frontend/Dockerfile`, `.dockerignore`, `.env.example`, `README.md`, `SYSTEM_DOCUMENTATION.md`, `WORKFLOW_AND_TEST_CASES.md`.
- **Added/Updated Backend Tests**: `backend/requirements-dev.txt`, `backend/tests/{mock_hindsight.py, conftest.py, test_agent.py, test_relevance.py, test_scenarios.py, test_api.py, test_models.py, test_hindsight.py, test_llm.py, test_retention.py, test_reflection.py, test_error_handling.py, test_integration.py, test_security.py, test_real_world_incidents.py}`.
- **Added Frontend Tests**: `frontend/vitest.config.ts`, `frontend/playwright.config.ts`, `frontend/tests/{setup.ts, unit/api.test.ts, components/*.test.tsx, integration/App.test.tsx, e2e/oncall.spec.ts}`.
- **Added Load Test Harness**: `performance/load_tests/{start_test_stack.py, run_load_test.py}`, `performance/reports/load_test_results.json`.
- **Added QA Deliverables**: All 16 reports + evidence under `qa-reports/`.

## Unslop UI Redesign Pass (Resolves `BUG-023` & `BUG-024`)
- Updated `unslop` skill from `https://github.com/heydamir/unslop.git` into `$HOME\.gemini\config\skills\unslop`.
- Applied all 9 `unslop` passes across `index.html`, `public/favicon.svg`, `src/index.css`, `Header.tsx`, `IncidentInputForm.tsx`, `RecommendationView.tsx`, `HindsightRecallView.tsx`, `ComparisonView.tsx`, `ReflectView.tsx`, `ResolveModal.tsx`, and `App.tsx`.
- Replaced the 844 KB glowing robot-brain `logo.png` with a flat 409-byte geometric SVG mark, deleted duplicate `src/assets/logo.png` and unused Vite starter files (`App.css`, `hero.png`, `react.svg`, `vite.svg`, `icons.svg`).
- Verified CSS `51.7 KB → 22.2 KB` (`−57%`), JS `292.6 KB → 282.0 KB`, `oxlint` `0/0`, `35/35` Vitest pass (`91.37%` line coverage), `16/16` Playwright responsive viewports zero overflow, and `axe-core` WCAG 2.2 AA **`0 violations / 0 incomplete`** on both main view and Resolve modal.
