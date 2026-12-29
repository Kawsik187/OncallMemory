def test_full_two_stage_closed_loop_demo_via_api(api_client, seeded_bank):
    stage1 = {
        "title": "Elasticsearch CircuitBreakingException on Query Node",
        "service": "search-indexer",
        "description": "Catalog search queries failing with 500 error.",
        "symptoms": "Parent circuit breaker tripping on query node.",
        "error_logs": "CircuitBreakingException: [parent] Data too large",
    }
    stage2 = {
        "title": "Parent Circuit Breaker Tripped on Search Cluster",
        "service": "search-indexer",
        "description": "Search queries crashing again with CircuitBreakingException.",
        "symptoms": "Heap parent circuit breaker triggered.",
        "error_logs": "CircuitBreakingException: [parent] Data too large",
    }

    # Stage 1: Cold start (search-indexer has GeoIP timeout seed, NOT CircuitBreakingException — wait, same service!)
    res1 = api_client.post("/api/incidents/analyze", json=stage1)
    assert res1.status_code == 200
    data1 = res1.json()
    assert data1["hindsight_available"] is True

    # Resolve Stage 1 with WORKED fix
    resolve = api_client.post("/api/incidents/resolve", json={
        "title": stage1["title"],
        "service": stage1["service"],
        "root_cause": "Unbounded aggregations on unindexed field payload.details saturated JVM heap",
        "fix": "Set indices.breaker.total.use_real_memory: false and clamp terms aggregation max_size=50",
        "outcome": "WORKED",
    })
    assert resolve.status_code == 200
    assert resolve.json()["success"] is True

    # Stage 2: Similar incident recalls the Stage 1 resolution
    res2 = api_client.post("/api/incidents/analyze", json=stage2)
    assert res2.status_code == 200
    data2 = res2.json()
    assert any("unindexed field payload.details" in m["text"] for m in data2["recalled_memories"])

    # Compare on Stage 2
    comp = api_client.post("/api/incidents/compare", json=stage2)
    assert comp.status_code == 200
    assert comp.json()["without_memory"]["confidence"] == "low"
    assert comp.json()["with_memory"]["confidence"] in ("high", "medium")

    # Reflect on Stage 2
    ref = api_client.post("/api/incidents/reflect", json=stage2)
    assert ref.status_code == 200
    assert len(ref.json()["based_on_memories"]) >= 1
    assert len(ref.json()["reflection"]["prevention_runbook"]) >= 2


def test_cross_service_isolation_login_vs_order(api_client, seeded_bank):
    login_inc = {
        "title": "Login Service Database Connection Error",
        "service": "login-service",
        "description": "Users are unable to log in.",
        "symptoms": "Database connections are exhausted, and login requests are timing out.",
        "error_logs": "Connection is not available, request timed out",
    }
    res = api_client.post("/api/incidents/analyze", json=login_inc)
    assert res.status_code == 200
    body = res.json()
    assert all(not m["is_same_service"] for m in body["recalled_memories"])
    assert body["recommendation"]["confidence"] in ("low", "medium")
    assert "OrderPaymentProcessor" not in body["recommendation"]["likely_root_cause"]
    assert "OrderPaymentProcessor" not in body["recommendation"]["recommended_fix"]


def test_failed_resolution_retained_and_warned_on_next_incident(api_client):
    res = api_client.post("/api/incidents/resolve", json={
        "title": "Queue Lag Surge",
        "service": "email-dispatcher",
        "root_cause": "Rate-limited SMTP relay",
        "fix": "Increased worker concurrency to 500",
        "outcome": "FAILED",
    })
    assert res.status_code == 200

    analyze = api_client.post("/api/incidents/analyze", json={
        "title": "Queue Lag Surge",
        "service": "email-dispatcher",
        "description": "Emails delayed",
        "symptoms": "Queue backlog rising",
        "error_logs": "SMTP 429 too many requests",
    })
    assert analyze.status_code == 200
    rec = analyze.json()["recommendation"]
    assert rec["confidence"] == "medium"
    assert "do not attempt" in rec["recommended_fix"].lower()
    assert "concurrency to 500" in rec["recommended_fix"].lower()
