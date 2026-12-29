"""Shared read-only adapter protocol, capability allowlist, and bounded result types."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Optional, Protocol

# Canonical server-side read capability allowlist
ALLOWED_READ_CAPABILITIES: tuple[str, ...] = (
    "metrics_and_baselines",
    "logs",
    "job_status",
    "lineage",
    "schema_contracts",
    "sql_queries",
    "deployments_config",
    "repo_snapshots",
    "cloud_health",
    "access_audit",
    "dependency_responses",
    "data_quality",
    "historical_incidents",
    "runbooks",
)

ALLOWED_READ_CAPABILITY_SET: frozenset[str] = frozenset(ALLOWED_READ_CAPABILITIES)

# Cost ranking for adaptive read planner (lower = cheaper/faster)
CAPABILITY_COSTS: dict[str, int] = {
    "metrics_and_baselines": 1,
    "job_status": 1,
    "lineage": 1,
    "logs": 2,
    "schema_contracts": 2,
    "access_audit": 2,
    "deployments_config": 2,
    "dependency_responses": 2,
    "data_quality": 2,
    "cloud_health": 2,
    "sql_queries": 3,
    "repo_snapshots": 3,
    "historical_incidents": 2,
    "runbooks": 2,
}


@dataclass
class RawObservation:
    source_type: str
    locator: str
    record_range: str
    entity: str
    event_time: Optional[str]
    excerpt: str
    measured_value: Optional[float] = None
    unit: Optional[str] = None
    window: Optional[str] = None
    provenance: Literal["raw", "history"] = "raw"
    attributes: dict[str, Any] = field(default_factory=dict)


@dataclass
class ReaderResult:
    capability: str
    status: Literal["ok", "empty", "unavailable", "error"]
    source_mode: str
    locator: str = ""
    observations: list[RawObservation] = field(default_factory=list)
    message: str = ""
    truncated: bool = False


class ReadAdapter(Protocol):
    mode: str

    def list_capabilities(self) -> dict[str, str]:
        """Returns mapping of capability -> 'available'|'unavailable'."""
        ...

    def read(
        self,
        capability: str,
        *,
        entity: Optional[str] = None,
        query: Optional[str] = None,
        time_from: Optional[str] = None,
        time_to: Optional[str] = None,
        limit: int = 50,
        run_id: str = "global",
    ) -> ReaderResult:
        """Executes one allowlisted read-only query. Never mutates monitored systems."""
        ...


def validate_read_request(capability: str, limit: int) -> int:
    if capability not in ALLOWED_READ_CAPABILITY_SET:
        raise ValueError(f"Disallowed read capability '{capability}'. Only allowlisted read-only operations are permitted.")
    if not isinstance(limit, int) or limit < 1:
        return 20
    return min(limit, 100)
