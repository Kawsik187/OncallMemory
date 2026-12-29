import httpx
from app.security import redact_sensitive_text, safe_log_preview
from app.hindsight_service import HindsightService


def test_redact_sensitive_text_all_patterns():
    raw = (
        "gsk_AbCdEfGhIjKlMnOpQrSt1234 "
        "sk-1234567890abcdefghijklmnop "
        "AKIAIOSFODNN7EXAMPLE "
        "AIzaSyDaGmA-1234567890abcdef "
        "Authorization: Bearer my.secret.tokenvalue "
        "password=SuperSecretValue123 "
        "postgres://admin:DBPass999@db.internal:5432/prod "
        "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U "
        "-----BEGIN PRIVATE KEY-----\nMIIEvgIBADANBgkqhkiG\n-----END PRIVATE KEY-----"
    )
    redacted = redact_sensitive_text(raw)
    for secret in [
        "gsk_AbCdEfGhIjKlMnOpQrSt1234",
        "sk-1234567890abcdefghijklmnop",
        "AKIAIOSFODNN7EXAMPLE",
        "AIzaSyDaGmA-1234567890abcdef",
        "my.secret.tokenvalue",
        "SuperSecretValue123",
        "DBPass999",
        "MIIEvgIBADANBgkqhkiG",
        "dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U",
    ]:
        assert secret not in redacted


def test_safe_log_preview_truncates_and_strips_newlines():
    preview = safe_log_preview("line1\nline2 " + ("a" * 300), max_len=50)
    assert "\n" not in preview
    assert preview.endswith("...[truncated]")


def test_security_headers_present_on_api_responses(api_client):
    resp = api_client.get("/api/health")
    assert resp.status_code == 200
    assert resp.headers.get("x-content-type-options") == "nosniff"
    assert resp.headers.get("x-frame-options") == "DENY"
    assert resp.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert "default-src 'self'" in (resp.headers.get("content-security-policy") or "")
    assert "permissions-policy" in resp.headers


def test_cors_does_not_allow_wildcard_with_credentials(api_client):
    resp = api_client.options(
        "/api/health",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert resp.headers.get("access-control-allow-origin") != "*"
    assert resp.headers.get("access-control-allow-origin") != "https://evil.example"
    assert resp.headers.get("access-control-allow-credentials") != "true"


def test_cors_allows_configured_local_origin(api_client):
    resp = api_client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_request_body_size_limit_returns_413(api_client):
    huge = {"title": "Alert", "service": "svc", "error_logs": "x" * 1_100_000}
    resp = api_client.post("/api/incidents/analyze", json=huge)
    assert resp.status_code == 413


def test_invalid_content_length_returns_400(api_client):
    resp = api_client.post(
        "/api/incidents/analyze",
        content=b"{}",
        headers={"Content-Type": "application/json", "Content-Length": "abc"},
    )
    assert resp.status_code == 400


def test_hindsight_production_bank_protected_against_clear(mock_store):
    prod_hs = HindsightService(
        base_url="http://mock",
        bank_id="oncall-memory",
        transport=mock_store.transport(),
        allow_protected_clear=False,
    )
    try:
        assert prod_hs.clear_bank() is False
        assert mock_store.request_log == []
    finally:
        prod_hs.close()


def test_mock_store_blocks_production_bank_defense_in_depth(mock_store):
    resp = mock_store.handle_request(
        httpx.Request("DELETE", "http://mock/v1/default/banks/oncall-memory")
    )
    assert resp.status_code == 403


def test_xss_payload_stored_as_plain_text_not_executed_in_api(api_client):
    xss = "<script>alert('xss')</script>"
    res = api_client.post("/api/incidents/resolve", json={
        "title": xss,
        "service": "ui-service",
        "root_cause": "Unescaped log preview",
        "fix": "Use React text binding",
        "outcome": "WORKED",
    })
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("application/json")
    assert res.headers["x-content-type-options"] == "nosniff"
