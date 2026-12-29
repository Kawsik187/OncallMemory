import concurrent.futures
import httpx
import pytest
import app.main as main_mod
import app.agent as agent_mod


def test_health_endpoint_connected(api_client, monkeypatch):
    monkeypatch.setattr(main_mod, "HINDSIGHT_ENABLED", True)
    resp = api_client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "online"
    assert data["bank_id"] == "oncall-memory-test"
    assert data["hindsight_connected"] is True
    assert data["groq_configured"] is False
    assert "connected" in data["hindsight_status"].lower()


def test_health_endpoint_hindsight_offline(api_client, mock_store, monkeypatch):
    monkeypatch.setattr(main_mod, "HINDSIGHT_ENABLED", True)
    mock_store.fail_mode = lambda m, p: httpx.Response(503, json={"error": "down"})
    resp = api_client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "online"
    assert data["hindsight_connected"] is False
    assert "unavailable" in data["hindsight_status"].lower()


def test_health_endpoint_ignores_placeholder_groq_key(api_client, monkeypatch):
    monkeypatch.setattr(main_mod, "GROQ_API_KEY", "your_groq_api_key_here")
    resp = api_client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["groq_configured"] is False


def test_presets_endpoint_schema_and_count(api_client):
    resp = api_client.get("/api/presets")
    assert resp.status_code == 200
    presets = resp.json()["presets"]
    assert len(presets) == 9
    ids = {p["id"] for p in presets}
    assert "demo-late-shipment-1" in ids
    assert "demo-late-shipment-2" in ids
    assert "demo-false-alarm" in ids
    for p in presets:
        assert p["incident"]["title"].strip()
        assert p["incident"]["service"].strip()


