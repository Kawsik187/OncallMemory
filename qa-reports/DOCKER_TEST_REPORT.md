# Docker & Deployment Test Report

## 1. Environment Limitation
- **Docker CLI / Daemon:** **NOT INSTALLED** on this Windows workstation (`docker` absent from PATH and `C:\Program Files\Docker\Docker\resources\bin\docker.exe` does not exist).
- Therefore:
  - **Runtime tests** (`docker compose config`, `docker compose build`, `docker compose up`, container restart persistence, live container healthchecks, container networking): **BLOCKED**.
  - **Static configuration audits & fixes**: **COMPLETED & VERIFIED**.

## 2. Static Audit Results & Fixes Applied
| File | Finding | Fix Applied | Static Status |
|---|---|---|---|
| `frontend/nginx.conf` | Proxied `/api/` to wrong hostname `http://backend:8000/api/` (Compose service is `incident-agent`); missing security headers, gzip, body limit, asset cache | Updated upstream to `http://incident-agent:8000/api/`, added CSP/nosniff/XFO/Referrer/Permissions headers, `client_max_body_size 1m`, gzip, 1-year immutable caching for `/assets/`, proxy timeouts | **PASS** |
| `docker-compose.yml` | No `hindsight` healthcheck; `depends_on` lacked `condition: service_healthy`; `env_file: .env` crashed if `.env` absent; unpinned `:latest` noted; `CORS_ORIGINS` missing | Added `hindsight` healthcheck, `condition: service_healthy`, `env_file: {path: .env, required: false}`, `CORS_ORIGINS` default, documented `docker volume create hindsight-data` prerequisite and `:latest` pinning note | **PASS** (YAML valid) |
| `Dockerfile` (root) | Ran final stage as `root`; `npm ci \|\| npm install` masked broken lockfiles | Created non-root `appuser:appgroup`, switched to `USER appuser`, strict `npm ci`, chown copies | **PASS** |
| `backend/Dockerfile` | Ran as `root`; no `HEALTHCHECK` | Added non-root `appuser:appgroup` and `/api/health` `HEALTHCHECK` | **PASS** |
| `frontend/Dockerfile` | `npm ci \|\| npm install` masked lockfile drift; no `HEALTHCHECK`; Nginx master runs as root | Strict `npm ci`, added `HEALTHCHECK`; logged unprivileged Nginx migration (`BUG-025`, P3) | **PASS** (note `non_root=False`) |
| `.dockerignore` | Did not exclude `qa-reports`, `performance`, `backend/tests`, `frontend/tests`, `*.env.local` | Added exclusions to prevent test artifacts/secrets leaking into build context | **PASS** |
| `.env.example` | Missing `HOST`, `PORT`, `CORS_ORIGINS`, `ALLOW_PROTECTED_BANK_CLEAR` | Added documented defaults with zero real credentials | **PASS** |

## 3. Commands to Execute on a Docker-Enabled Host
```powershell
# 1. Create persistent external volume once
docker volume create hindsight-data

# 2. Validate merged Compose config
docker compose -p oncall-qa-test config

# 3. Build and launch isolated test stack (adjust ports if 8000/8888 busy)
docker compose -p oncall-qa-test up --build -d

# 4. Verify container health and networking
docker compose -p oncall-qa-test ps
curl.exe -sf http://localhost:8000/api/health

# 5. Persistence test (use isolated BANK_ID=oncall-memory-test, never wipe production)
docker compose -p oncall-qa-test restart hindsight incident-agent
# Re-verify retained synthetic record is recalled after restart
```
