# Performance & Load Test Report

## 1. Test Environment & Limitations
- **Host:** Windows workstation, single Uvicorn worker, local loopback (`127.0.0.1:18000`).
- **External Providers:** Mocked local HTTP Hindsight (`127.0.0.1:18888`, seeded with 12 records) + deterministic fallback (no live Groq latency).
- **Important Limitation:** Live Groq LLM inference and real Hindsight pg0/embedding/reranking latency are **NOT** included here and must be measured separately once deployed.

## 2. Frontend Bundle & Browser Performance (Chrome, Local Production Build)
| Metric | Measured | Target | Status |
|---|---:|---:|---|
| `dist/index.html` | 1,081 bytes | — | Info |
| `dist/assets/index-*.css` | 51,667 bytes (~8.4 KB gzip) | — | Good |
| `dist/assets/index-*.js` | 292,584 bytes (~85.4 KB gzip) | — | Good |
| `dist/logo.png` (1024×1024 RGBA) | **844,832 bytes** | < 50 KB | **Needs Optimization (`BUG-023`)** |
| DOMContentLoaded | 437 ms | — | Good |
| Load Event | 440 ms | — | Good |
| First Paint (FP) | 460 ms | — | Good |
| First Contentful Paint (FCP) | 608 ms | < 1,800 ms | PASS |
| Largest Contentful Paint (LCP) | **676 ms** | < 2,500 ms | **PASS** (3.7× under target) |

*(Source: `qa-reports/test-results/browser-perf.json`. Lighthouse CLI full audit: **NOT RUN**.)*

## 3. Controlled Backend Load Test (`performance/reports/load_test_results.json`)
Concurrency ramp: `1, 5, 10, 25, 50` concurrent workers × `4` requests each (**0.0% errors across all 25 runs**).

| Endpoint | c=1 avg / p95 | c=10 p95 / rps | c=25 p95 / rps | c=50 avg / p95 / p99 / rps | Errors |
|---|---:|---:|---:|---:|---:|
| `GET /api/health` | 7.72 / 21.53 ms | 70.50 ms / 210.8 | 116.14 ms / 256.6 | 128.51 / **233.73** / 331.43 ms / 266.5 | **0.0%** |
| `GET /api/presets` | 5.86 / 14.53 ms | 29.55 ms / 478.7 | 36.33 ms / 548.2 | 48.76 / 118.79 / 132.03 ms / 507.6 | **0.0%** |
| `POST /api/incidents/analyze` | 10.07 / 23.53 ms | 64.40 ms / 172.8 | 182.70 ms / 169.0 | 239.41 / 347.55 / 376.68 ms / 176.9 | **0.0%** |
| `POST /api/incidents/compare` | 10.74 / 27.25 ms | 88.01 ms / 153.5 | 195.01 ms / 175.0 | 354.77 / 803.51 / 869.90 ms / 117.3 | **0.0%** |
| `POST /api/incidents/reflect` | 10.25 / 25.97 ms | 61.86 ms / 181.9 | 162.87 ms / 171.0 | 208.80 / 351.64 / 492.35 ms / 187.8 | **0.0%** |

## 4. Target Comparison & Notes
- `GET /api/health` p95 < 300 ms: **PASS** even at 50 concurrent users (233.73 ms)!
- Connection pooling (`httpx.Client` reuse in `hindsight_service.py`) eliminated per-request TCP handshake overhead.
- No crashes, no timeouts, no duplicate submissions (`AbortController` + loading button disabling).
- **Optimization Backlog:**
  1. Resize & compress `frontend/public/logo.png` from 1024×1024 (844 KB) to 128×128 WebP/PNG (< 20 KB) and delete duplicate `src/assets/logo.png` (`BUG-023`).
  2. Remove unused Vite starter files (`App.css`, `hero.png`, `react.svg`, `vite.svg`, `favicon.svg`, `icons.svg`).
  3. Benchmark live Groq TTFB/total latency and live Hindsight TEMPR latency separately in staging.
  4. Run multiple Uvicorn workers or async `httpx.AsyncClient` if high concurrency is expected in production.
