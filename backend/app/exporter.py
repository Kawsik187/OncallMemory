"""
Deterministic sanitized exporters for Level 1 Diagnosis and Level 2 ApprovalPackage.
Formats: JSON, Markdown, print-friendly self-contained HTML, trace.jsonl, usage.json,
JSON Schema, and integrity-manifest ZIP bundle.
"""
from __future__ import annotations

import hashlib
import io
import json
import zipfile
from typing import Any

from app.prompts import PROMPT_VERSION
from app.security import escape_html_text, escape_markdown_text
from app.v1_models import ApprovalPackage, InvestigationRecord, TraceEvent


def approval_package_json_schema() -> dict[str, Any]:
    return ApprovalPackage.model_json_schema()


def render_record_json(record: InvestigationRecord) -> str:
    return record.model_dump_json(indent=2)


def render_record_markdown(record: InvestigationRecord) -> str:
    e = escape_markdown_text
    lines: list[str] = []
    pkg = record.approval_package
    title = f"OnCall Memory — Level {record.level} Report ({record.run_id})"
    lines.append(f"# {e(title)}")
    lines.append("")
    lines.append(f"- **State:** `{record.state.value}`")
    lines.append(f"- **Source mode:** `{record.source_mode}` ({e(record.source_set_id or 'default')})")
    lines.append(f"- **Advisory only:** `true` | **Execution enabled:** `false` | **Monitored system writes:** `0`")
    lines.append(f"- **Created (UTC):** `{record.created_at_utc}` | **Stop reason:** `{e(record.stop_reason or 'n/a')}`")
    if pkg:
        lines.append(f"- **Package ID:** `{pkg.identity.package_id}` (revision `{pkg.identity.revision}`)")
        lines.append(f"- **Input digest:** `{pkg.identity.input_digest}`")
        lines.append(f"- **Evidence digest:** `{pkg.identity.evidence_snapshot_digest}`")
        lines.append(f"- **Package digest:** `{pkg.identity.package_digest}`")
    lines.append("")

    if record.detection:
        d = record.detection
        lines.append("## Verdict & Detection")
        lines.append(f"- **Verdict:** `{d.verdict}` | **Severity:** `{d.severity}` | **Domain:** `{d.domain}`")
        lines.append(f"- **Recovered before close:** `{d.recovered}` | **Detection confidence:** `{d.detection_confidence}`")
        lines.append(f"- **Explanation:** {e(d.explanation)}")
        lines.append("")

    if record.diagnosis:
        dg = record.diagnosis
        lines.append("## Diagnosis")
        lines.append(f"- **Root cause:** {e(dg.root_cause) if dg.root_cause else '_null (insufficient direct evidence)_'}")
        lines.append(f"- **Cause confidence:** `{dg.cause_confidence}` — {e(dg.confidence_rationale)}")
        lines.append(f"- **Where:** {e(dg.where)} | **When:** `{e(dg.when)}`")
        if dg.trigger:
            lines.append(f"- **Trigger:** {e(dg.trigger)}")
        if dg.causal_chain:
            lines.append("\n### Causal Chain")
            for i, step in enumerate(dg.causal_chain, 1):
                lines.append(f"{i}. {e(step)}")
        if dg.alternatives:
            lines.append("\n### Hypotheses & Alternatives")
            for h in dg.alternatives:
                lines.append(f"- **`{h.hypothesis_id}` ({h.domain}, {h.status}, score={h.score}):** {e(h.statement)}")
                lines.append(f"  - Support IDs: `{', '.join(h.support_ids) or 'none'}` | Counter IDs: `{', '.join(h.counter_ids) or 'none'}`")
        if dg.missing_evidence:
            lines.append("\n### Missing Evidence & Gaps")
            for m in dg.missing_evidence:
                lines.append(f"- {e(m)}")
        lines.append("")

    if record.timeline:
        lines.append("## Timeline (UTC)")
        for t in record.timeline:
            lines.append(f"- `{t.event_time_utc or 'unknown'}` [{t.kind}, {t.ordering_basis}] **{e(t.entity)}**: {e(t.summary)} (refs: `{', '.join(t.evidence_ids) or 'signal'}`)")
        lines.append("")

    if record.dependencies and (record.dependencies.nodes or record.dependencies.edges):
        lines.append("## Dependency Graph")
        lines.append(f"- **Has cycle:** `{record.dependencies.has_cycle}` | **Upstream triggers:** `{', '.join(record.dependencies.upstream_triggers) or 'none'}` | **Downstream exposure:** `{', '.join(record.dependencies.downstream_exposure) or 'none'}`")
        for edge in record.dependencies.edges:
            lines.append(f"- `{e(edge.source)}` —[{e(edge.relation)}, {edge.ordering_basis}]→ `{e(edge.target)}` (refs: `{', '.join(edge.evidence_ids)}`)")
        lines.append("")

    if pkg:
        p = pkg.proposal
        lines.append("## Level 2 Advisory Proposal")
        lines.append(f"- **Proposal kind:** `{p.proposal_kind}` | **Reviewer role:** `{p.reviewer_role}` | **Reversible:** `{p.reversibility}`")
        lines.append(f"- **Recommended intervention:** {e(p.recommended_intervention) if p.recommended_intervention else '_None (no action or needs evidence)_'}")
        lines.append(f"- **Why:** {e(p.why_addresses_mechanism)}")
        lines.append(f"- **Anticipated downtime:** {e(p.anticipated_downtime)}")
        if p.alternatives:
            lines.append("\n### Alternatives")
            for a in p.alternatives:
                lines.append(f"- {e(a)}")
        if p.risks:
            lines.append("\n### Risks & Mitigations")
            for r in p.risks:
                lines.append(f"- **{e(r.risk)}** (likelihood={r.likelihood}, consequence={r.consequence}) — Mitigation: {e(r.mitigation)}")
        if p.validation_plan:
            lines.append("\n### Validation Plan (Proposed Thresholds — NOT Yet Executed)")
            for v in p.validation_plan:
                lines.append(f"- {e(v.metric_or_check)}: baseline `{e(v.baseline)}` → target `{e(v.target)}` over `{e(v.observation_window)}` (failure: {e(v.failure_threshold)}, owner: `{e(v.owner)}`)")
        lines.append("\n### Rollback Plan (NOT Yet Executed)")
        lines.append(f"- **Reversible:** `{p.rollback_plan.reversible}` | **Previous known-good:** {e(p.rollback_plan.previous_known_good_reference or 'unknown')}")
        for s in p.rollback_plan.restoration_sequence:
            lines.append(f"- {e(s)}")
        lines.append("\n### Human Review Status")
        lines.append(f"- **Status:** `{pkg.review.status}` | **Allowed decisions:** `{', '.join(pkg.review.allowed_decisions) or 'none'}`")
        for dec in pkg.review.decision_history:
            lines.append(f"- `{dec.decided_at_utc}` **{dec.decision}** by `{dec.reviewer_id}` ({dec.reviewer_role}) rev `{dec.revision}`: {e(dec.comment)} — _{e(dec.message)}_")
        lines.append("")

    # Self-contained offline evidence appendix
    lines.append("## Evidence Appendix (Sanitized)")
    for rec in record.evidence_ledger:
        dup_note = f" [duplicate of {rec.is_duplicate_of}]" if rec.is_duplicate_of else ""
        lines.append(f"- **`{rec.evidence_id}`** `{rec.provenance}`{dup_note} `{e(rec.source_type)}` `{e(rec.locator)}#{e(rec.record_range)}` ({e(rec.entity)}, `{rec.event_time or 'no-time'}`): {e(rec.excerpt[:350])}")
    lines.append("")
    return "\n".join(lines)


