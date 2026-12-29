"""Tests for read-only adapters (Replay traversal/symlink/oversized/malformed, LiveDemo, GCP Cloud Logging allowlist) and sanitized exporters."""
from __future__ import annotations

import hashlib
import io
import json
import zipfile
from pathlib import Path

import httpx
import pytest

from app.exporter import approval_package_json_schema, build_export_zip, render_record_html, render_record_markdown
from app.investigator import Investigator
from app.readers.gcp_logging import GCPCloudLoggingAdapter
from app.readers.live_demo import LiveDemoAdapter
from app.readers.replay import ReplayBundleAdapter
from app.review import build_approval_package
from app.security import assert_outbound_allowed, safe_resolve_under_root
from app.v1_models import InvestigationRequest, Signal

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
REPLAY_ROOT = REPO_ROOT / "fixtures" / "replay"


def test_replay_rejects_traversal_and_malformed_json(tmp_path: Path):
    with pytest.raises(ValueError):
        ReplayBundleAdapter("../outside", replay_root=tmp_path)

    with pytest.raises(ValueError):
        safe_resolve_under_root(tmp_path, "../../etc/passwd")

    bad_bundle = tmp_path / "b-bad"
    bad_bundle.mkdir()
    (bad_bundle / "bad.json").write_text("{not valid json", encoding="utf-8")
    (bad_bundle / "manifest.json").write_text(
        json.dumps(
            {
                "bundle_id": "b-bad",
                "sources": {
                    "logs": {"path": "bad.json", "format": "json", "available": True},
                    "access_audit": {"path": "../../secret.txt", "format": "json", "available": True},
                },
            }
        ),
        encoding="utf-8",
    )
    adapter = ReplayBundleAdapter("b-bad", replay_root=tmp_path)
    res_bad = adapter.read("logs")
    assert res_bad.status == "error" and "Malformed" in res_bad.message
    res_trav = adapter.read("access_audit")
    assert res_trav.status == "error" and "Unsafe path" in res_trav.message


def test_outbound_allowlist_blocks_unapproved_hosts_and_methods():
    with pytest.raises(ValueError):
        assert_outbound_allowed("https://evil.example.com/steal", "POST", {"logging.googleapis.com"})
    with pytest.raises(ValueError):
        assert_outbound_allowed(
            "https://logging.googleapis.com/v2/entries:write",
            "POST",
            {"logging.googleapis.com"},
            allowed_ops={"logging.googleapis.com:/v2/entries:list": {"POST"}},
        )
    with pytest.raises(ValueError):
        assert_outbound_allowed(
            "https://logging.googleapis.com/v2/entries:list",
            "DELETE",
            {"logging.googleapis.com"},
            allowed_ops={"logging.googleapis.com:/v2/entries:list": {"POST"}},
        )
    # Allowed POST read API succeeds
    assert_outbound_allowed(
        "https://logging.googleapis.com/v2/entries:list",
        "POST",
        {"logging.googleapis.com"},
        allowed_ops={"logging.googleapis.com:/v2/entries:list": {"POST"}},
    )


def test_gcp_cloud_logging_adapter_mock_transport_and_unconfigured():
    unconf = GCPCloudLoggingAdapter(project_id="", access_token=None)
    assert not unconf.is_configured
    res_u = unconf.read("logs")
    assert res_u.status == "unavailable"
    assert "never substituted" in res_u.message.lower()

    captured: list[httpx.Request] = []
    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(
            200,
            json={
                "entries": [
                    {
                        "timestamp": "2026-12-29T03:00:00Z",
                        "severity": "ERROR",
                        "insertId": "ins-1",
                        "textPayload": "Authorization: Bearer CANARY_GCP_SECRET_123 failed",
                        "resource": {"labels": {"service_name": "edge-svc"}},
                    }
                ]
            },
        )

    adapter = GCPCloudLoggingAdapter(
        project_id="demo-proj-1",
        access_token="fake-ro-token-123456",
        transport=httpx.MockTransport(handler),
    )
    res = adapter.read("logs", entity="edge-svc", limit=10)
    assert res.status == "ok"
    assert len(captured) == 1
    assert captured[0].method == "POST"
    assert str(captured[0].url) == "https://logging.googleapis.com/v2/entries:list"
    assert "CANARY_GCP_SECRET_123" not in res.observations[0].excerpt
    assert adapter.read("schema_contracts").status == "unavailable"


def test_live_demo_adapter_restricts_non_loopback_and_parses_mock():
    with pytest.raises(ValueError):
        LiveDemoAdapter(base_url="http://example.com:8090")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/telemetry/capabilities":
            return httpx.Response(200, json={"capabilities": ["metrics_and_baselines", "logs"]})
        if request.url.path == "/telemetry/logs":
            return httpx.Response(200, json={"records": [{"entity": "live-svc", "message": "timeout observed", "event_time": "2026-12-29T03:00:00Z"}]})
        return httpx.Response(404)

    adapter = LiveDemoAdapter(base_url="http://127.0.0.1:8090", transport=httpx.MockTransport(handler))
    caps = adapter.list_capabilities()
    assert caps["logs"] == "available"
    assert caps["schema_contracts"] == "unavailable"
    res = adapter.read("logs")
    assert res.status == "ok" and res.observations[0].attributes.get("synthetic_live") is True


def test_export_zip_manifest_digests_and_schema_agreement():
    adapter = ReplayBundleAdapter("b-01f4", replay_root=REPLAY_ROOT)
    events = []
    rec = Investigator(adapter, on_event=events.append).investigate(
        InvestigationRequest(
            signal=Signal(alert_text="Regional shipment summary is late", service="regional-summary-job"),
            level=2,
            source_set_id="b-01f4",
        )
    )
    rec.approval_package = build_approval_package(rec, trace_reference="/api/v1/test/events")
    zbytes = build_export_zip(rec, events)
    with zipfile.ZipFile(io.BytesIO(zbytes)) as zf:
        names = set(zf.namelist())
        assert {"report.json", "report.md", "report.html", "trace.jsonl", "usage.json", "approval_package.json", "approval_package.schema.json", "manifest.json"}.issubset(names)
        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        for fname, expected_sha in manifest["files"].items():
            actual_sha = hashlib.sha256(zf.read(fname)).hexdigest()
            assert actual_sha == expected_sha, f"Digest mismatch for {fname}"
        report_obj = json.loads(zf.read("report.json").decode("utf-8"))
        assert report_obj["run_id"] == rec.run_id
        assert report_obj["approval_package"]["identity"]["package_digest"] == rec.approval_package.identity.package_digest
    schema = approval_package_json_schema()
    assert "identity" in schema.get("properties", {})
    assert "<script" not in render_record_html(rec).lower()
    assert "monitored system writes" in render_record_markdown(rec).lower()
