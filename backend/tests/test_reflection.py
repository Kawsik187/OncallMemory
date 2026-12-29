import json
from app.llm_service import LLMService, FALLBACK_MODEL_NAME
from app.models import IncidentInput
from tests.conftest import make_fake_groq_client


def test_fallback_reflection_does_not_fabricate_history_when_empty():
    svc = LLMService(api_key="")
    inc = IncidentInput(
        title="OOMKilled Container",
        service="brand-new-worker",
        description="Container exited 137",
        symptoms="memory climbed",
        error_logs="OOMKilled",
    )
    analysis, model, is_fb, reason = svc.generate_reflection_with_meta(inc, [], None)
    assert is_fb is True
    assert model == FALLBACK_MODEL_NAME
    assert reason
    assert "no historical memories" in analysis.pattern_recognition.lower()
    # Must NOT mention unrelated service 'notification-worker' when memory bank is empty
    assert "notification-worker" not in analysis.pattern_recognition.lower()


def test_fallback_reflection_topic_coverage():
    svc = LLMService(api_key="")
    topics = [
        ("DB pool exhausted", "order-service", "HikariPool-1 timeout", "connection"),
        ("TLS Handshake failed", "ingress", "certificate verify failed", "certificate"),
        ("Redis eviction storm", "cache", "OOM command not allowed maxmemory", "ttl"),
        ("Generic 500 error", "custom-api", "unexpected null pointer", "timeout"),
    ]
    for title, service, logs, expected_kw in topics:
        inc = IncidentInput(title=title, service=service, error_logs=logs)
        analysis, _, is_fb, _ = svc.generate_reflection_with_meta(
            inc,
            [{"id": "m1", "text": f"[01 Oct 2026] INCIDENT: {title} | SERVICE: {service} | ROOT CAUSE: r | FIX (WORKED): f"}],
            "Reflected",
        )
        assert is_fb is True
        combined = (analysis.systemic_root_cause + " " + analysis.architectural_fix).lower()
        assert expected_kw in combined


def test_groq_reflection_valid_and_fallback_on_error():
    good_json = json.dumps({
        "systemic_root_cause": "Missing outbound timeout",
        "pattern_recognition": "No prior history available.",
        "recurrent_risk": "Thread pool exhaustion cascade",
        "architectural_fix": "Add resilience4j circuit breaker",
        "prevention_runbook": ["Add alert", "Add chaos test"],
    })
    svc = LLMService(api_key="gsk_fake_key_123456789")
    svc._client = make_fake_groq_client(content=good_json)
    analysis, model, is_fb, reason = svc.generate_reflection_with_meta(
        IncidentInput(title="Timeout", service="svc"), [], "summary"
    )
    assert is_fb is False
    assert reason is None
    assert model == "openai/gpt-oss-120b"
    assert analysis.systemic_root_cause == "Missing outbound timeout"

    svc._client = make_fake_groq_client(exc=TimeoutError("Groq timeout"))
    analysis_fb, model_fb, is_fb2, reason2 = svc.generate_reflection_with_meta(
        IncidentInput(title="Timeout", service="svc"), [], None
    )
    assert is_fb2 is True
    assert model_fb == FALLBACK_MODEL_NAME
    assert "TimeoutError" in (reason2 or "")
    assert len(analysis_fb.prevention_runbook) >= 2
