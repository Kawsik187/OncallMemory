# Defensive Security & Privacy Review

*(Scope: defensive configuration review, static inspection, and safe unit/mock tests only. No exploitation, external scanning, or credential attacks performed.)*

## 1. Findings Fixed During QA
| ID | Severity | Finding | Fix Verified |
|---|---|---|---|
| `BUG-001` | P0 | Hardcoded `BANK_ID` + unguarded `clear_bank()` risked wiping production memory | Env-driven `BANK_ID` + protected-bank refusal guard in `hindsight_service.py` |
| `BUG-012` | P1 | `CORSMiddleware` used `allow_origins=["*"]` with `allow_credentials=True` | Configurable `CORS_ORIGINS` (safe local defaults) and `allow_credentials=False` |
| `BUG-012` | P1 | Raw exception text (`detail=str(e)`) returned on HTTP `500` | Generic safe error messages returned; full trace logged server-side only |
| `BUG-012` | P1 | Missing HTTP security headers & request body size limit | Added `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `CSP`, and 1 MiB cap (`413`) incl. chunked bodies |
| `BUG-014` | P1 | Incident logs/secrets logged raw at `INFO` and forwarded unredacted to Groq | Added `backend/app/security.py` redacting API keys (`gsk_`, `sk-`, `AKIA`, `AIza`, `gh*`, `xox*`), Bearer/Basic auth, JWTs, URL creds, private keys, password assignments |
| `BUG-015` | P2 | Unbounded input payloads & pipe/newline injection into canonical memory strings | Added Pydantic `max_length` caps, non-empty validators, and `_sanitize_memory_field()` |
| `BUG-018` | P1 | `npm audit`: 1 critical (`vite 8.3.0-8.3.6`) + 1 high (`source-map-js 1.0.0-1.2.1`) | Upgraded via `npm audit fix`; verified **0 vulnerabilities** |
| `BUG-011` | P2 | Template placeholder `GROQ_API_KEY=your_groq_api_key_here` treated as configured | Added `is_secret_configured()` |
| `BUG-020` | P2 | Root `Dockerfile` & `backend/Dockerfile` ran as `root` | Created non-root `appuser` in final stage; updated `.dockerignore` to exclude `.env`, `tests`, `qa-reports` |
| Prompt Injection | P2 | Incident logs/memories interpolated without untrusted-data framing | Wrapped in `<INCIDENT_DATA>` / `<HISTORICAL_MEMORIES>` delimiters with system guard |

## 2. Frontend XSS & Bundle Secret Check
- React renders all AI recommendations, citations, recalled memories, and error logs strictly as escaped text nodes (`dangerouslySetInnerHTML` is NOT used anywhere in `frontend/src`).
- No `.env` file exists in the repository; no API keys are embedded in `frontend/dist`.

## 3. Open Architectural / Product Security Decisions
1. **Authentication, RBAC & Rate Limiting (`BUG-026`, P2 — Architectural):** All endpoints including mutating `POST /api/incidents/resolve` and `POST /api/seed` are unauthenticated and unthrottled. Acceptable for a local hackathon demo; **mandatory blocker** before public internet or enterprise deployment (add OIDC/JWT auth, RBAC protecting `/api/seed`, and reverse-proxy/app rate limiting).
2. **`hindsight_url` Exposure in `/api/health` (P3):** Currently returned per README API spec; consider hiding internal service topology URLs on unauthenticated public health endpoints.
3. **Unprivileged Frontend Nginx (`BUG-025`, P3):** `frontend/Dockerfile` uses `nginx:alpine` (root master process on port 80). Migrate to `nginxinc/nginx-unprivileged:alpine` on port `8080` for Kubernetes/enterprise hardening.
4. **Python Supply-Chain Scanning (`NOT RUN`):** `pip-audit` and `bandit` were not installed locally; add both to CI.
5. **Data Retention & Incident Privacy Policy:** Define bank retention windows, GDPR/PII scrubbing rules, and encryption-at-rest requirements for `hindsight-data` volume in production.
6. **External `fonts.googleapis.com` Dependency:** CSP permits Google Fonts stylesheets/fonts; consider self-hosting Inter & JetBrains Mono for air-gapped or strict-privacy deployments.
