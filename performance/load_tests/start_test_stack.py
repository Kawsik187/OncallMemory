"""
Starts an isolated local full-stack environment for Playwright E2E & load testing:
- Mock Hindsight v0.10.1 HTTP API on 127.0.0.1:18888 (disposable in-memory bank 'oncall-memory-test')
- OncallMemory FastAPI + built React UI on 127.0.0.1:18000

Never touches port 8888, port 8000, live Groq APIs, or production 'oncall-memory'.
"""
from __future__ import annotations

import os
import sys
import threading
import time
from pathlib import Path
import uvicorn

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

MOCK_PORT = int(os.getenv("MOCK_HINDSIGHT_PORT", "18888"))
APP_PORT = int(os.getenv("TEST_APP_PORT", "18000"))
TEST_BANK = "oncall-memory-test"

os.environ["BANK_ID"] = TEST_BANK
os.environ["HINDSIGHT_URL"] = f"http://127.0.0.1:{MOCK_PORT}"
os.environ["GROQ_API_KEY"] = ""
os.environ["ALLOW_PROTECTED_BANK_CLEAR"] = "false"
os.environ["CORS_ORIGINS"] = f"http://127.0.0.1:{APP_PORT},http://localhost:{APP_PORT},http://127.0.0.1:5173,http://localhost:5173"

from tests.mock_hindsight import create_mock_hindsight_app  # noqa: E402
import app.main as main_mod  # noqa: E402


def main() -> None:
    mock_app, _store = create_mock_hindsight_app()
    mock_config = uvicorn.Config(mock_app, host="127.0.0.1", port=MOCK_PORT, log_level="warning")
    mock_server = uvicorn.Server(mock_config)
    mock_thread = threading.Thread(target=mock_server.run, daemon=True)
    mock_thread.start()

    # Wait briefly for mock Hindsight to bind
    for _ in range(50):
        if mock_server.started:
            break
        time.sleep(0.05)

    print(f"[test-stack] Mock Hindsight listening on http://127.0.0.1:{MOCK_PORT} (bank={TEST_BANK})", flush=True)
    print(f"[test-stack] OncallMemory app listening on http://127.0.0.1:{APP_PORT}", flush=True)
    uvicorn.run(main_mod.app, host="127.0.0.1", port=APP_PORT, log_level="warning")


if __name__ == "__main__":
    main()
