import httpx
import pytest
from app.hindsight_service import HindsightService, _extract_raw_score
from app.models import IncidentInput


def test_is_available_rejects_401_403_404(mock_store):
    for code in (401, 403, 404, 500, 503):
        mock_store.fail_mode = lambda m, p, c=code: httpx.Response(c)
        svc = HindsightService(base_url="http://mock", bank_id="oncall-memory-test", transport=mock_store.transport(), allow_writes=True)
        try:
            assert svc.is_available() is False
        finally:
            svc.close()


def test_is_available_fallback_to_v1_version(mock_store):
    mock_store.fail_mode = lambda m, p: httpx.Response(404) if p == "/health" else None
    svc = HindsightService(base_url="http://mock", bank_id="oncall-memory-test", transport=mock_store.transport(), allow_writes=True)
    try:
        assert svc.is_available() is True
    finally:
        svc.close()


def test_clear_bank_refuses_protected_production_bank(mock_store):
    svc = HindsightService(
        base_url="http://mock",
        bank_id="oncall-memory",
        transport=mock_store.transport(),
        allow_protected_clear=False,
    )
    try:
        assert svc.clear_bank() is False
        # Must NOT even send a DELETE HTTP request
        assert not any(r["method"] == "DELETE" for r in mock_store.request_log)
    finally:
        svc.close()


def test_clear_bank_works_for_isolated_test_bank_and_404_is_false(mock_store):
    svc = HindsightService(base_url="http://mock", bank_id="oncall-memory-test", transport=mock_store.transport(), allow_writes=True)
    try:
        assert svc.clear_bank() is False  # bank doesn't exist yet -> 404
        ok, _ = svc.retain("[01 Oct 2026] INCIDENT: T | SERVICE: s | ROOT CAUSE: r | FIX (WORKED): f")
        assert ok is True
        assert svc.clear_bank() is True
        assert mock_store.count("oncall-memory-test") == 0
    finally:
        svc.close()


def test_retain_uses_openapi_async_alias_not_var_async(isolate_services, mock_store):
    ok, _ = isolate_services.retain(
        "[01 Oct 2026] INCIDENT: T | SERVICE: svc | ROOT CAUSE: rc | FIX (WORKED): fix",
        document_id="doc-123",
    )
    assert ok is True
    retain_reqs = [r for r in mock_store.request_log if r["method"] == "POST" and r["path"].endswith("/memories")]
    assert len(retain_reqs) == 1
    body = retain_reqs[0]["json"]
    assert "async" in body and body["async"] is False
    assert "var_async" not in body
    assert body["items"][0]["document_id"] == "doc-123"


def test_retain_sets_bearer_authorization_header(isolate_services, mock_store):
    isolate_services.retain("[01 Oct 2026] INCIDENT: T | SERVICE: svc | ROOT CAUSE: rc | FIX (WORKED): fix")
    req = mock_store.request_log[-1]
    assert req["headers"].get("authorization") == "Bearer test-token-not-real"


def test_bank_id_is_url_encoded(mock_store):
    svc = HindsightService(base_url="http://mock", bank_id="test bank/slash", transport=mock_store.transport())
    try:
        svc.recall("query")
        assert "/v1/default/banks/test%20bank%2Fslash/memories/recall" in mock_store.request_log[-1]["raw_path"]
    finally:
        svc.close()


def test_extract_raw_score_includes_keyword_and_handles_edge_values():
    assert _extract_raw_score({"keyword": 0.42}) == 0.42
    assert _extract_raw_score({"final": 0.0, "semantic": 0.9}) == 0.0
    assert _extract_raw_score({"final": 2.5}) == 1.0
    assert _extract_raw_score({"final": -0.5}) == 0.0
    assert _extract_raw_score({"final": float("nan")}) == 0.0
    assert _extract_raw_score({"final": "bad", "semantic": 0.6}) == 0.6
    assert _extract_raw_score(None) == 0.0


def test_recall_handles_invalid_json_null_results_and_consolidation_noise(mock_store):
    svc = HindsightService(base_url="http://mock", bank_id="oncall-memory-test", transport=mock_store.transport(), allow_writes=True)
    try:
        # Invalid JSON
        mock_store.fail_mode = lambda m, p: httpx.Response(200, content=b"<html>proxy err</html>")
        mems, ok, msg = svc.recall("q")
        assert ok is False and mems == [] and "invalid" in (msg or "").lower()

        # Non-dict JSON
        mock_store.fail_mode = lambda m, p: httpx.Response(200, json=["unexpected"])
        mems, ok, msg = svc.recall("q")
        assert ok is False and mems == []

        # results: null and non-string text + consolidation prompt filtering
        mock_store.fail_mode = lambda m, p: httpx.Response(200, json={"results": [
            {"text": "Extract facts from the following chunk: ..."},
            {"text": "Event Date: 2026-01-01"},
            {"text": None},
            {"text": "   "},
            "bad-entry",
            {"id": "1", "text": "[01 Oct 2026] INCIDENT: A | SERVICE: svc | ROOT CAUSE: r | FIX (WORKED): f", "scores": {"keyword": 0.7}},
        ]})
        mems, ok, msg = svc.recall("q", incident=IncidentInput(title="A", service="svc"))
        assert ok is True and msg is None
        assert len(mems) == 1
        assert mems[0].id == "1"
    finally:
        svc.close()


def test_recall_and_retain_and_reflect_timeouts(mock_store):
    def raise_timeout(m, p):
        raise httpx.ReadTimeout("timed out")

    mock_store.fail_mode = raise_timeout
    svc = HindsightService(base_url="http://mock", bank_id="oncall-memory-test", transport=mock_store.transport(), allow_writes=True)
    try:
        mems, ok, msg = svc.recall("q")
        assert ok is False and mems == [] and "timeout" in (msg or "").lower()
        ok_ret, msg_ret = svc.retain("[01 Oct 2026] INCIDENT: T | SERVICE: s | ROOT CAUSE: r | FIX (WORKED): f")
        assert ok_ret is False and "timeout" in (msg_ret or "").lower()
        text, ref_mems, ok_ref, msg_ref = svc.reflect("q")
        assert ok_ref is False and text is None and ref_mems == [] and "timeout" in (msg_ref or "").lower()
    finally:
        svc.close()


def test_reflect_filters_noise_and_handles_null_based_on(mock_store):
    mock_store.fail_mode = lambda m, p: httpx.Response(200, json={
        "text": "  Reflected insight  ",
        "based_on": {"memories": [
            {"id": "n1", "text": "Extract facts from blah"},
            {"id": "n2", "text": "Event Date: 2026-01-01"},
            {"id": "ok1", "text": "[01 Oct 2026] INCIDENT: X | SERVICE: s | ROOT CAUSE: r | FIX (WORKED): f", "type": "world"},
            {"id": "bad", "text": None},
        ]},
    })
    svc = HindsightService(base_url="http://mock", bank_id="oncall-memory-test", transport=mock_store.transport(), allow_writes=True)
    try:
        text, mems, ok, _ = svc.reflect("q")
        assert ok is True
        assert text == "Reflected insight"
        assert len(mems) == 1
        assert mems[0]["id"] == "ok1"

        mock_store.fail_mode = lambda m, p: httpx.Response(200, json={"text": None, "based_on": None})
        text, mems, ok, _ = svc.reflect("q")
        assert ok is True and text is None and mems == []
    finally:
        svc.close()
