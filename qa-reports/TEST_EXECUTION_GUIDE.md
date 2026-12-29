# Test Execution Guide

All commands below use Windows PowerShell 5.1 syntax (semicolon separators, no `&&`).

## 1. Safe Backend Unit, Contract, AI & Security Tests (134 tests)
Strictly isolated to in-memory `MockHindsightStore` (`oncall-memory-test`) with no live Groq calls.
```powershell
cd C:\Users\ACER\Downloads\OncallMemory-main\OncallMemory-main\backend
python -m pip install -r requirements-dev.txt
python -m compileall -q app
python -m pytest tests -v -o pythonpath=. --cov=app --cov-branch --cov-report=term-missing
```

## 2. Frontend Lint, Type-Check, Build & Vitest/RTL Suite (35 tests)
```powershell
cd C:\Users\ACER\Downloads\OncallMemory-main\OncallMemory-main\frontend
npm ci
npm run lint
npx tsc -b
npm run build
npm run test:coverage
npm audit
```

## 3. Isolated Full-Stack E2E, Responsive & Accessibility Tests (Playwright)
Terminal 1 — Start isolated test stack (`127.0.0.1:18888` mock Hindsight + `127.0.0.1:18000` app):
```powershell
python C:\Users\ACER\Downloads\OncallMemory-main\OncallMemory-main\performance\load_tests\start_test_stack.py
```

Terminal 2 — Run Playwright on Chrome & Microsoft Edge:
```powershell
cd C:\Users\ACER\Downloads\OncallMemory-main\OncallMemory-main\frontend
npx playwright test
```

## 4. Controlled Local Load Test (1–50 Concurrent Users)
While Terminal 1 (`start_test_stack.py`) is running:
```powershell
python C:\Users\ACER\Downloads\OncallMemory-main\OncallMemory-main\performance\load_tests\run_load_test.py
```
Results are saved to `performance/reports/load_test_results.json`. Stop Terminal 1 with `Ctrl+C` when done.

## 5. Combined Safe Automated Run (One-Shot)
```powershell
$root = "C:\Users\ACER\Downloads\OncallMemory-main\OncallMemory-main"
Set-Location "$root\backend"; python -m compileall -q app; python -m pytest tests -q -o pythonpath=.
Set-Location "$root\frontend"; npx tsc -b; npm run lint; npm run build; npm test
```

## 6. Live Integration Checks (Run Only With Dedicated Test Bank & Credentials)
- Never run destructive scripts against production `BANK_ID=oncall-memory`.
- Set `BANK_ID=oncall-memory-test`, `HINDSIGHT_URL=http://localhost:8888`, and `GROQ_API_KEY=<your-key>` only when executing authorized live staging checks.
