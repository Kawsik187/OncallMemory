"""Read-only versioned evidence bundle adapter (JSON, JSONL, CSV, bounded plain-text logs)."""
from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel, Field

from app.config import MAX_BUNDLE_FILE_BYTES, MAX_TOOL_OUTPUT_BYTES, REPLAY_ROOT
from app.readers.base import (
    ALLOWED_READ_CAPABILITIES,
    ALLOWED_READ_CAPABILITY_SET,
    RawObservation,
    ReaderResult,
    validate_read_request,
)
from app.security import redact_sensitive_text, safe_resolve_under_root, sanitize_nested


class BundleSourceSpec(BaseModel):
    path: str = Field(..., min_length=1, max_length=240)
    format: str = Field("json", pattern=r"^(json|jsonl|csv|log|txt)$")
    available: bool = True
    schema_version: str = "1.0"
    entity_field: Optional[str] = None
    time_field: Optional[str] = None
    message_field: Optional[str] = None
    value_field: Optional[str] = None
    unit_field: Optional[str] = None
    window_field: Optional[str] = None
    unavailable_reason: Optional[str] = None


class BundleManifest(BaseModel):
    manifest_version: str = "1.0"
    bundle_id: str
    description: str = ""
    fixture_seed: Optional[str] = None
    time_range: dict[str, str] = Field(default_factory=dict)
    sources: dict[str, BundleSourceSpec] = Field(default_factory=dict)


def discover_replay_bundles(replay_root: Path = REPLAY_ROOT) -> list[dict[str, Any]]:
    """Lists readable bundle manifests under replay_root without exposing absolute host paths."""
    root = Path(replay_root)
    if not root.exists() or not root.is_dir():
        return []
    bundles: list[dict[str, Any]] = []
    for child in sorted(root.iterdir()):
        if not child.is_dir() or child.is_symlink():
            continue
        manifest_path = child / "manifest.json"
        if not manifest_path.exists():
            continue
        try:
            manifest = BundleManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
            bundles.append({
                "bundle_id": manifest.bundle_id,
                "folder": child.name,
                "manifest_version": manifest.manifest_version,
                "description": manifest.description,
                "fixture_seed": manifest.fixture_seed,
                "time_range": manifest.time_range,
                "capabilities": sorted(k for k, v in manifest.sources.items() if v.available),
                "unavailable_capabilities": sorted(k for k, v in manifest.sources.items() if not v.available),
            })
        except Exception:
            continue
    return bundles


