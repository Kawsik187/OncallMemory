from app.models import IncidentInput, RecalledMemoryItem
from app.relevance import (
    parse_incident_memory,
    is_matching_service,
    compute_text_overlap,
    rank_and_filter_memories,
)


def test_parse_incident_memory_full():
    text = "[12 Aug 2026] INCIDENT: Postgres Pool Saturation | SERVICE: order-service | ROOT CAUSE: HikariCP connection leak | FIX (WORKED): Apply a webhook circuit breaker"
    parsed = parse_incident_memory(text)
    assert parsed["date"] == "12 Aug 2026"
    assert parsed["title"] == "Postgres Pool Saturation"
    assert parsed["service"] == "order-service"
    assert parsed["root_cause"] == "HikariCP connection leak"
    assert parsed["outcome"] == "WORKED"
    assert parsed["fix"] == "Apply a webhook circuit breaker"


def test_parse_incident_memory_failed():
    text = "[04 Sep 2026] INCIDENT: Memory Leak OOM | SERVICE: notification-worker | ROOT CAUSE: Unbounded buffer | FIX (FAILED): Increasing heap memory to 4Gi"
    parsed = parse_incident_memory(text)
    assert parsed["service"] == "notification-worker"
    assert parsed["outcome"] == "FAILED"
    assert parsed["fix"] == "Increasing heap memory to 4Gi"


def test_parse_incident_memory_multiline_fix_and_empty():
    text = "[01 Oct 2026] INCIDENT: Crash | SERVICE: worker | ROOT CAUSE: leak | FIX (WORKED): Line 1\nLine 2\nLine 3"
    parsed = parse_incident_memory(text)
    assert "Line 2" in (parsed["fix"] or "")
    assert "Line 3" in (parsed["fix"] or "")
    assert parse_incident_memory("")["service"] is None
    assert parse_incident_memory("   ")["outcome"] is None


def test_is_matching_service():
    assert is_matching_service("login-service", "login-service") is True
    assert is_matching_service("login_service", "login-service") is True
    assert is_matching_service("LOGIN-SERVICE", "login-service") is True
    assert is_matching_service("login service", "login-service") is True
    assert is_matching_service("order-service", "login-service") is False
    assert is_matching_service("auth-service", "login-service") is False
    assert is_matching_service(None, "login-service") is False
    assert is_matching_service("   ", "login-service") is False


def test_compute_text_overlap_includes_short_sre_tokens_and_avoids_substrings():
    incident = IncidentInput(
        title="OOM 504 DNS TLS Error",
        service="api-gateway",
        description="db timeout",
        symptoms="cpu spike",
        error_logs="pool exhausted",
    )
    mem_match = "[01 Jan 2026] INCIDENT: OOM 504 DNS | SERVICE: other | ROOT CAUSE: db cpu | FIX (WORKED): fix"
    assert compute_text_overlap(mem_match, incident) > 0.4

    # 'spool' must NOT match 'pool'; 'runtime' must NOT match 'time'
    pool_inc = IncidentInput(title="pool", service="svc", description="", symptoms="", error_logs="")
    assert compute_text_overlap("spool buffer error", pool_inc) == 0.0


def test_compute_text_overlap_unicode_tamil():
    incident = IncidentInput(
        title="தரவுத்தளம் இணைப்பு தோல்வி",
        service="login-service",
        description="login timeout",
        symptoms="DB error",
        error_logs="",
    )
    mem = "[01 Oct 2026] INCIDENT: தரவுத்தளம் இணைப்பு | SERVICE: login-service | ROOT CAUSE: db | FIX (WORKED): restart pool"
    assert compute_text_overlap(mem, incident) > 0.3


def test_compute_text_overlap_unrelated_is_zero():
    incident = IncidentInput(
        title="Login Service Database Connection Error",
        service="login-service",
        description="Users cannot login",
        symptoms="Database connections exhausted, requests timing out",
        error_logs="Connection is not available, request timed out"
    )
    mem2 = "[01 Jan 2026] INCIDENT: TLS cert expired | SERVICE: gateway | ROOT CAUSE: bad cert | FIX (WORKED): renew"
    assert compute_text_overlap(mem2, incident) == 0.0


