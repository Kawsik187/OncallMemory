import httpx
import app.config as config_mod
from app.llm_service import LLMService
from app.models import IncidentInput
from tests.conftest import make_fake_groq_client


def test_both_groq_and_hindsight_unavailable_remains_stable(api_client, mock_store, monkeypatch):
    mock_store.fail_mode = lambda m, p: httpx.Response(503, json={"error": "offline"})
    failing_llm = LLMService(api_key="gsk_fake_key_999999999")
    failing_llm._client = make_fake_groq_client(exc=ConnectionError("Groq unreachable"))

    import app.agent as agent_mod
    monkeypatch.setattr(agent_mod, "llm_service", failing_llm)

    inc = {"title": "Payment 500 spike", "service": "payment-service", "description": "errors", "symptoms": "500s", "error_logs": "timeout"}

    a = api_client.post("/api/incidents/analyze", json=inc)
    assert a.status_code == 200
    body_a = a.json()
    assert body_a["hindsight_available"] is False
    assert body_a["is_fallback"] is True
    assert body_a["model_used"] == "deterministic-fallback"
    assert body_a["recommendation"]["confidence"] == "low"

    c = api_client.post("/api/incidents/compare", json=inc)
    assert c.status_code == 200
    body_c = c.json()
    assert body_c["hindsight_available"] is False
    assert "unavailable" in body_c["contrast_summary"].lower()
    assert "no memory advantage" in body_c["contrast_summary"].lower()

    r = api_client.post("/api/incidents/reflect", json=inc)
    assert r.status_code == 200
    body_r = r.json()
    assert body_r["hindsight_available"] is False
    assert body_r["is_fallback"] is True


def test_config_helpers_handle_invalid_inputs():
    assert config_mod._parse_port("not-a-port", 8000) == 8000
    assert config_mod._parse_port("99999", 8000) == 8000
    assert config_mod._parse_port("0", 8000) == 8000
    assert config_mod._parse_port("8080", 8000) == 8080

    assert config_mod.is_secret_configured("") is False
    assert config_mod.is_secret_configured("your_groq_api_key_here") is False
    assert config_mod.is_secret_configured("your_hindsight_api_key_here") is False
    assert config_mod.is_secret_configured("abc") is False
    assert config_mod.is_secret_configured("gsk_real_looking_key_value") is True

    defaults = ["http://localhost:5173"]
    assert "http://localhost:5173" in config_mod._parse_list("", defaults)
    assert config_mod._parse_list("https://a.example, https://b.example", defaults) == [
        "https://a.example",
        "https://b.example",
    ]


def test_fallback_recommendation_covers_all_symptom_heuristics():
    svc = LLMService(api_key="")
    cases = [
        ("Elasticsearch CircuitBreakingException", "search", "parent breaker", "elasticsearch"),
        ("Postgres Pool Exhaustion", "db-api", "HikariPool-1", "connection pool"),
        ("Container OOMKilled", "worker", "Exit Code 137", "memory"),
        ("SSL handshake failed", "ingress", "certificate verify failed", "certificate"),
        ("Redis eviction storm", "cache", "OOM command not allowed maxmemory", "redis"),
        ("504 Gateway Timeout", "gateway", "DNS timeout", "timeout"),
        ("HTTP 500 after deploy", "orders", "column missing migration", "deployment"),
        ("Disk space full", "logger", "no space left on device", "saturation"),
    ]
    for title, service, logs, kw in cases:
        rec, _, is_fb, _ = svc.generate_recommendation_with_meta(
            IncidentInput(title=title, service=service, error_logs=logs), []
        )
        assert is_fb is True
        assert rec.confidence == "low"
        assert kw in (rec.likely_root_cause + " " + rec.recommended_fix).lower()
