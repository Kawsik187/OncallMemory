import httpx
import app.seed_data as seed_mod
from app.models import IncidentResolution


def test_retain_rejects_trivial_or_unstructured_content(isolate_services):
    for bad in [
        "hello",
        "User clicked seed button",
        "ROOT CAUSE: something without fix",
        "FIX (WORKED): something without root cause",
        "ROOT CAUSE: x | FIX (MAYBE): y",
        "",
    ]:
        ok, msg = isolate_services.retain(bad)
        assert ok is False
        assert "Refused to retain" in (msg or "")


def test_seed_is_idempotent_with_deterministic_document_ids(isolate_services, mock_store):
    first = seed_mod.seed_hindsight_bank()
    assert first["total"] == 12
    assert first["retained"] == 12
    assert first["failed"] == 0
    assert mock_store.count("oncall-memory-test") == 12

    second = seed_mod.seed_hindsight_bank()
    assert second["retained"] == 12
    assert second["failed"] == 0
    # Re-seeding with identical document_id upserts instead of duplicating
    assert mock_store.count("oncall-memory-test") == 12


def test_seed_handles_partial_failure_honestly(isolate_services, mock_store):
    calls = {"n": 0}

    def flaky(method, path):
        if method == "POST" and path.endswith("/memories"):
            calls["n"] += 1
            if calls["n"] % 4 == 0:
                return httpx.Response(500, json={"error": "write failed"})
        return None

    mock_store.fail_mode = flaky
    result = seed_mod.seed_hindsight_bank()
    assert result["total"] == 12
    assert result["failed"] == 3
    assert result["retained"] == 9


def test_retain_preserves_multiline_and_unicode_safely(isolate_services, mock_store):
    res = IncidentResolution(
        title="கட்டணச் சேவை தோல்வி",
        service="payment-service",
        root_cause="Timeout in webhook\nline 2",
        fix="Added 2s circuit breaker\nVerified p99 < 250ms",
        outcome="WORKED",
        date="15 Oct 2026",
    )
    ok, _ = isolate_services.retain(res.to_hindsight_content())
    assert ok is True
    stored = mock_store.banks["oncall-memory-test"][0]["text"]
    assert "கட்டணச் சேவை தோல்வி" in stored
    assert "payment-service" in stored
    assert "Added 2s circuit breaker" in stored