def test_rank_and_filter_prioritizes_same_service_and_keeps_failed_warnings():
    incident = IncidentInput(
        title="Database Connection Error",
        service="login-service",
        description="Users cannot login",
        symptoms="Database connections exhausted",
        error_logs="Connection is not available"
    )

    order_mem = RecalledMemoryItem(
        text="[12 Aug 2026] INCIDENT: Pool Saturation | SERVICE: order-service | ROOT CAUSE: HikariCP leak in OrderPaymentProcessor | FIX (WORKED): circuit breaker",
        score=0.95
    )
    login_worked_1 = RecalledMemoryItem(
        text="[28 Sep 2026] INCIDENT: DB Pool Exhaustion | SERVICE: login-service | ROOT CAUSE: Unclosed session | FIX (WORKED): Close sessions in finally",
        score=0.85
    )
    login_worked_2 = RecalledMemoryItem(
        text="[27 Sep 2026] INCIDENT: DB Pool Exhaustion | SERVICE: login-service | ROOT CAUSE: Slow query | FIX (WORKED): Add index",
        score=0.84
    )
    login_worked_3 = RecalledMemoryItem(
        text="[26 Sep 2026] INCIDENT: DB Pool Exhaustion | SERVICE: login-service | ROOT CAUSE: Pool tiny | FIX (WORKED): Tune pool",
        score=0.83
    )
    login_worked_4 = RecalledMemoryItem(
        text="[25 Sep 2026] INCIDENT: DB Pool Exhaustion | SERVICE: login-service | ROOT CAUSE: Timeout high | FIX (WORKED): Set timeout",
        score=0.82
    )
    login_failed = RecalledMemoryItem(
        text="[20 Sep 2026] INCIDENT: DB Pool Exhaustion | SERVICE: login-service | ROOT CAUSE: Burst | FIX (FAILED): Restart pods",
        score=0.50
    )
    unrelated_mem = RecalledMemoryItem(
        text="[05 Jun 2026] INCIDENT: CSS asset 404 | SERVICE: frontend-cdn | ROOT CAUSE: CDN cache invalidation | FIX (WORKED): purge cdn cache",
        score=0.10
    )

    filtered = rank_and_filter_memories(
        [order_mem, login_worked_1, login_worked_2, login_worked_3, login_worked_4, login_failed, unrelated_mem],
        incident,
    )

    assert len(filtered) >= 2
    assert filtered[0].is_same_service is True
    assert filtered[0].outcome == "WORKED"
    # Failed warning MUST NOT be crowded out by 4 higher-scored WORKED memories
    assert any(m.outcome == "FAILED" and m.is_same_service for m in filtered)
    assert not any("frontend-cdn" in m.text for m in filtered)


def test_rank_and_filter_clamps_scores_and_deduplicates():
    incident = IncidentInput(title="DB failure", service="svc-a", description="db pool", symptoms="timeout", error_logs="")
    dup1 = RecalledMemoryItem(text="[01 Oct 2026] INCIDENT: DB failure | SERVICE: svc-a | ROOT CAUSE: leak | FIX (WORKED): fix", score=9.9)
    dup2 = RecalledMemoryItem(text="[01 Oct 2026] INCIDENT:  DB  failure | SERVICE: svc-a | ROOT CAUSE: leak | FIX (WORKED): fix (mentioned_at=2026-10-01)", score=0.5)
    nan_item = RecalledMemoryItem(text="[02 Oct 2026] INCIDENT: DB failure | SERVICE: svc-a | ROOT CAUSE: burst | FIX (FAILED): reboot", score=float("nan"))
    original_score = dup1.score

    filtered = rank_and_filter_memories([dup1, dup2, nan_item], incident)
    assert len(filtered) == 2
    assert all(0.0 <= (m.score or 0.0) <= 1.0 for m in filtered)
    # Must not mutate caller's original item
    assert dup1.score == original_score