def test_analyze_endpoint_valid_and_metadata(api_client, seeded_bank):
    resp = api_client.post("/api/incidents/analyze", json={
        "title": "Database Connection Pool Exhausted",
        "service": "order-service",
        "description": "High latency",
        "symptoms": "Pool at 100%",
        "error_logs": "HikariPool-1 timeout",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["hindsight_available"] is True
    assert data["is_fallback"] is True
    assert data["model_used"] == "deterministic-fallback"
    assert data["recommendation"]["confidence"] == "high"
    assert len(data["recalled_memories"]) >= 1


def test_analyze_endpoint_unexpected_fields_ignored(api_client):
    resp = api_client.post("/api/incidents/analyze", json={
        "title": "Test",
        "service": "svc-x",
        "extra_unexpected_field": "ignored",
    })
    assert resp.status_code == 200


@pytest.mark.parametrize("payload", [
    {},
    {"title": "Only title"},
    {"service": "only-service"},
    {"title": "   ", "service": "svc"},
    {"title": "ok", "service": "   "},
    {"title": 123, "service": "svc"},
    {"title": None, "service": "svc"},
])
def test_analyze_endpoint_validation_422(api_client, payload):
    resp = api_client.post("/api/incidents/analyze", json=payload)
    assert resp.status_code == 422


def test_analyze_endpoint_malformed_json(api_client):
    resp = api_client.post(
        "/api/incidents/analyze",
        content=b"{not valid json",
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 422


def test_compare_endpoint(api_client, seeded_bank):
    resp = api_client.post("/api/incidents/compare", json={
        "title": "Redis Eviction Spike & Cache Miss Storm",
        "service": "session-cache",
        "description": "maxmemory reached",
        "symptoms": "eviction spike",
        "error_logs": "OOM command not allowed",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["with_memory"]["confidence"] == "high"
    assert data["without_memory"]["confidence"] == "low"
    assert data["hindsight_available"] is True
    assert data["is_fallback"] is True
    assert "worked" in data["contrast_summary"].lower()


def test_resolve_endpoint_success(api_client):
    resp = api_client.post("/api/incidents/resolve", json={
        "title": "Search Timeout",
        "service": "search-api",
        "root_cause": "Missing timeout",
        "fix": "Set 2s client timeout",
        "outcome": "WORKED",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["bank_id"] == "oncall-memory-test"
    assert "FIX (WORKED): Set 2s client timeout" in data["retained_content"]


def test_resolve_endpoint_returns_503_when_hindsight_down(api_client, mock_store):
    mock_store.fail_mode = lambda m, p: httpx.Response(503, json={"error": "down"}) if p.endswith("/memories") else None
    resp = api_client.post("/api/incidents/resolve", json={
        "title": "Search Timeout",
        "service": "search-api",
        "root_cause": "Missing timeout",
        "fix": "Set 2s client timeout",
        "outcome": "WORKED",
    })
    assert resp.status_code == 503
    data = resp.json()
    assert data["success"] is False
    assert "detail" in data


def test_resolve_endpoint_invalid_outcome_422(api_client):
    resp = api_client.post("/api/incidents/resolve", json={
        "title": "T",
        "service": "S",
        "root_cause": "R",
        "fix": "F",
        "outcome": "PARTIAL",
    })
    assert resp.status_code == 422


def test_reflect_endpoint(api_client, seeded_bank):
    resp = api_client.post("/api/incidents/reflect", json={
        "title": "Database Connection Pool Exhausted",
        "service": "order-service",
        "description": "pool saturated",
        "symptoms": "p99 spike",
        "error_logs": "HikariPool-1 timeout",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["hindsight_available"] is True
    assert data["is_fallback"] is True
    assert len(data["reflection"]["prevention_runbook"]) >= 3


def test_seed_endpoint_success_and_503_when_down(api_client, mock_store):
    resp = api_client.post("/api/seed")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 12
    assert data["retained"] == 12
    assert data["failed"] == 0

    mock_store.fail_mode = lambda m, p: httpx.Response(503, json={"error": "offline"})
    resp_down = api_client.post("/api/seed")
    assert resp_down.status_code == 503
    assert resp_down.json()["retained"] == 0
    assert resp_down.json()["failed"] == 12


@pytest.mark.parametrize("method,path", [
    ("POST", "/api/health"),
    ("DELETE", "/api/presets"),
    ("GET", "/api/incidents/analyze"),
    ("GET", "/api/incidents/compare"),
    ("GET", "/api/incidents/resolve"),
    ("GET", "/api/incidents/reflect"),
    ("GET", "/api/seed"),
])
def test_wrong_http_method_returns_405(api_client, method, path):
    resp = api_client.request(method, path)
    assert resp.status_code == 405


def test_unknown_api_endpoint_returns_404(api_client):
    resp = api_client.get("/api/does-not-exist")
    assert resp.status_code == 404


def test_internal_exception_masked_on_500(api_client, monkeypatch):
    def boom(_inc):
        raise RuntimeError("SECRET_DB_PASSWORD=super_secret_token")

    monkeypatch.setattr(agent_mod.agent, "analyze", boom)
    resp = api_client.post("/api/incidents/analyze", json={"title": "A", "service": "svc"})
    assert resp.status_code == 500
    assert "SECRET_DB_PASSWORD" not in resp.text
    assert "super_secret_token" not in resp.text


def test_concurrent_api_requests_safe(api_client, seeded_bank):
    def hit(i: int):
        return api_client.post("/api/incidents/analyze", json={
            "title": f"Concurrent alert {i}",
            "service": "order-service",
            "description": "pool exhaustion",
            "symptoms": "timeout",
            "error_logs": "HikariPool-1",
        }).status_code

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        statuses = list(ex.map(hit, range(20)))
    assert all(s == 200 for s in statuses)


def test_unicode_roundtrip_via_api(api_client):
    resolve = api_client.post("/api/incidents/resolve", json={
        "title": "உள்நுழைவு பிழை",
        "service": "login-service",
        "root_cause": "தரவுத்தளம் இணைப்பு தீர்ந்துவிட்டது",
        "fix": "இணைப்புக் குளத்தை மறுசீரமைக்கவும்",
        "outcome": "WORKED",
    })
    assert resolve.status_code == 200
    analyze = api_client.post("/api/incidents/analyze", json={
        "title": "உள்நுழைவு பிழை",
        "service": "login-service",
        "description": "தரவுத்தளம்",
        "symptoms": "பிழை",
        "error_logs": "",
    })
    assert analyze.status_code == 200
    assert analyze.json()["recommendation"]["confidence"] == "high"
