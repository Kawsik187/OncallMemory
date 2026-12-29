"""
Read-only authorized GCP Cloud Logging entries.list adapter.
- Scoped strictly by configured project_id, resource, and time window.
- Enforces destination + operation allowlist (POST strictly to logging.googleapis.com/v2/entries:list).
- Uses provider-supported read-only bearer token (env GCP_ACCESS_TOKEN); never logs credentials.
- Never silently substitutes replay data when unconfigured or unreachable.
"""
from __future__ import annotations

from typing import Optional
import httpx

from app.config import GCP_ACCESS_TOKEN, GCP_LOGGING_TIMEOUT_SECONDS, GCP_PROJECT_ID
from app.readers.base import (
    ALLOWED_READ_CAPABILITIES,
    RawObservation,
    ReaderResult,
    validate_read_request,
)
from app.security import assert_outbound_allowed, redact_sensitive_text, sanitize_nested

_GCP_ENDPOINT = "https://logging.googleapis.com/v2/entries:list"
_ALLOWED_OPS = {"logging.googleapis.com:/v2/entries:list": {"POST"}}
_ALLOWED_HOSTS = {"logging.googleapis.com"}


class GCPCloudLoggingAdapter:
    mode = "connected"

    def __init__(
        self,
        project_id: str = GCP_PROJECT_ID,
        access_token: Optional[str] = GCP_ACCESS_TOKEN,
        transport: Optional[httpx.BaseTransport] = None,
        timeout_seconds: float = GCP_LOGGING_TIMEOUT_SECONDS,
    ) -> None:
        self.project_id = (project_id or "").strip()
        self._access_token = access_token.strip() if access_token else None
        self._transport = transport
        self.timeout_seconds = timeout_seconds

    @property
    def is_configured(self) -> bool:
        return bool(self.project_id and self._access_token)

    def list_capabilities(self) -> dict[str, str]:
        return {
            cap: ("available" if (cap == "logs" and self.is_configured) else "unavailable")
            for cap in ALLOWED_READ_CAPABILITIES
        }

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
        safe_limit = validate_read_request(capability, limit)
        if capability != "logs":
            return ReaderResult(
                capability=capability,
                status="unavailable",
                source_mode=self.mode,
                locator=f"gcp:{self.project_id or 'unconfigured'}/{capability}",
                message=f"Connected mode only implements GCP Cloud Logging ('logs'); '{capability}' is not connected.",
            )
        if not self.is_configured:
            return ReaderResult(
                capability=capability,
                status="unavailable",
                source_mode=self.mode,
                locator="gcp:unconfigured/logs",
                message="GCP Cloud Logging is not configured (set GCP_PROJECT_ID and read-only GCP_ACCESS_TOKEN). Replay data is never substituted.",
            )

        # Build safe scoped filter (never allow arbitrary raw filter injection)
        filters = [f'logName:"projects/{self.project_id}/logs/"']
        if entity:
            safe_entity = "".join(ch for ch in entity if ch.isalnum() or ch in "-_./")[:120]
            if safe_entity:
                filters.append(f'resource.labels.service_name="{safe_entity}"')
        if time_from:
            filters.append(f'timestamp>="{time_from}"')
        if time_to:
            filters.append(f'timestamp<="{time_to}"')

        payload = {
            "resourceNames": [f"projects/{self.project_id}"],
            "filter": " AND ".join(filters),
            "orderBy": "timestamp desc",
            "pageSize": min(safe_limit, 50),
        }
        headers = {
            "Authorization": f"Bearer {self._access_token}",
            "Content-Type": "application/json",
        }

        try:
            assert_outbound_allowed(_GCP_ENDPOINT, "POST", _ALLOWED_HOSTS, allowed_ops=_ALLOWED_OPS)
            with httpx.Client(transport=self._transport, timeout=self.timeout_seconds, follow_redirects=False) as client:
                resp = client.post(_GCP_ENDPOINT, json=payload, headers=headers)
                if resp.status_code in (401, 403):
                    return ReaderResult(
                        capability=capability,
                        status="error",
                        source_mode=self.mode,
                        locator=f"gcp:{self.project_id}/logs",
                        message=f"GCP Cloud Logging authorization rejected (HTTP {resp.status_code}). Verify read-only roles/logging.viewer scope.",
                    )
                if resp.status_code >= 400:
                    return ReaderResult(
                        capability=capability,
                        status="error",
                        source_mode=self.mode,
                        locator=f"gcp:{self.project_id}/logs",
                        message=f"GCP Cloud Logging returned HTTP {resp.status_code}",
                    )
                data = resp.json()
                entries = data.get("entries", []) if isinstance(data, dict) else []
                obs: list[RawObservation] = []
                for idx, entry in enumerate(entries[:safe_limit], 1):
                    if not isinstance(entry, dict):
                        continue
                    safe_entry = sanitize_nested(entry, run_id=run_id)
                    msg = (
                        safe_entry.get("textPayload")
                        or (safe_entry.get("jsonPayload") if isinstance(safe_entry.get("jsonPayload"), str) else None)
                        or str(safe_entry.get("jsonPayload") or safe_entry.get("protoPayload") or "")
                    )
                    res_labels = (safe_entry.get("resource") or {}).get("labels") or {}
                    svc = str(res_labels.get("service_name") or res_labels.get("job_name") or self.project_id)[:120]
                    obs.append(
                        RawObservation(
                            source_type="logs",
                            locator=f"gcp:{self.project_id}/logs",
                            record_range=f"entry:{idx}",
                            entity=redact_sensitive_text(svc),
                            event_time=str(entry.get("timestamp") or "") or None,
                            excerpt=redact_sensitive_text(msg)[:2000],
                            provenance="raw",
                            attributes={"severity": safe_entry.get("severity"), "insertId": safe_entry.get("insertId")},
                        )
                    )
                return ReaderResult(
                    capability=capability,
                    status="ok" if obs else "empty",
                    source_mode=self.mode,
                    locator=f"gcp:{self.project_id}/logs",
                    observations=obs,
                    message="" if obs else "No matching GCP Cloud Logging entries returned",
                )
        except httpx.TimeoutException:
            return ReaderResult(
                capability=capability,
                status="error",
                source_mode=self.mode,
                locator=f"gcp:{self.project_id}/logs",
                message="GCP Cloud Logging request timed out",
            )
        except Exception as exc:
            return ReaderResult(
                capability=capability,
                status="error",
                source_mode=self.mode,
                locator=f"gcp:{self.project_id}/logs",
                message=f"GCP Cloud Logging failed ({type(exc).__name__})",
            )
