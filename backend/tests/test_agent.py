import pytest
from app.models import IncidentInput, IncidentResolution
from app.agent import agent
from app.hindsight_service import HindsightService
from app.seed_data import SEED_INCIDENTS


@pytest.fixture(autouse=True)
def setup_seed_data(seeded_bank):
    yield


def test_models_formatting():
    resolution = IncidentResolution(
        title="Postgres Pool Saturation",
        service="order-service",
        root_cause="HikariCP connection leak",
        fix="Set leakDetectionThreshold=2000ms",
        outcome="WORKED",
        date="12 Aug 2026"
    )
    content = resolution.to_hindsight_content()
    assert content.startswith("[12 Aug 2026] INCIDENT: Postgres Pool Saturation")
    assert "SERVICE: order-service" in content
    assert "ROOT CAUSE: HikariCP connection leak" in content
    assert "FIX (WORKED): Set leakDetectionThreshold=2000ms" in content


def test_seed_incidents_data_quality():
    assert len(SEED_INCIDENTS) == 12
    services = {s["service"] for s in SEED_INCIDENTS}
    assert "order-service" in services
    assert "notification-worker" in services
    assert "ingress-controller" in services
    assert "search-indexer" in services
    assert "session-cache" in services

    outcomes = {s["outcome"] for s in SEED_INCIDENTS}
    assert "FAILED" in outcomes
    assert "WORKED" in outcomes

    for inc in SEED_INCIDENTS:
        assert "INCIDENT:" in inc["content"]
        assert "SERVICE:" in inc["content"]
        assert "ROOT CAUSE:" in inc["content"]
        assert "FIX (WORKED):" in inc["content"] or "FIX (FAILED):" in inc["content"]


def test_hindsight_retain_and_recall_integration():
    test_incident = IncidentResolution(
        title="Pytest Connection Glitch",
        service="pytest-service",
        root_cause="Test connection timeout",
        fix="Set timeout=5s",
        outcome="WORKED",
        date="29 Sep 2026"
    )
    success, msg, content = agent.resolve(test_incident)
    assert success is True
    assert "pytest-service" in content

    incident_query = IncidentInput(
        title="Pytest Connection Glitch",
        service="pytest-service",
        description="testing recall",
        symptoms="timeouts",
        error_logs="socket timeout"
    )
    payload = agent.analyze(incident_query)
    assert payload.hindsight_available is True
    assert len(payload.recalled_memories) > 0
    assert payload.recalled_memories[0].is_same_service is True
    assert payload.recommendation.confidence == "high"
    assert len(payload.recommendation.recommended_fix) > 0
    assert payload.is_fallback is True
    assert payload.model_used == "deterministic-fallback"


def test_before_after_comparison():
    incident = IncidentInput(
        title="Postgres Connection Pool Saturation",
        service="order-service",
        description="Checkout latency spike",
        symptoms="Pool exhausted",
        error_logs="HikariPool-1 connection timeout"
    )
    comparison = agent.compare(incident)
    assert comparison.with_memory is not None
    assert comparison.without_memory is not None
    assert len(comparison.contrast_summary) > 0
    assert comparison.with_memory.confidence == "high"
    assert comparison.without_memory.confidence == "low"
    assert comparison.hindsight_available is True


def test_graceful_hindsight_fallback():
    import httpx

    def fail_transport(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused", request=request)

    fake_service = HindsightService(
        base_url="http://unreachable.invalid:9999",
        bank_id="oncall-memory-test",
        transport=httpx.MockTransport(fail_transport),
    )
    try:
        memories, available, status = fake_service.recall("any query")
        assert available is False
        assert memories == []
        assert "Hindsight memory temporarily unavailable" in (status or "")
    finally:
        fake_service.close()


def test_reflect_integration():
    incident = IncidentInput(
        title="Postgres Connection Pool Saturation",
        service="order-service",
        description="Checkout latency spike",
        symptoms="Pool exhausted",
        error_logs="HikariPool-1 connection timeout"
    )
    reflect_res = agent.reflect(incident)
    assert reflect_res.incident.title == incident.title
    assert reflect_res.hindsight_available is True
    assert reflect_res.reflection is not None
    assert len(reflect_res.reflection.systemic_root_cause) > 0
    assert len(reflect_res.reflection.architectural_fix) > 0
    assert len(reflect_res.reflection.prevention_runbook) > 0
    assert len(reflect_res.based_on_memories) > 0


def test_compare_no_false_improvement_claim_on_cold_start():
    incident = IncidentInput(
        title="Unseen Quantum Cache Collapse",
        service="quantum-new-service",
        description="Brand new error signature with zero history",
        symptoms="Unknown anomaly xyz-999",
        error_logs="QuantumAnomalyException: unknown",
    )
    comparison = agent.compare(incident)
    assert comparison.with_memory.confidence == "low"
    assert comparison.without_memory.confidence == "low"
    assert "no memory improvement" in comparison.contrast_summary.lower()
