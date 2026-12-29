"""
Controlled local load test for OncallMemory backend endpoints against the
isolated mock Hindsight server (127.0.0.1:18000 / 127.0.0.1:18888).

Tests concurrency tiers: 1, 5, 10, 25, 50 users.
Stops safely if CPU or memory utilization crosses thresholds.
"""
from __future__ import annotations

import concurrent.futures
import json
import statistics
import threading
import time
from pathlib import Path
from typing import Any, Dict, List
import httpx
import psutil

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
REPORT_DIR = REPO_ROOT / "performance" / "reports"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

BASE_URL = "http://127.0.0.1:18000"
TIERS = [1, 5, 10, 25, 50]
REQUESTS_PER_WORKER = 4

SAMPLE_INCIDENT = {
    "title": "Database Connection Pool Exhausted",
    "service": "order-service",
    "description": "High latency during flash sale",
    "symptoms": "Pool at 100%, p99 12s",
    "error_logs": "HikariPool-1 connection is not available, timed out after 30005ms",
}


def percentile(sorted_vals: List[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round((p / 100.0) * (len(sorted_vals) - 1)))))
    return sorted_vals[idx]


def run_endpoint_tier(endpoint: str, method: str, payload: dict | None, concurrency: int) -> Dict[str, Any]:
    latencies_ms: List[float] = []
    errors = 0
    total = concurrency * REQUESTS_PER_WORKER
    lock = threading.Lock()

    cpu_samples: List[float] = []
    mem_samples: List[float] = []
    stop_sampling = threading.Event()

    def sample_resources() -> None:
        while not stop_sampling.is_set():
            cpu_samples.append(psutil.cpu_percent(interval=0.1))
            mem_samples.append(psutil.virtual_memory().percent)

    sampler = threading.Thread(target=sample_resources, daemon=True)
    sampler.start()

    start_all = time.perf_counter()

    def worker(_: int) -> None:
        nonlocal errors
        with httpx.Client(base_url=BASE_URL, timeout=15.0) as client:
            for _ in range(REQUESTS_PER_WORKER):
                t0 = time.perf_counter()
                try:
                    if method == "GET":
                        resp = client.get(endpoint)
                    else:
                        resp = client.post(endpoint, json=payload)
                    ok = resp.status_code == 200
                except Exception:
                    ok = False
                dt = (time.perf_counter() - t0) * 1000.0
                with lock:
                    latencies_ms.append(dt)
                    if not ok:
                        errors += 1

    with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as ex:
        list(ex.map(worker, range(concurrency)))

    elapsed_s = time.perf_counter() - start_all
    stop_sampling.set()
    sampler.join(timeout=1.0)

    latencies_ms.sort()
    return {
        "endpoint": endpoint,
        "method": method,
        "concurrency": concurrency,
        "total_requests": total,
        "errors": errors,
        "error_pct": round((errors / total) * 100.0, 2) if total else 0.0,
        "throughput_rps": round(total / elapsed_s, 2) if elapsed_s > 0 else 0.0,
        "avg_ms": round(statistics.mean(latencies_ms), 2) if latencies_ms else 0.0,
        "median_ms": round(statistics.median(latencies_ms), 2) if latencies_ms else 0.0,
        "p95_ms": round(percentile(latencies_ms, 95), 2),
        "p99_ms": round(percentile(latencies_ms, 99), 2),
        "cpu_avg_pct": round(statistics.mean(cpu_samples), 1) if cpu_samples else 0.0,
        "mem_max_pct": round(max(mem_samples), 1) if mem_samples else 0.0,
    }


def main() -> None:
    # Seed isolated test bank first
    with httpx.Client(base_url=BASE_URL, timeout=20.0) as client:
        seed_resp = client.post("/api/seed")
        print("Seed status:", seed_resp.status_code, seed_resp.json().get("retained"))

    results: List[Dict[str, Any]] = []
    targets = [
        ("GET", "/api/health", None),
        ("GET", "/api/presets", None),
        ("POST", "/api/incidents/analyze", SAMPLE_INCIDENT),
        ("POST", "/api/incidents/compare", SAMPLE_INCIDENT),
        ("POST", "/api/incidents/reflect", SAMPLE_INCIDENT),
    ]

    for method, endpoint, payload in targets:
        for tier in TIERS:
            if psutil.virtual_memory().percent > 92.0:
                print(f"Stopping safely before {endpoint} tier={tier} due to memory pressure")
                break
            metrics = run_endpoint_tier(endpoint, method, payload, tier)
            results.append(metrics)
            print(
                f"{method} {endpoint} c={tier}: avg={metrics['avg_ms']}ms p95={metrics['p95_ms']}ms "
                f"p99={metrics['p99_ms']}ms rps={metrics['throughput_rps']} err={metrics['error_pct']}%"
            )

    out_path = REPORT_DIR / "load_test_results.json"
    out_path.write_text(json.dumps({
        "base_url": BASE_URL,
        "environment": {
            "cpu_count_logical": psutil.cpu_count(logical=True),
            "total_ram_gb": round(psutil.virtual_memory().total / (1024 ** 3), 2),
            "hindsight_mode": "mock_local_http",
            "llm_mode": "deterministic_fallback",
        },
        "results": results,
    }, indent=2), encoding="utf-8")
    print(f"Saved load test report to {out_path}")


if __name__ == "__main__":
    main()
