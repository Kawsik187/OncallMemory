"""
Pytest configuration and strict isolation fixtures.
Guarantees NO test ever connects to port 8888, calls live Groq APIs,
or deletes/modifies the production 'oncall-memory' bank.
"""
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any
import pytest
from fastapi.testclient import TestClient

# Ensure backend root is importable
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Force isolated test bank BEFORE importing app modules
os.environ["BANK_ID"] = "oncall-memory-test"
os.environ["GROQ_API_KEY"] = ""
os.environ["HINDSIGHT_URL"] = "http://mock-hindsight.local"
os.environ["ALLOW_PROTECTED_BANK_CLEAR"] = "false"

import app.config as config_mod
import app.hindsight_service as hs_mod
import app.llm_service as llm_mod
import app.agent as agent_mod
import app.seed_data as seed_mod
import app.main as main_mod
from tests.mock_hindsight import MockHindsightStore

TEST_BANK_ID = "oncall-memory-test"


@pytest.fixture
def mock_store() -> MockHindsightStore:
    return MockHindsightStore()


@pytest.fixture(autouse=True)
def isolate_services(monkeypatch: pytest.MonkeyPatch, mock_store: MockHindsightStore):
    """Automatically isolates every test to an in-memory mock Hindsight bank and no live Groq key."""
    isolated_hs = hs_mod.HindsightService(
        base_url="http://mock-hindsight.local",
        api_key="test-token-not-real",
        bank_id=TEST_BANK_ID,
        transport=mock_store.transport(),
        allow_protected_clear=False,
        allow_writes=True,
    )
    isolated_llm = llm_mod.LLMService(api_key="", model="openai/gpt-oss-120b")

    # Legacy tests exercise the in-memory mock loop explicitly; production defaults
    # in app.config remain SUBMISSION_MODE=True, ALLOW_BANK_WRITES=False, ALLOW_REMOTE_LLM=False.
    monkeypatch.setattr(config_mod, "BANK_ID", TEST_BANK_ID)
    monkeypatch.setattr(config_mod, "GROQ_API_KEY", "")
    monkeypatch.setattr(main_mod, "GROQ_API_KEY", "")
    monkeypatch.setattr(hs_mod, "SUBMISSION_MODE", False)
    monkeypatch.setattr(agent_mod, "SUBMISSION_MODE", False)
    monkeypatch.setattr(agent_mod, "ALLOW_BANK_WRITES", True)
    monkeypatch.setattr(main_mod, "SUBMISSION_MODE", False)
    monkeypatch.setattr(main_mod, "ALLOW_BANK_WRITES", True)
    monkeypatch.setattr(llm_mod, "ALLOW_REMOTE_LLM", True)
    monkeypatch.setattr(hs_mod, "hindsight_service", isolated_hs)
    monkeypatch.setattr(agent_mod, "hindsight_service", isolated_hs)
    monkeypatch.setattr(seed_mod, "hindsight_service", isolated_hs)
    monkeypatch.setattr(main_mod, "hindsight_service", isolated_hs)
    monkeypatch.setattr(llm_mod, "llm_service", isolated_llm)
    monkeypatch.setattr(agent_mod, "llm_service", isolated_llm)

    yield isolated_hs
    isolated_hs.close()


@pytest.fixture
def seeded_bank(isolate_services):
    """Seeds the disposable isolated test bank with the 12 canonical incidents."""
    result = seed_mod.seed_hindsight_bank()
    assert result["bank_id"] == TEST_BANK_ID
    assert result["retained"] == result["total"]
    return result


@pytest.fixture
def api_client() -> TestClient:
    return TestClient(main_mod.app)


def make_fake_groq_client(content: Any = None, exc: Exception | None = None, empty_choices: bool = False):
    """Builds a minimal fake Groq client for deterministic LLM unit tests."""
    calls: list[dict] = []

    def create(**kwargs):
        calls.append(kwargs)
        if exc is not None:
            raise exc
        if empty_choices:
            return SimpleNamespace(choices=[])
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
        )

    completions = SimpleNamespace(create=create)
    chat = SimpleNamespace(completions=completions)
    client = SimpleNamespace(chat=chat, calls=calls)
    return client
