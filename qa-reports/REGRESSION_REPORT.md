# Regression Report

## 1. Initial Baseline vs. Final Post-Fix Comparison
| Suite / Check | Initial Baseline | Post-Fix Intermediate | Final Regression |
|---|---:|---:|---:|
| Backend `compileall` | PASS (exit 0) | PASS (exit 0) | **PASS (exit 0)** |
| Backend `pytest` | 5/5 safe subset (`test_agent`/`test_scenarios` withheld due to `BUG-001` wipe risk!) | 125/134 (caught `BUG-009` Redis order, `BUG-010` 405→404, `conftest` patch, httpx `raw_path`) | **134/134 PASS (3.56s)** |
| Backend Line / Branch Coverage | Not measured | 91% combined | **92.04% line / 88.49% branch** |
| Frontend `npm run lint` (`oxlint`) | **FAIL** (4 errors, 2 warnings) | PASS (0 errors, 2 warnings) | **PASS (0 errors, 0 warnings)** |
| Frontend `npx tsc -b` | PASS | PASS | **PASS** |
| Frontend `npm run build` | PASS (989ms) | PASS (1.46s) | **PASS (654ms)** |
| Frontend `npm audit` | 2 vulns (1 critical, 1 high) | — | **0 vulnerabilities** |
| Frontend Vitest + RTL | None existed | 31/32 (1 stale-guard test matched disabled button) | **35/35 PASS** |
| Frontend Line / Branch Coverage | None existed | 74.68% lines | **91.22% line / 82.46% branch** |
| Playwright Chrome + Edge | None existed | 14/16 (2 Flow 2&3 strict-mode selector issues) | **16/16 executed PASS** |
| Responsive Matrix (16 viewports) | Not tested | — | **16/16 zero overflow** |
| axe-core WCAG 2.2 AA | Not tested | — | **0 violations (main & modal)** |
| Local Load Test (1–50 users) | Not tested | — | **25/25 tiers, 0.0% errors** |

## 2. Defect Retest Summary
- **22 defects fixed / static verified (`BUG-001`–`BUG-022`):**
  - 21 retested and confirmed `PASS` via automated regression tests / manual diff.
  - 1 (`BUG-020`, Docker/Nginx configs) statically verified; runtime retest `BLOCKED` pending Docker daemon.
- **4 open items (`BUG-023`–`BUG-026`):** Non-blocking P3 polish/assets (`BUG-023`, `BUG-024`, `BUG-025`) and enterprise architectural item (`BUG-026`: auth/RBAC/rate limiting).

## 3. Regressions Introduced
**None.** All existing features, dark red/emerald branding, Pydantic response schemas (with strictly backward-compatible optional fields), and workflows remain intact and verified.
