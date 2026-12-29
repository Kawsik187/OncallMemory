import pytest
from app.models import IncidentInput, IncidentResolution
from app.agent import agent
from app.hindsight_service import hindsight_service as _unused  # noqa: F401
import app.hindsight_service as hs_mod
import app.seed_data as seed_mod


@pytest.fixture(autouse=True)
def setup_bank(isolate_services):
    """Safely resets ONLY the disposable isolated test bank before each scenario test."""
    assert hs_mod.hindsight_service.bank_id == "oncall-memory-test"
    hs_mod.hindsight_service.clear_bank()
    seed_mod.seed_hindsight_bank()
    yield


def test_scenario_a_and_c_no_matching_memory_and_unrelated_service():
    incident = IncidentInput(
        title="Login Service — Database Connection Error",
        service="login-service",
        description="Users are unable to log in.",
        symptoms="Database connections are exhausted, and login requests are timing out.",
        error_logs="Connection is not available, request timed out"
    )

    payload = agent.analyze(incident)
    for mem in payload.recalled_memories:
        assert mem.is_same_service is False
        assert mem.relevance_grade != "direct_match"

    assert payload.recommendation.confidence in ["medium", "low"]
    assert "OrderPaymentProcessor" not in payload.recommendation.likely_root_cause
    assert "login-service" in payload.recommendation.citing.lower() or "no historical resolution" in payload.recommendation.citing.lower()


def test_scenario_b_matching_successful_memory():
    resolution = IncidentResolution(
        title="Login Service — Database Connection Error",
        service="login-service",
        root_cause="Unclosed DB connection leak in SessionTokenManager during auth token validation",
        fix="Wrap SessionTokenManager in try-finally and ensure session.close() is called",
        outcome="WORKED",
        date="29 Sep 2026"
    )
    success, _, _ = agent.resolve(resolution)
    assert success is True

    incident = IncidentInput(
        title="Login Service — Database Connection Error",
        service="login-service",
        description="Users are unable to log in.",
        symptoms="Database connections are exhausted, and login requests are timing out.",
        error_logs="Connection is not available, request timed out"
    )

    payload = agent.analyze(incident)
    direct_matches = [m for m in payload.recalled_memories if m.is_same_service]
    assert len(direct_matches) >= 1
    assert direct_matches[0].service == "login-service"
    assert direct_matches[0].relevance_grade == "direct_match"
    assert payload.recommendation.confidence == "high"
    rec_fix = payload.recommendation.recommended_fix.lower()
    assert "sessiontokenmanager" in rec_fix or "session.close" in rec_fix or "finally" in rec_fix


def test_scenario_d_failed_historical_fix_with_worked():
    agent.resolve(IncidentResolution(
        title="Login Service — Database Connection Error",
        service="login-service",
        root_cause="Database pool saturation under auth bursts",
        fix="Blindly doubling max pool size to 200",
        outcome="FAILED",
        date="28 Sep 2026"
    ))
    agent.resolve(IncidentResolution(
        title="Login Service — Database Connection Error",
        service="login-service",
        root_cause="Unclosed DB connection leak in SessionTokenManager",
        fix="Ensure connection pool cleanup and enforce session.close()",
        outcome="WORKED",
        date="29 Sep 2026"
    ))

    incident = IncidentInput(
        title="Login Service — Database Connection Error",
        service="login-service",
        description="Users are unable to log in.",
        symptoms="Database connections are exhausted, and login requests are timing out.",
        error_logs="Connection is not available, request timed out"
    )
    payload = agent.analyze(incident)
    rec_text = (payload.recommendation.recommended_fix + " " + " ".join(payload.recommendation.runbook)).lower()
    assert "failed" in rec_text
    assert "doubling" in rec_text
    assert "session.close" in rec_text


def test_scenario_e_failed_only_not_presented_as_success():
    agent.resolve(IncidentResolution(
        title="Cache Eviction Storm",
        service="session-x",
        root_cause="Memory leak",
        fix="Flush entire Redis cluster",
        outcome="FAILED",
        date="01 Oct 2026"
    ))
    payload = agent.analyze(IncidentInput(
        title="Cache Eviction Storm",
        service="session-x",
        description="High eviction",
        symptoms="Cache misses",
        error_logs="OOM command not allowed",
    ))
    assert payload.recommendation.confidence == "medium"
    assert "do not attempt" in payload.recommendation.recommended_fix.lower()
    assert "failed" in payload.recommendation.recommended_fix.lower()


def test_scenario_f_conflicting_worked_resolutions():
    agent.resolve(IncidentResolution(
        title="API Latency Spike",
        service="checkout-api",
        root_cause="GC pause storm",
        fix="Switch to G1GC with 200ms target",
        outcome="WORKED",
        date="01 Oct 2026"
    ))
    agent.resolve(IncidentResolution(
        title="API Latency Spike",
        service="checkout-api",
        root_cause="Missing DB index",
        fix="Create composite index on orders(user_id, created_at)",
        outcome="WORKED",
        date="02 Oct 2026"
    ))
    payload = agent.analyze(IncidentInput(
        title="API Latency Spike",
        service="checkout-api",
        description="Slow API responses",
        symptoms="p99 latency 10s",
        error_logs="timeout",
    ))
    # Multiple conflicting worked resolutions should temper confidence to medium and note uncertainty
    assert payload.recommendation.confidence == "medium"
    assert "multiple distinct historical resolutions" in payload.recommendation.recommended_fix.lower()
