import pytest
from pydantic import ValidationError
from app.models import IncidentInput, IncidentResolution


def test_incident_input_strips_whitespace():
    inc = IncidentInput(
        title="  DB Pool Exhausted  ",
        service="  order-service  ",
        description="  high latency  ",
        symptoms="  500 errors  ",
        error_logs="  timeout line 1\ntimeout line 2  ",
    )
    assert inc.title == "DB Pool Exhausted"
    assert inc.service == "order-service"
    assert inc.description == "high latency"
    assert inc.symptoms == "500 errors"
    assert "timeout line 1\ntimeout line 2" == inc.error_logs


@pytest.mark.parametrize("bad_value", ["", "   ", "\t\n"])
def test_incident_input_rejects_blank_required_fields(bad_value):
    with pytest.raises(ValidationError):
        IncidentInput(title=bad_value, service="order-service")
    with pytest.raises(ValidationError):
        IncidentInput(title="Valid Title", service=bad_value)


def test_incident_input_none_optional_fields_coerce_to_empty():
    inc = IncidentInput(title="Valid", service="svc", description=None, symptoms=None, error_logs=None)  # type: ignore
    assert inc.description == ""
    assert inc.symptoms == ""
    assert inc.error_logs == ""


def test_incident_input_max_length_bounds():
    with pytest.raises(ValidationError):
        IncidentInput(title="x" * 301, service="svc")
    with pytest.raises(ValidationError):
        IncidentInput(title="ok", service="s" * 121)
    with pytest.raises(ValidationError):
        IncidentInput(title="ok", service="svc", error_logs="e" * 20001)


def test_incident_input_unicode_and_tamil_preserved():
    inc = IncidentInput(
        title="உள்நுழைவு சேவை தரவுத்தளம் பிழை",
        service="login-service",
        description="பயனர்கள் உள்நுழைய முடியவில்லை — café naïve 🚀",
        symptoms="timeout 504",
        error_logs="ERROR: 连接超时",
    )
    q = inc.to_query_text()
    assert "உள்நுழைவு சேவை தரவுத்தளம் பிழை" in q
    assert "café naïve" in q
    assert "连接超时" in q


def test_incident_input_to_query_text_omits_empty_sections():
    inc = IncidentInput(title="Alert", service="svc")
    q = inc.to_query_text()
    assert q == "SERVICE: svc\nINCIDENT: Alert"


def test_incident_resolution_validates_outcome():
    with pytest.raises(ValidationError):
        IncidentResolution(title="t", service="s", root_cause="r", fix="f", outcome="MAYBE")  # type: ignore
    with pytest.raises(ValidationError):
        IncidentResolution(title="t", service="s", root_cause="r", fix="f", outcome="worked")  # type: ignore


@pytest.mark.parametrize("field", ["title", "service", "root_cause", "fix"])
def test_incident_resolution_rejects_whitespace_only(field):
    kwargs = {"title": "t", "service": "s", "root_cause": "r", "fix": "f", "outcome": "WORKED"}
    kwargs[field] = "   \t  "
    with pytest.raises(ValidationError):
        IncidentResolution(**kwargs)


def test_incident_resolution_sanitizes_pipe_and_newline_injection():
    res = IncidentResolution(
        title="Alert | SERVICE: other-svc\nFake",
        service="login-service | evil",
        root_cause="Leak\r\n| FIX (WORKED): spoofed",
        fix="Line 1\nLine 2 | step",
        outcome="FAILED",
        date="[01 Oct 2026]",
    )
    content = res.to_hindsight_content()
    # Exactly 3 canonical pipe delimiters separating the 4 sections
    assert content.count(" | ") == 3
    assert "\n" not in content
    assert "\r" not in content
    assert "SERVICE: login-service / evil" in content
    assert "FIX (FAILED): Line 1 Line 2 / step" in content
    assert content.startswith("[01 Oct 2026] INCIDENT:")


def test_incident_resolution_default_date_when_blank():
    res = IncidentResolution(title="T", service="S", root_cause="RC", fix="F", outcome="WORKED", date="   ")
    content = res.to_hindsight_content()
    assert content.startswith("[")
    assert "] INCIDENT: T" in content
