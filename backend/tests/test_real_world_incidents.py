"""25 realistic synthetic incident lifecycle scenarios (Section 9)."""
import pytest

REAL_WORLD_SCENARIOS = [
    ("rw-01", "Login Service Database Connection Failure", "login-service-rw01", "Connection is not available, request timed out", "Unclosed auth session", "Close DB session in finally block"),
    ("rw-02", "Payment Service HTTP 500 Spike", "payment-rw02", "HTTP 500 Internal Server Error on /v1/charges", "Stripe webhook timeout", "Add 2s circuit breaker around webhook"),
    ("rw-03", "Database Connection Pool Exhaustion", "orders-rw03", "HikariPool-1 connection pool exhausted", "Long txn holding conn", "Move HTTP call outside @Transactional"),
    ("rw-04", "Kubernetes OOMKilled Container", "worker-rw04", "Terminated Reason: OOMKilled Exit Code 137", "Unbounded slice leak", "Replace slice with bounded ring buffer"),
    ("rw-05", "SSL/TLS Handshake Failure", "ingress-rw05", "SSL_do_handshake() certificate verify failed", "ACME DNS-01 IAM expired", "Rotate cert-manager IAM creds and renew"),
    ("rw-06", "Redis Cache Eviction Storm", "cache-rw06", "OOM command not allowed when used memory > maxmemory", "noeviction policy", "Switch to volatile-lru and enforce TTL"),
    ("rw-07", "HTTP 504 Gateway Timeout", "search-rw07", "504 Gateway Timeout after 30000ms", "GeoIP upstream stall", "Add 350ms timeout and local MMDB fallback"),
    ("rw-08", "Failed Application Deployment", "checkout-rw08", "column loyalty_discount_cents does not exist", "Schema migration order", "Rollback Helm release and run Flyway expand"),
    ("rw-09", "Elasticsearch Circuit Breaker Failure", "elastic-rw09", "CircuitBreakingException: [parent] Data too large", "Unbounded terms agg", "Clamp terms aggregation size to 50"),
    ("rw-10", "High CPU Utilization", "encoder-rw10", "CPU throttling 95% CFS quota hit", "Regex catastrophic backtrack", "Replace greedy regex with linear RE2"),
    ("rw-11", "High Memory Utilization", "report-rw11", "RSS climbed to 94% of cgroup limit", "Loading full CSV in RAM", "Stream CSV rows in 1000-row chunks"),
    ("rw-12", "Disk Storage Exhaustion", "logger-rw12", "ENOSPC: no space left on device", "Unrotated debug logs", "Enable logrotate maxsize 100MB and gzip"),
    ("rw-13", "API Latency Increase", "profile-rw13", "p99 latency increased from 120ms to 4800ms", "N+1 ORM query", "Add eager join fetch for profile preferences"),
    ("rw-14", "Database Deadlock", "ledger-rw14", "ERROR: deadlock detected on table balances", "Inconsistent lock ordering", "Sort account IDs before acquiring row locks"),
    ("rw-15", "DNS Resolution Failure", "egress-rw15", "Temporary failure in name resolution CoreDNS", "CoreDNS conntrack limit", "Enable NodeLocal DNSCache and raise conntrack"),
    ("rw-16", "Message Queue Backlog", "notif-rw16", "Kafka consumer lag 250000 messages", "Single poison pill retry loop", "Route failed msgs to DLQ after 3 retries"),
    ("rw-17", "Third-Party API Outage", "shipping-rw17", "Carrier API returned HTTP 503", "Missing fallback quote", "Serve cached zone table rates on 503"),
    ("rw-18", "Expired Certificate", "mtls-rw18", "x509: certificate has expired or is not yet valid", "istiod lease hang", "Restart istiod and alert 30d pre-expiry"),
    ("rw-19", "Microservice Communication Failure", "cart-rw19", "gRPC UNAVAILABLE upstream reset", "Keepalive mismatch", "Align HTTP/2 keepalive ping interval"),
    ("rw-20", "Application Startup Failure", "billing-rw20", "CrashLoopBackOff KeyError JWT_SECRET", "Missing Vault secret key", "Restore JWT_SECRET in Vault and redeploy"),
    ("rw-21", "Database Replication Delay", "analytics-rw21", "Read replica lag 420 seconds", "Bulk backfill on primary", "Throttle backfill to 500 rows/sec"),
    ("rw-22", "Cache Inconsistency", "catalog-rw22", "Stale price served after SKU update", "Missing cache invalidation", "Publish invalidation event on price update"),
    ("rw-23", "Incorrect Environment Configuration", "feature-rw23", "Feature flag pointed to staging endpoint", "Wrong ConfigMap overlay", "Pin prod Kustomize overlay and add CI check"),
    ("rw-24", "Background Worker Crash", "cron-rw24", "Unhandled ZeroDivisionError exits worker", "Missing zero guard", "Guard denominator and add retry/alerting"),
    ("rw-25", "Repeated Production Incident", "edge-rw25", "Recurrent 502 spike every Monday 09:00 UTC", "Cold autoscaler ramp", "Add scheduled HPA warm-up at 08:45 UTC"),
]


@pytest.mark.parametrize("case_id,title,service,logs,root_cause,fix", REAL_WORLD_SCENARIOS)
def test_real_world_incident_full_lifecycle(api_client, case_id, title, service, logs, root_cause, fix):
    inc = {
        "title": title,
        "service": service,
        "description": f"Synthetic incident {case_id}: {title}",
        "symptoms": f"Production alert triggered for {service}",
        "error_logs": logs,
    }

    # 1. Initial cold-start analysis
    a1 = api_client.post("/api/incidents/analyze", json=inc)
    assert a1.status_code == 200
    d1 = a1.json()
    assert d1["hindsight_available"] is True
    assert d1["recommendation"]["confidence"] == "low"

    # 2. Baseline comparison without memory
    c1 = api_client.post("/api/incidents/compare", json=inc)
    assert c1.status_code == 200
    assert c1.json()["without_memory"]["confidence"] == "low"

    # 3. Resolve & retain
    res = api_client.post("/api/incidents/resolve", json={
        "title": title,
        "service": service,
        "root_cause": root_cause,
        "fix": fix,
        "outcome": "WORKED",
    })
    assert res.status_code == 200
    assert res.json()["success"] is True

    # 4. Recurrence recall & updated recommendation
    a2 = api_client.post("/api/incidents/analyze", json=inc)
    assert a2.status_code == 200
    d2 = a2.json()
    assert d2["recommendation"]["confidence"] == "high"
    assert fix in d2["recommendation"]["recommended_fix"]
    assert any(m["is_same_service"] for m in d2["recalled_memories"])

    # 5. Comparison with memory now outperforms cold-start
    c2 = api_client.post("/api/incidents/compare", json=inc)
    assert c2.status_code == 200
    assert c2.json()["with_memory"]["confidence"] == "high"
    assert c2.json()["without_memory"]["confidence"] == "low"

    # 6. Reflection produces actionable prevention
    ref = api_client.post("/api/incidents/reflect", json=inc)
    assert ref.status_code == 200
    r_data = ref.json()
    assert len(r_data["based_on_memories"]) >= 1
    assert len(r_data["reflection"]["prevention_runbook"]) >= 2