def render_record_html(record: InvestigationRecord) -> str:
    """Self-contained print-friendly escaped HTML report with zero active scripts."""
    e = escape_html_text
    pkg = record.approval_package
    ev_rows = "".join(
        f"<tr><td><code>{e(r.evidence_id)}</code></td><td>{e(r.provenance)}</td><td>{e(r.source_type)}</td><td>{e(r.entity)}</td><td><code>{e(r.event_time or '')}</code></td><td>{e(r.excerpt[:260])}</td></tr>"
        for r in record.evidence_ledger
    )
    pkg_block = ""
    if pkg:
        pkg_block = (
            f"<section><h2>Level 2 Proposal &amp; Human Gate</h2>"
            f"<p><strong>Package:</strong> <code>{e(pkg.identity.package_id)}</code> (rev {pkg.identity.revision}) | "
            f"<strong>Digest:</strong> <code>{e(pkg.identity.package_digest[:16])}...</code></p>"
            f"<p><strong>Status:</strong> <code>{e(pkg.review.status)}</code> | <strong>Advisory only:</strong> true | <strong>Execution enabled:</strong> false</p>"
            f"<p><strong>Intervention:</strong> {e(pkg.proposal.recommended_intervention or 'None')}</p>"
            f"<p><strong>Rollback:</strong> {e(pkg.proposal.rollback_plan.previous_known_good_reference or 'unknown')}</p></section>"
        )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>OnCall Memory Report — {e(record.run_id)}</title>
