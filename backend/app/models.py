import re
from datetime import datetime, timezone
from typing import Literal, Optional, Any
from pydantic import BaseModel, Field, field_validator


def _sanitize_memory_field(value: str, preserve_spacing: bool = True) -> str:
    """Prevents pipe/newline injection into canonical Hindsight memory strings."""
    cleaned = re.sub(r"[\r\n]+", " ", value)
    cleaned = cleaned.replace("|", "/")
    if preserve_spacing:
        cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    return cleaned.strip()


class IncidentInput(BaseModel):
    title: str = Field(..., min_length=1, max_length=300, description="Alert or incident title, e.g. 'Database Connection Pool Exhausted'")
    service: str = Field(..., min_length=1, max_length=120, description="Affected service name, e.g. 'order-service'")
    description: str = Field("", max_length=4000, description="Summary description of what is occurring")
    symptoms: str = Field("", max_length=4000, description="Observed user-facing symptoms and metric deviations")
    error_logs: str = Field("", max_length=20000, description="Raw logs or stack traces from the incident")

    @field_validator("title", "service", mode="before")
    @classmethod
    def strip_required(cls, value: Any) -> Any:
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                raise ValueError("Field must not be empty or whitespace-only")
            return stripped
        return value

    @field_validator("description", "symptoms", "error_logs", mode="before")
    @classmethod
    def strip_optional(cls, value: Any) -> Any:
        if value is None:
            return ""
        if isinstance(value, str):
            return value.strip()
        return value

    def to_query_text(self) -> str:
        parts = [f"SERVICE: {self.service}", f"INCIDENT: {self.title}"]
        if self.description:
            parts.append(f"DESCRIPTION: {self.description}")
        if self.symptoms:
            parts.append(f"SYMPTOMS: {self.symptoms}")
        if self.error_logs:
            parts.append(f"LOGS: {self.error_logs}")
        return "\n".join(parts)


class IncidentResolution(BaseModel):
    title: str = Field(..., min_length=1, max_length=300, description="Incident alert/title")
    service: str = Field(..., min_length=1, max_length=120, description="Service name")
    root_cause: str = Field(..., min_length=1, max_length=2000, description="Identified root cause")
    fix: str = Field(..., min_length=1, max_length=4000, description="Fix applied or attempted")
    outcome: Literal["WORKED", "FAILED"] = Field(..., description="Whether this fix WORKED or FAILED")
    date: Optional[str] = Field(None, max_length=64, description="Date of resolution, e.g. '12 Aug 2026' or current date")

    @field_validator("title", "service", "root_cause", "fix", mode="before")
    @classmethod
    def strip_required(cls, value: Any) -> Any:
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                raise ValueError("Field must not be empty or whitespace-only")
            return stripped
        return value

    @field_validator("date", mode="before")
    @classmethod
    def normalize_date(cls, value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value

    def to_hindsight_content(self) -> str:
        raw_date = self.date or datetime.now(timezone.utc).strftime("%d %b %Y")
        date_str = _sanitize_memory_field(raw_date).replace("[", "").replace("]", "")
        title_str = _sanitize_memory_field(self.title)
        service_str = _sanitize_memory_field(self.service)
        cause_str = _sanitize_memory_field(self.root_cause)
        fix_str = _sanitize_memory_field(self.fix)
        # Format: "[DATE] INCIDENT: <alert/title> | SERVICE: <service> | ROOT CAUSE: <cause> | FIX (WORKED or FAILED): <fix description>"
        return f"[{date_str}] INCIDENT: {title_str} | SERVICE: {service_str} | ROOT CAUSE: {cause_str} | FIX ({self.outcome}): {fix_str}"


class RecalledMemoryItem(BaseModel):
    id: Optional[str] = None
    text: str
    type: Optional[str] = None
    score: Optional[float] = None
    entities: Optional[list[Any]] = None
    metadata: Optional[dict[str, Any]] = None
    relevance_reason: Optional[str] = None
    service: Optional[str] = None
    is_same_service: bool = False
    outcome: Optional[Literal["WORKED", "FAILED"]] = None
    relevance_grade: Optional[Literal["direct_match", "analogy", "low"]] = None


class StructuredRecommendation(BaseModel):
    likely_root_cause: str = Field(..., description="Probable root cause based on symptoms and historical evidence")
    confidence: Literal["high", "medium", "low"] = Field(..., description="Confidence level in the assessment")
    historical_evidence: list[str] = Field(default_factory=list, description="Historical facts or past incidents recalled")
    recommended_fix: str = Field(..., description="Actionable recommended fix")
    citing: str = Field(..., description="Specific citation of past incidents, e.g. 'same issue on 12 Aug, fix that worked was X'")
    runbook: list[str] = Field(default_factory=list, description="Step-by-step mitigation or verification actions")


class IncidentResponsePayload(BaseModel):
    incident: IncidentInput
    recalled_memories: list[RecalledMemoryItem]
    recommendation: StructuredRecommendation
    hindsight_available: bool
    hindsight_message: Optional[str] = None
    model_used: str
    is_fallback: bool = False
    fallback_reason: Optional[str] = None


class ComparisonResponse(BaseModel):
    incident: IncidentInput
    with_memory: StructuredRecommendation
    without_memory: StructuredRecommendation
    recalled_memories: list[RecalledMemoryItem]
    hindsight_available: bool
    hindsight_message: Optional[str] = None
    contrast_summary: str
    model_used: str = ""
    is_fallback: bool = False


class ReflectMemoryItem(BaseModel):
    id: Optional[str] = None
    text: str
    type: Optional[str] = None


class ReflectionAnalysis(BaseModel):
    systemic_root_cause: str = Field(..., description="Deep underlying architectural vulnerability")
    pattern_recognition: str = Field(..., description="Historical pattern connecting past failure modes")
    recurrent_risk: str = Field(..., description="Potential cascade or failure if not permanently mitigated")
    architectural_fix: str = Field(..., description="Long-term architectural and resilience fix")
    prevention_runbook: list[str] = Field(default_factory=list, description="Preventative SRE checklist and guardrails")


class ReflectResponsePayload(BaseModel):
    incident: IncidentInput
    hindsight_reflection_text: Optional[str] = None
    based_on_memories: list[ReflectMemoryItem] = Field(default_factory=list)
    reflection: ReflectionAnalysis
    hindsight_available: bool
    hindsight_message: Optional[str] = None
    model_used: str
    is_fallback: bool = False
    fallback_reason: Optional[str] = None
