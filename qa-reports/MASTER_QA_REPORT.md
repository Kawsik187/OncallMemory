# OncallMemory — Master QA Report

**Date:** 2026-12-29  
**Project Root:** `C:\Users\ACER\Downloads\OncallMemory-main\OncallMemory-main`  
**Role:** Senior QA / Full-Stack / SDET / AI-ML QA / DBA / UI-UX / DevOps Audit  
**Environment:** Windows (PowerShell 5.1), Node `v24.18.0`, npm `11.16.0`, Python `3.14.6`, Chrome & Microsoft Edge installed. **Docker CLI absent, Hindsight port `8888` closed, `GROQ_API_KEY` unset.**

---

## 1. Executive Summary

A full end-to-end QA audit, security review, isolation overhaul, bug-fix campaign, and automated test-suite build were executed on **OncallMemory**.

- **Initial baseline blockers found:** Hardcoded `BANK_ID = "oncall-memory"` with destructive `clear_bank()` fixture (**P0**), React Rules-of-Hooks violation failing `oxlint` (**P0**), false success on failed retention & seeding (**P0/P1**), wrong Hindsight OpenAPI field name `var_async` instead of `async` (**P1**), `model_used` reporting Groq even in fallback mode (**P1**), Redis `maxmemory` OOM misclassified as container OOMKilled (**P1**), `StaticFiles` masking `405` as `404` (**P2**), wildcard CORS with credentials + raw 500 error leaks + missing secret redaction (**P1**), and **2 npm vulnerabilities (1 critical, 1 high)**.
- **Fixes applied:** 22 confirmed defects fixed/statically verified (`BUG-001` through `BUG-022`); 4 minor/architectural items remain openly tracked (`BUG-023`..`BUG-026`).
- **Safety:** Zero destructive actions were performed against any live `oncall-memory` bank. All automated tests run strictly against an isolated disposable mock Hindsight bank (`oncall-memory-test`) and mocked/unconfigured Groq clients.

## 2. Project Architecture Overview

- **Frontend:** React 19, TypeScript 6, Vite 8.4.6, Tailwind CSS v4, Lucide React (`Header`, `IncidentInputForm`, `RecommendationView`, `HindsightRecallView`, `ComparisonView`, `ReflectView`, `ResolveModal`).
- **Backend:** FastAPI, Pydantic v2, Uvicorn, HTTPX (reusable pooled client), Groq SDK, Hindsight REST client (`config.py`, `security.py`, `models.py`, `relevance.py`, `hindsight_service.py`, `llm_service.py`, `agent.py`, `seed_data.py`, `main.py`).
- **Memory & Storage:** Hindsight v0.10.1 (`pg0` + `pgvector` embedded inside Docker container with named volume `hindsight-data`; zero separate SQL DB required).
- **AI Inference:** Groq `openai/gpt-oss-120b` with retry, secret redaction, prompt-injection delimiters, post-generation confidence calibration, and deterministic expert fallback.
- **Deployment:** Multi-stage root `Dockerfile`, `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`, `frontend/nginx.conf`.

## 3. Execution Summary Metrics

| Metric | Value | Notes |
|---|---|---|
| **Total Tracked Test Cases** (`TEST_CASES.csv`) | **207** | Backed by 217 total automated check runs (incl. 25 load tiers) |
| **Total Executed (`PASS` + `FAIL`)** | **197** | Execution completeness: **95.17%** |
| **Passed** | **197** | 134 pytest + 35 Vitest + 16 Playwright + 5 load summaries + 7 static checks |
| **Failed** | **0** | Post-fix regression |
| **Blocked** | **6** | Docker runtime/persistence, live Hindsight, live Groq, Firefox, WebKit |
| **Not Run** | **4** | Physical devices, manual zoom/screen reader, Lighthouse CLI, `pip-audit`/`bandit` |
| **Pass Percentage** (`Passed / (Passed + Failed) × 100`) | **100.00%** | Excludes blocked and unexecuted checks |
| **Backend Line / Branch Coverage** | **92.04% / 88.49%** | Combined: **91.20%** (821/892 statements, 246/278 branches) |
| **Frontend Line / Branch Coverage** | **91.22% / 82.46%** | Functions: **93.81%**, Statements: **88.96%** |
| **npm Vulnerabilities** | **0** | Fixed 1 critical (`vite`) + 1 high (`source-map-js`) |
| **axe-core WCAG 2.2 AA Violations** | **0** | Main view & Resolve modal (27 passes each; 2 incomplete rules logged) |
| **Bugs Discovered / Fixed / Open** | **26 / 22 / 4** | 22 closed/static-verified, 4 open (`BUG-023`..`BUG-026`) |

## 4. Weighted Quality Score Breakdown (100 Marks)