<style>
  body {{ font-family: system-ui, -apple-system, sans-serif; color: #171717; max-width: 960px; margin: 24px auto; padding: 0 20px; line-height: 1.5; }}
  h1, h2 {{ font-weight: 600; }}
  section {{ border: 1px solid #d4d4d8; border-radius: 8px; padding: 16px; margin-bottom: 16px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12px; }}
  th, td {{ border-bottom: 1px solid #e4e4e7; text-align: left; padding: 6px; vertical-align: top; }}
  code {{ background: #f4f4f5; padding: 1px 4px; border-radius: 4px; font-size: 12px; }}
</style>
</head>
<body>
  <h1>OnCall Memory — Investigation Report</h1>
  <section>
    <p><strong>Run ID:</strong> <code>{e(record.run_id)}</code> | <strong>Level:</strong> {record.level} | <strong>State:</strong> <code>{e(record.state.value)}</code> | <strong>Mode:</strong> <code>{e(record.source_mode)}</code></p>
    <p><strong>Signal:</strong> {e(record.signal.title)} (<code>{e(record.signal.service or 'unknown')}</code>)</p>
    <p><strong>Verdict:</strong> <code>{e(record.detection.verdict if record.detection else 'N/A')}</code> | <strong>Severity:</strong> <code>{e(record.detection.severity if record.detection else 'N/A')}</code> | <strong>Domain:</strong> <code>{e(record.detection.domain if record.detection else 'N/A')}</code></p>
    <p><strong>Root Cause:</strong> {e((record.diagnosis.root_cause if record.diagnosis and record.diagnosis.root_cause else 'null (insufficient direct evidence)'))}</p>
    <p><strong>Cause Confidence:</strong> <code>{e(record.diagnosis.cause_confidence if record.diagnosis else 'unknown')}</code> — {e(record.diagnosis.confidence_rationale if record.diagnosis else '')}</p>
    <p><strong>Monitored system writes:</strong> 0 (read-only invariant)</p>
  </section>
  {pkg_block}
  <section>
    <h2>Evidence Appendix (Sanitized)</h2>
    <table><thead><tr><th>ID</th><th>Provenance</th><th>Source</th><th>Entity</th><th>Event Time</th><th>Excerpt</th></tr></thead><tbody>{ev_rows}</tbody></table>
  </section>
</body>
</html>"""


def render_trace_jsonl(events: list[TraceEvent]) -> str:
    return "\n".join(ev.model_dump_json() for ev in events) + ("\n" if events else "")


def build_export_zip(record: InvestigationRecord, events: list[TraceEvent]) -> bytes:
    """Builds a sanitized self-contained export ZIP with SHA-256 manifest."""
    files: dict[str, bytes] = {
        "report.json": render_record_json(record).encode("utf-8"),
        "report.md": render_record_markdown(record).encode("utf-8"),
        "report.html": render_record_html(record).encode("utf-8"),
        "trace.jsonl": render_trace_jsonl(events).encode("utf-8"),
        "usage.json": (record.usage.model_dump_json(indent=2) if record.usage else "{}").encode("utf-8"),
        "approval_package.schema.json": json.dumps(approval_package_json_schema(), indent=2).encode("utf-8"),
        "config_reference.json": json.dumps({
            "prompt_version": PROMPT_VERSION,
            "code_revision": record.usage.code_revision if record.usage else "unknown",
            "source_mode": record.source_mode,
            "source_set_id": record.source_set_id,
            "advisory_only": True,
            "execution_enabled": False,
            "monitored_system_writes": 0,
        }, indent=2).encode("utf-8"),
    }
    if record.approval_package:
        files["approval_package.json"] = record.approval_package.model_dump_json(indent=2).encode("utf-8")

    manifest = {
        "run_id": record.run_id,
        "level": record.level,
        "state": record.state.value,
        "files": {name: hashlib.sha256(content).hexdigest() for name, content in sorted(files.items())},
    }
    files["manifest.json"] = json.dumps(manifest, indent=2).encode("utf-8")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, content in sorted(files.items()):
            zf.writestr(name, content)
    return buf.getvalue()
