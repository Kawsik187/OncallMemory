# Code Coverage Report

## 1. Backend Coverage (`pytest-cov` with `--cov-branch`)
Source: `qa-reports/coverage/backend-coverage.json`  
**Totals:** **Line Coverage: 92.04%** (`821 / 892` statements, target `>= 90%`: **MET**) | **Branch Coverage: 88.49%** (`246 / 278` branches, `30` partial) | **Combined: 91.20%**

| File | Statements | Covered | Line % | Branches | Covered | Branch % | Combined % |
|---|---:|---:|---:|---:|---:|---:|---:|
| `app/__init__.py` | 0 | 0 | 100.00% | 0 | 0 | 100.00% | 100.00% |
| `app/security.py` | 14 | 14 | 100.00% | 6 | 6 | 100.00% | 100.00% |
| `app/agent.py` | 41 | 40 | 97.56% | 6 | 5 | 83.33% | 95.74% |
| `app/models.py` | 116 | 112 | 96.55% | 24 | 19 | 79.17% | 93.57% |
| `app/relevance.py` | 124 | 118 | 95.16% | 48 | 43 | 89.58% | 93.60% |
| `app/config.py` | 36 | 34 | 94.44% | 8 | 7 | 87.50% | 93.18% |
| `app/llm_service.py` | 240 | 226 | 94.17% | 92 | 85 | 92.39% | 93.67% |
| `app/seed_data.py` | 28 | 25 | 89.29% | 6 | 5 | 83.33% | 88.24% |
| `app/hindsight_service.py` | 187 | 163 | 87.17% | 62 | 55 | 88.71% | 87.55% |
| `app/main.py` | 106 | 89 | 83.96% | 26 | 21 | 80.77% | 83.33% |

*(No source files were excluded from `app/` coverage, and no assertions were weakened.)*

## 2. Frontend Coverage (`@vitest/coverage-v8`)
Source: `qa-reports/coverage/frontend/coverage-summary.json`  
**Totals:** **Lines: 91.22%** (`364 / 399`, target `>= 85%`: **MET**) | **Statements: 88.96%** (`387 / 435`) | **Functions: 93.81%** (`91 / 97`) | **Branches: 82.46%** (`395 / 479`)

| File | Lines % | Statements % | Functions % | Branches % |
|---|---:|---:|---:|---:|
| `src/components/Header.tsx` | 100.00% | 100.00% | 100.00% | 100.00% |
| `src/components/ComparisonView.tsx` | 100.00% | 100.00% | 100.00% | 94.59% |
| `src/components/IncidentInputForm.tsx` | 100.00% | 96.87% | 100.00% | 97.43% |
| `src/components/ReflectView.tsx` | 100.00% | 100.00% | 100.00% | 88.46% |
| `src/components/HindsightRecallView.tsx` | 100.00% | 100.00% | 100.00% | 71.73% |
| `src/components/RecommendationView.tsx` | 100.00% | 100.00% | 100.00% | 62.50% |
| `src/api.ts` | 93.33% | 88.73% | 100.00% | 81.35% |
| `src/App.tsx` | 91.32% | 89.50% | 87.87% | 81.06% |
| `src/components/ResolveModal.tsx` | 82.41% | 80.19% | 90.00% | 74.68% |

*(Only `src/main.tsx` bootstrap mount and type-only `src/types.ts` are excluded from Vitest coverage config.)*