| Category | Max Weight | Verified Score | Unverified / Deduction Reason |
|---|---:|---:|---|
| Frontend UI/UX | 10 | **9.0** | −0.5 oversized 844 KB `logo.png` & unused template assets; −0.5 two axe `incomplete` warnings + manual zoom/SR/device pending |
| Frontend Functionality | 10 | **9.5** | −0.5 Firefox & WebKit blocked (all Chrome/Edge E2E & 35/35 Vitest pass) |
| Backend API Reliability | 15 | **14.5** | −0.5 `main.py` line coverage 83.96% (500 exception branches untested directly) |
| Database & Memory | 15 | **10.0** | **5.0 unverified:** Live Hindsight v0.10.1 pg0 + TEMPR + container restart persistence BLOCKED (mock contract 100% verified) |
| AI Accuracy & Quality | 15 | **10.5** | **4.5 unverified:** Live Groq `openai/gpt-oss-120b` nondeterministic trials BLOCKED (fallback + mock Groq 100% verified) |
| End-to-End Functionality | 10 | **9.0** | −1.0 Firefox/WebKit & live-service E2E blocked; Chrome/Edge full loops pass |
| Security & Privacy | 10 | **8.0** | −1.5 no auth/RBAC/rate limiting (`BUG-026`); −0.5 `pip-audit`/`bandit` not run |
| Performance | 5 | **4.5** | −0.5 Lighthouse CLI not run & 844 KB `logo.png` (LCP 676 ms, 0% errors up to c=50) |
| Docker & Deployment | 5 | **2.5** | **2.5 unverified:** Runtime `docker compose build/up` & restart persistence BLOCKED (static checks pass) |
| Code Quality | 5 | **4.5** | −0.5 duplicate `src/assets/logo.png` & leftover Vite starter files preserved conservatively |
| **Total** | **100** | **82.0 / 100** | **12.0 marks unverified due to missing Docker/Hindsight/Groq env** (82.0 / 88.0 = **93.2%** of locally verifiable scope) |

## 5. Readiness Assessments

| Target Stage | Status | Basis |
|---|---|---|
| **Hackathon Demonstration** | **CONDITIONALLY READY** | UI, fallback logic, two-stage demo, responsive & a11y verified; confirm live Hindsight + `GROQ_API_KEY` on demo machine before presenting |
| **Local Development** | **READY** | Clean lint (0/0), `tsc -b` (0), Vite build, 0 npm CVEs, isolated 134-test pytest & 35-test Vitest suites |
| **Staging Deployment** | **CONDITIONALLY READY** | Needs Docker runtime build/up verification, live Hindsight persistence test, and live Groq trials |
| **Production Deployment** | **NOT READY** | Needs auth/RBAC/rate limiting, pinned Hindsight image tag, unprivileged Nginx, live DR testing, SAST/CVE CI |
| **Real-World Enterprise Usage** | **NOT READY** | Needs multi-tenant isolation, RBAC, audit trails, retention policies, SLO alerting, and live scale validation |

## 6. Deliverables Index

- [TEST_CASES.csv](./TEST_CASES.csv) | [BUG_REPORT.csv](./BUG_REPORT.csv) | [REQUIREMENTS_TRACEABILITY_MATRIX.csv](./REQUIREMENTS_TRACEABILITY_MATRIX.csv)
- [FRONTEND_TEST_REPORT.md](./FRONTEND_TEST_REPORT.md) | [BACKEND_TEST_REPORT.md](./BACKEND_TEST_REPORT.md) | [DATABASE_TEST_REPORT.md](./DATABASE_TEST_REPORT.md)
- [AI_QUALITY_REPORT.md](./AI_QUALITY_REPORT.md) | [SECURITY_REVIEW.md](./SECURITY_REVIEW.md) | [PERFORMANCE_REPORT.md](./PERFORMANCE_REPORT.md)
- [DOCKER_TEST_REPORT.md](./DOCKER_TEST_REPORT.md) | [REGRESSION_REPORT.md](./REGRESSION_REPORT.md) | [COVERAGE_REPORT.md](./COVERAGE_REPORT.md)
- [PRODUCTION_READINESS_REPORT.md](./PRODUCTION_READINESS_REPORT.md) | [CHANGES_MADE.md](./CHANGES_MADE.md) | [TEST_EXECUTION_GUIDE.md](./TEST_EXECUTION_GUIDE.md)

## 7. Top Remaining Recommendations

1. Run `docker compose up --build -d` on a Docker-enabled host to validate container networking, healthchecks, non-root execution, and `hindsight-data` restart persistence.
2. Execute live `GROQ_API_KEY` trials and live Hindsight v0.10.1 integration tests (against an isolated test bank `oncall-memory-test`) before the hackathon demo.
3. Add authentication, RBAC, and rate limiting (`BUG-026`) before exposing `/api/incidents/resolve` or `/api/seed` publicly.
4. Optimize `frontend/public/logo.png` (844 KB → <50 KB) and delete duplicate `src/assets/logo.png` plus unused Vite template files (`BUG-023`).
5. Add `role="group"` / `role="status"` on the two `Header.tsx` status containers (`BUG-024`).
