"""
Read-only adapter for the separate local synthetic live producer (scripts/live_producer.py).
Reads strictly via allowlisted loopback HTTP GET (or read-only snapshot files).
Cannot start, configure, pause, or influence the producer in any way.
"""
from __future__ import annotations

from typing import Optional
from urllib.parse import urlparse
import httpx

from app.config import LIVE_PRODUCER_URL
from app.readers.base import (
    ALLOWED_READ_CAPABILITIES,
    RawObservation,
    ReaderResult,
    validate_read_request,
)
from app.security import assert_outbound_allowed, redact_sensitive_text, sanitize_nested


class LiveDemoAdapter:
    mode = "live_demo"

    def __init__(
        self,
        base_url: str = LIVE_PRODUCER_URL,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        parsed = urlparse(self.base_url)
        host = (parsed.hostname or "").lower()
        if host not in {"127.0.0.1", "localhost"}:
            raise ValueError("Live demo producer adapter is restricted to loopback addresses only")
        self._allowed_hosts = {host}
        self._transport = transport

    def list_capabilities(self) -> dict[str, str]:
        url = f"{self.base_url}/telemetry/capabilities"
        try:
            assert_outbound_allowed(url, "GET", self._allowed_hosts)
            with httpx.Client(transport=self._transport, timeout=3.0) as client:
                resp = client.get(url)
                if resp.status_code == 200:
                    data = resp.json()
                    available = set(data.get("capabilities", []))
                    return {
                        cap: ("available" if cap in available else "unavailable")
                        for cap in ALLOWED_READ_CAPABILITIES
                    }
        except Exception:
            pass
        return {cap: "unavailable" for cap in ALLOWED_READ_CAPABILITIES}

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
        url = f"{self.base_url}/telemetry/{capability}"
        try:
            assert_outbound_allowed(
                url,
                "GET",
                self._allowed_hosts,
                allowed_ops={f"{urlparse(url).hostname}:/telemetry/{capability}": {"GET"}},
            )
            with httpx.Client(transport=self._transport, timeout=5.0, follow_redirects=False) as client:
                resp = client.get(url, params={"limit": safe_limit})
                if resp.status_code == 404:
                    return ReaderResult(
                        capability=capability,
                        status="unavailable",
                        source_mode=self.mode,
                        locator=f"synthetic-live:{capability}",
                        message=f"Synthetic live producer does not expose '{capability}'",
                    )
                if resp.status_code >= 400:
                    return ReaderResult(
                        capability=capability,
                        status="error",
                        source_mode=self.mode,
                        locator=f"synthetic-live:{capability}",
                        message=f"Synthetic live producer returned HTTP {resp.status_code}",
                    )
                data = resp.json()
                rows = data.get("records", []) if isinstance(data, dict) else []
                obs: list[RawObservation] = []
                for idx, row in enumerate(rows[:safe_limit], 1):
                    if not isinstance(row, dict):
                        continue
                    safe_row = sanitize_nested(row, run_id=run_id)
                    val = row.get("value")
                    measured = float(val) if isinstance(val, (int, float)) and not isinstance(val, bool) else None
                    obs.append(
                        RawObservation(
                            source_type=capability,
                            locator=f"synthetic-live:{capability}",
                            record_range=f"event:{idx}",
                            entity=redact_sensitive_text(str(safe_row.get("entity") or safe_row.get("service") or "synthetic-node"))[:120],
                            event_time=str(row.get("event_time") or row.get("timestamp") or "") or None,
                            excerpt=redact_sensitive_text(str(safe_row.get("message") or safe_row))[:2000],
                            measured_value=measured,
                            unit=str(safe_row.get("unit")) if safe_row.get("unit") else None,
                            window=str(safe_row.get("window")) if safe_row.get("window") else None,
                            provenance="raw",
                            attributes={**safe_row, "synthetic_live": True},
                        )
                    )
                return ReaderResult(
                    capability=capability,
                    status="ok" if obs else "empty",
                    source_mode=self.mode,
                    locator=f"synthetic-live:{capability}",
                    observations=obs,
                    message="" if obs else "No synthetic live records emitted yet",
                )
        except ValueError as exc:
            return ReaderResult(
                capability=capability,
                status="error",
                source_mode=self.mode,
                locator=f"synthetic-live:{capability}",
                message=f"Blocked unsafe request: {exc}",
            )
        except Exception as exc:
            return ReaderResult(
                capability=capability,
                status="unavailable",
                source_mode=self.mode,
                locator=f"synthetic-live:{capability}",
                message=f"Synthetic live producer unreachable ({type(exc).__name__}). Start scripts/live_producer.py — replay data is never substituted.",
            )
