"""
Standalone local synthetic live telemetry producer (separate process from investigator).
Emits changing synthetic telemetry & one realistic alert over loopback HTTP GET ONLY.
The investigator has zero ability to modify, pause, or influence this producer.

Usage:
  python scripts/live_producer.py --port 8090
"""
from __future__ import annotations

import argparse
import threading
import time
from datetime import datetime, timezone
from fastapi import FastAPI
from fastapi.responses import JSONResponse
import uvicorn

app = FastAPI(title="Synthetic Live Telemetry Producer (Read-Only Demo)")

_START = time.monotonic()
_LOCK = threading.Lock()
_TICK = 0


def _iso_offset(seconds_ago: int) -> str:
    return datetime.fromtimestamp(time.time() - seconds_ago, tz=timezone.utc).isoformat()


def _ticker() -> None:
    global _TICK
    while True:
        time.sleep(2.0)
        with _LOCK:
            _TICK += 1


@app.get("/telemetry/capabilities")
def capabilities():
    return {
        "synthetic_live": True,
        "capabilities": [
            "metrics_and_baselines",
            "logs",
            "job_status",
            "schema_contracts",
            "lineage",
            "deployments_config",
            "access_audit",
        ],
    }


@app.get("/telemetry/alert")
def latest_alert():
    with _LOCK:
        tick = _TICK
    return {
        "synthetic_live": True,
        "tick": tick,
        "signal": {
            "event_id": "synth-evt-001",
            "source": "synthetic-live-monitor",
            "event_time": _iso_offset(30),
            "environment": "staging-synthetic",
            "service": "dispatch-digest-job",
            "resource": "regional_dispatch_summary",
            "metric": "completion_delay_minutes",
            "value": round(46.0 + (tick % 5) * 0.8, 1),
            "unit": "minutes",
            "threshold": 15.0,
            "alert_text": "Synthetic live alert: Regional dispatch digest summary is delayed past SLA",
        },
    }


@app.get("/telemetry/metrics_and_baselines")
def metrics(limit: int = 20):
    with _LOCK:
        tick = _TICK
    now_val = round(46.0 + (tick % 5) * 0.8, 1)
    records = [
        {
            "entity": "dispatch-digest-job",
            "event_time": _iso_offset(3600),
            "window": "baseline_healthy_60m",
            "value": 6.2,
            "unit": "minutes",
            "baseline_mean": 6.0,
            "baseline_std": 1.1,
            "threshold": 15.0,
            "sample_count": 24,
            "status": "healthy",
            "message": "Healthy baseline completion_delay_minutes=6.2 (mean=6.0, std=1.1, samples=24)",
        },
        {
            "entity": "dispatch-digest-job",
            "event_time": _iso_offset(1800),
            "window": "baseline_healthy_30m",
            "value": 6.4,
            "unit": "minutes",
            "baseline_mean": 6.0,
            "baseline_std": 1.1,
            "threshold": 15.0,
            "sample_count": 24,
            "status": "healthy",
            "message": "Healthy baseline completion_delay_minutes=6.4 (mean=6.0, std=1.1, samples=24)",
        },
        {
            "entity": "dispatch-digest-job",
            "event_time": _iso_offset(10),
            "window": "current_15m",
            "value": now_val,
            "unit": "minutes",
            "baseline_mean": 6.0,
            "baseline_std": 1.1,
            "threshold": 15.0,
            "sample_count": 6,
            "persistence_minutes": 14,
            "status": "breached",
            "message": f"Current synthetic tick={tick} completion_delay_minutes={now_val} breached threshold=15.0 (sustained 14m)",
        },
    ]
    return {"synthetic_live": True, "records": records[:limit]}


@app.get("/telemetry/job_status")
def job_status(limit: int = 20):
    return {
        "synthetic_live": True,
        "records": [
            {"entity": "dispatch-digest-job", "event_time": _iso_offset(1800), "status": "succeeded", "message": "Last healthy run succeeded"},
            {"entity": "dispatch-digest-job", "event_time": _iso_offset(420), "status": "failed", "message": "Run failed with exit code 1: missing required column"},
            {"entity": "dispatch-digest-job", "event_time": _iso_offset(120), "status": "failed", "message": "Retry 2 failed with identical missing column error"},
        ][:limit],
    }


@app.get("/telemetry/logs")
def logs(limit: int = 20):
    return {
        "synthetic_live": True,
        "records": [
            {"entity": "dispatch-digest-job", "event_time": _iso_offset(420), "status": "ERROR", "message": "ERROR SchemaMismatch: missing required column 'hub_region_code' while reading upstream manifest_events"},
            {"entity": "manifest-ingest", "event_time": _iso_offset(660), "status": "INFO", "message": "Published contract v2.4 for manifest_events"},
        ][:limit],
    }


@app.get("/telemetry/schema_contracts")
def schema_contracts(limit: int = 20):
    return {
        "synthetic_live": True,
        "records": [
            {"entity": "manifest_events", "event_time": _iso_offset(660), "action": "contract_change", "removed_fields": ["hub_region_code"], "added_fields": ["region_code_v2"], "message": "Producer changed contract v2.3 -> v2.4: removed 'hub_region_code', added 'region_code_v2'"},
        ][:limit],
    }


@app.get("/telemetry/lineage")
def lineage(limit: int = 20):
    return {
        "synthetic_live": True,
        "records": [
            {"from": "manifest-ingest", "to": "manifest_events", "relation": "job_produces_table", "ordering_basis": "observed", "message": "manifest-ingest produces manifest_events"},
            {"from": "manifest_events", "to": "dispatch-digest-job", "relation": "dataset_feeds_job", "ordering_basis": "observed", "message": "manifest_events feeds dispatch-digest-job"},
            {"from": "dispatch-digest-job", "to": "regional_dispatch_summary", "relation": "job_produces_table", "ordering_basis": "observed", "message": "dispatch-digest-job produces regional_dispatch_summary"},
        ][:limit],
    }


@app.get("/telemetry/deployments_config")
def deployments(limit: int = 20):
    return {
        "synthetic_live": True,
        "records": [
            {"entity": "ui-banner-service", "event_time": _iso_offset(900), "deployment_id": "dep-synth-77", "message": "Unrelated deployment of ui-banner-service (CSS tweak); healthy control unaffected"},
        ][:limit],
    }


@app.get("/telemetry/access_audit")
def access_audit(limit: int = 20):
    return {
        "synthetic_live": True,
        "records": [
            {"entity": "svc-dispatch-reader", "event_time": _iso_offset(400), "result": "ALLOWED", "message": "IAM read check ALLOWED on manifest_events (no permission denials)"},
        ][:limit],
    }


@app.get("/health")
def health():
    return JSONResponse({"status": "ok", "synthetic_live": True, "uptime_s": round(time.monotonic() - _START, 1)})


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8090)
    args = parser.parse_args()
    threading.Thread(target=_ticker, daemon=True).start()
    print(f"[live-producer] Synthetic read-only telemetry at http://127.0.0.1:{args.port}", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