class ReplayBundleAdapter:
    mode = "replay"

    def __init__(self, bundle_id: str, replay_root: Path = REPLAY_ROOT) -> None:
        self.replay_root = Path(replay_root)
        self.bundle_id = bundle_id.strip()
        if not self.bundle_id or "/" in self.bundle_id or "\\" in self.bundle_id or ".." in self.bundle_id:
            raise ValueError(f"Invalid replay bundle_id: '{bundle_id}'")

        # Locate by folder name or manifest.bundle_id (supports unseen mounted folders without edits!)
        bundle_dir: Optional[Path] = None
        direct = safe_resolve_under_root(self.replay_root, self.bundle_id)
        if direct.exists() and direct.is_dir() and (direct / "manifest.json").exists():
            bundle_dir = direct
        elif self.replay_root.exists():
            for child in self.replay_root.iterdir():
                if not child.is_dir() or child.is_symlink():
                    continue
                mf = child / "manifest.json"
                if mf.exists():
                    try:
                        m = BundleManifest.model_validate_json(mf.read_text(encoding="utf-8"))
                        if m.bundle_id == self.bundle_id:
                            bundle_dir = child
                            break
                    except Exception:
                        continue

        if bundle_dir is None:
            raise FileNotFoundError(f"Replay bundle '{self.bundle_id}' not found under replay root")

        self.bundle_dir = bundle_dir
        manifest_path = safe_resolve_under_root(self.bundle_dir, "manifest.json")
        if manifest_path.stat().st_size > MAX_BUNDLE_FILE_BYTES:
            raise ValueError("Bundle manifest exceeds size limit")
        self.manifest = BundleManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
        # Refuse unknown source capabilities inside manifest
        for cap in self.manifest.sources:
            if cap not in ALLOWED_READ_CAPABILITY_SET:
                raise ValueError(f"Manifest declares unsupported capability '{cap}'")

    def list_capabilities(self) -> dict[str, str]:
        return {
            cap: ("available" if (cap in self.manifest.sources and self.manifest.sources[cap].available) else "unavailable")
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
        spec = self.manifest.sources.get(capability)
        if spec is None:
            return ReaderResult(
                capability=capability,
                status="unavailable",
                source_mode=self.mode,
                locator=f"bundle:{self.manifest.bundle_id}/{capability}",
                message=f"Source '{capability}' is not configured in bundle '{self.manifest.bundle_id}'",
            )
        if not spec.available:
            return ReaderResult(
                capability=capability,
                status="unavailable",
                source_mode=self.mode,
                locator=f"bundle:{self.manifest.bundle_id}/{spec.path}",
                message=spec.unavailable_reason or f"Source '{capability}' marked unavailable in manifest",
            )

        try:
            file_path = safe_resolve_under_root(self.bundle_dir, spec.path)
        except ValueError as exc:
            return ReaderResult(
                capability=capability,
                status="error",
                source_mode=self.mode,
                locator=f"bundle:{self.manifest.bundle_id}/{spec.path}",
                message=f"Unsafe path rejected: {exc}",
            )

        if not file_path.exists() or not file_path.is_file():
            return ReaderResult(
                capability=capability,
                status="unavailable",
                source_mode=self.mode,
                locator=f"bundle:{self.manifest.bundle_id}/{spec.path}",
                message=f"File '{spec.path}' missing from bundle",
            )

        if file_path.stat().st_size > MAX_BUNDLE_FILE_BYTES:
            return ReaderResult(
                capability=capability,
                status="error",
                source_mode=self.mode,
                locator=f"bundle:{self.manifest.bundle_id}/{spec.path}",
                message=f"File '{spec.path}' exceeds maximum size of {MAX_BUNDLE_FILE_BYTES} bytes",
            )

        try:
            raw_text = file_path.read_text(encoding="utf-8", errors="replace")
            observations, truncated = self._parse_file(capability, spec, raw_text, safe_limit, run_id)
        except Exception as exc:
            return ReaderResult(
                capability=capability,
                status="error",
                source_mode=self.mode,
                locator=f"bundle:{self.manifest.bundle_id}/{spec.path}",
                message=f"Malformed {spec.format} payload in '{spec.path}': {type(exc).__name__}",
            )

        # Optional lightweight filtering by entity / query while retaining broad visibility.
        # Never pre-filter 'lineage' by a single entity: multi-hop BFS and cycle detection need full edges.
        if capability != "lineage" and (entity or query):
            needle_entity = (entity or "").strip().lower()
            needle_query = (query or "").strip().lower()
            matched = [
                o
                for o in observations
                if (not needle_entity or needle_entity in o.entity.lower() or needle_entity in o.excerpt.lower())
                and (not needle_query or needle_query in o.excerpt.lower() or needle_query in o.entity.lower())
            ]
            # Only filter down if matches exist; otherwise keep all bounded observations so decisive upstream items aren't hidden
            if matched:
                observations = matched

        return ReaderResult(
            capability=capability,
            status="ok" if observations else "empty",
            source_mode=self.mode,
            locator=f"bundle:{self.manifest.bundle_id}/{spec.path}",
            observations=observations[:safe_limit],
            truncated=truncated or len(observations) > safe_limit,
            message="" if observations else f"No records returned from '{spec.path}'",
        )

    def _parse_file(
        self,
        capability: str,
        spec: BundleSourceSpec,
        raw_text: str,
        limit: int,
        run_id: str,
    ) -> tuple[list[RawObservation], bool]:
        provenance = "history" if capability == "historical_incidents" else "raw"
        base_locator = f"bundle:{self.manifest.bundle_id}/{spec.path}"
        obs: list[RawObservation] = []
        total_bytes = 0
        truncated = False

        def add_obs(item: RawObservation) -> bool:
            nonlocal total_bytes, truncated
            total_bytes += len(item.excerpt.encode("utf-8"))
            if total_bytes > MAX_TOOL_OUTPUT_BYTES or len(obs) >= limit * 2:
                truncated = True
                return False
            obs.append(item)
            return True

        fmt = spec.format
        if fmt == "json":
            data = json.loads(raw_text)
            rows = data if isinstance(data, list) else (data.get("records") if isinstance(data, dict) and isinstance(data.get("records"), list) else [data])
            for idx, row in enumerate(rows, 1):
                if isinstance(row, dict):
                    item = self._row_to_obs(capability, base_locator, f"record:{idx}", row, spec, provenance, run_id)
                else:
                    item = RawObservation(
                        source_type=capability,
                        locator=base_locator,
                        record_range=f"record:{idx}",
                        entity="bundle",
                        event_time=None,
                        excerpt=redact_sensitive_text(str(row))[:2000],
                        provenance=provenance,  # type: ignore[arg-type]
                    )
                if not add_obs(item):
                    break

        elif fmt == "jsonl":
            for line_no, line in enumerate(raw_text.splitlines(), 1):
                if not line.strip():
                    continue
                row = json.loads(line)
                if not isinstance(row, dict):
                    continue
                item = self._row_to_obs(capability, base_locator, f"line:{line_no}", row, spec, provenance, run_id)
                if not add_obs(item):
                    break

        elif fmt == "csv":
            reader = csv.DictReader(io.StringIO(raw_text))
            for row_no, row in enumerate(reader, 2):  # header is line 1
                item = self._row_to_obs(capability, base_locator, f"row:{row_no}", dict(row), spec, provenance, run_id)
                if not add_obs(item):
                    break

        else:  # plain-text log / txt
            for line_no, line in enumerate(raw_text.splitlines(), 1):
                if not line.strip():
                    continue
                safe_line = redact_sensitive_text(line)[:2000]
                item = RawObservation(
                    source_type=capability,
                    locator=base_locator,
                    record_range=f"line:{line_no}",
                    entity=self._infer_entity_from_line(safe_line),
                    event_time=self._infer_time_from_line(safe_line),
                    excerpt=safe_line,
                    provenance=provenance,  # type: ignore[arg-type]
                )
                if not add_obs(item):
                    break

        return obs, truncated

    def _row_to_obs(
        self,
        capability: str,
        locator: str,
        record_range: str,
        row: dict[str, Any],
        spec: BundleSourceSpec,
        provenance: str,
        run_id: str,
    ) -> RawObservation:
        safe_row = sanitize_nested(row, run_id=run_id)
        entity_key = spec.entity_field or next((k for k in ("entity", "service", "job", "job_id", "resource", "table", "dataset", "principal", "source", "to", "from") if k in row and row[k]), None)
        time_key = spec.time_field or next((k for k in ("event_time", "timestamp", "time", "occurred_at", "deployed_at", "changed_at", "ts", "date") if k in row and row[k]), None)
        msg_key = spec.message_field or next((k for k in ("message", "excerpt", "summary", "error", "detail", "diff", "sql", "description", "text", "content", "title") if k in row and row[k]), None)
        val_key = spec.value_field or next((k for k in ("value", "measured_value", "latency_ms", "error_rate", "delay_minutes", "count", "null_rate", "status_code") if k in row and row[k] is not None), None)
        unit_key = spec.unit_field or ("unit" if "unit" in row else None)
        win_key = spec.window_field or ("window" if "window" in row else None)

        raw_val = row.get(val_key) if val_key else None
        measured_val: Optional[float] = None
        if raw_val is not None and not isinstance(raw_val, bool):
            try:
                measured_val = float(raw_val)
            except (TypeError, ValueError):
                measured_val = None

        if msg_key and safe_row.get(msg_key):
            excerpt_parts = [str(safe_row[msg_key])]
            # Append concise structured context keys that matter for semantic validation
            for extra_k in ("status", "action", "result", "error_code", "column", "missing_column", "added_fields", "removed_fields", "renamed_fields", "from", "to", "relation", "ordering_basis", "baseline_mean", "baseline_std", "threshold", "role", "permission", "outcome", "deployment_id", "version", "note"):
                if extra_k in safe_row and safe_row[extra_k] not in (None, "", []):
                    excerpt_parts.append(f"{extra_k}={safe_row[extra_k]}")
            excerpt = redact_sensitive_text(" | ".join(excerpt_parts))[:2000]
        else:
            excerpt = redact_sensitive_text(json.dumps(safe_row, ensure_ascii=False, default=str))[:2000]

        return RawObservation(
            source_type=capability,
            locator=locator,
            record_range=record_range,
            entity=redact_sensitive_text(str(safe_row.get(entity_key, "unknown")))[:120] if entity_key else "unknown",
            event_time=str(row.get(time_key)) if time_key and row.get(time_key) is not None else None,
            excerpt=excerpt,
            measured_value=measured_val,
            unit=str(safe_row.get(unit_key))[:40] if unit_key and safe_row.get(unit_key) is not None else None,
            window=str(safe_row.get(win_key))[:80] if win_key and safe_row.get(win_key) is not None else None,
            provenance=provenance,  # type: ignore[arg-type]
            attributes=safe_row,
        )

    @staticmethod
    def _infer_entity_from_line(line: str) -> str:
        import re
        m = re.search(r"\b(?:service|svc|job|resource|dataset|table)=([A-Za-z0-9_.\-/]+)", line, re.I)
        return m.group(1)[:120] if m else "log"

    @staticmethod
    def _infer_time_from_line(line: str) -> Optional[str]:
        import re
        m = re.search(r"\b(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2}))\b", line)
        return m.group(1) if m else None
