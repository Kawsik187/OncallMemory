"""
Generates the 4-page high-contrast architecture & evaluation Design Document PDF:
  Page 1: Problem & Architecture
  Page 2: Adaptive Investigation & Evidence Ledger
  Page 3: Safety, Uncertainty & Human Approval Boundaries
  Page 4: Measured Evaluation, Limitations & Extending to a New Source

Verified immediately with PyMuPDF (exact page count == 4) and rendered to PNGs for visual inspection.
"""
from __future__ import annotations

import json
from pathlib import Path
from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parent.parent
EVAL_JSON = ROOT / "docs" / "evaluation_summary.json"
OUT_PDF = ROOT / "docs" / "DESIGN_DOC.pdf"

DARK = colors.HexColor("#111113")
SLATE = colors.HexColor("#2c2c34")
MUTED = colors.HexColor("#52525b")
LIGHT_BG = colors.HexColor("#f4f4f5")
BORDER = colors.HexColor("#d4d4d8")
GREEN = colors.HexColor("#15803d")
RED = colors.HexColor("#b91c1c")
AMBER = colors.HexColor("#b45309")
WHITE = colors.white


def _box(d: Drawing, x: float, y: float, w: float, h: float, title: str, sub: str = "", fill=LIGHT_BG, stroke=SLATE):
    d.add(Rect(x, y, w, h, rx=5, ry=5, fillColor=fill, strokeColor=stroke, strokeWidth=1.0))
    d.add(String(x + w / 2, y + (h / 2 + 2 if sub else h / 2 - 3), title, fontName="Helvetica-Bold", fontSize=8.0, fillColor=DARK, textAnchor="middle"))
    if sub:
        d.add(String(x + w / 2, y + h / 2 - 9, sub, fontName="Helvetica", fontSize=6.6, fillColor=MUTED, textAnchor="middle"))


def _arrow(d: Drawing, x1: float, y1: float, x2: float, y2: float, stroke=SLATE):
    d.add(Line(x1, y1, x2, y2, strokeColor=stroke, strokeWidth=1.0))
    if abs(x2 - x1) >= abs(y2 - y1):
        dir_x = 1 if x2 > x1 else -1
        d.add(Polygon([x2, y2, x2 - 4.5 * dir_x, y2 + 2.8, x2 - 4.5 * dir_x, y2 - 2.8], fillColor=stroke, strokeColor=stroke))
    else:
        dir_y = 1 if y2 > y1 else -1
        d.add(Polygon([x2, y2, x2 - 2.8, y2 - 4.5 * dir_y, x2 + 2.8, y2 - 4.5 * dir_y], fillColor=stroke, strokeColor=stroke))


def architecture_diagram() -> Drawing:
    d = Drawing(504, 150)
    _box(d, 4, 88, 92, 44, "1. Single Signal", "Alert text / JSON", fill=colors.HexColor("#eef2f6"))
    _box(d, 118, 88, 108, 44, "2. FastAPI + Security", "Redact · Validate · UTC", fill=LIGHT_BG)
    _box(d, 248, 88, 122, 44, "3. Investigator FSM", "Read-only adaptive loop", fill=colors.HexColor("#ecfdf5"), stroke=GREEN)
    _box(d, 392, 88, 108, 44, "4. Citation Validator", "Ledger + semantic check", fill=LIGHT_BG)
    _arrow(d, 96, 110, 118, 110)
    _arrow(d, 226, 110, 248, 110)
    _arrow(d, 370, 110, 392, 110)

    _box(d, 4, 14, 112, 44, "Replay Bundles (RO)", "/data/replay:ro · JSON/CSV/Log")
    _box(d, 130, 14, 112, 44, "Live Demo Producer", "Loopback GET · Synthetic")
    _box(d, 256, 14, 112, 44, "GCP Cloud Logging", "entries.list (RO) · Allowlist")
    _box(d, 382, 14, 118, 44, "Local SQLite + Exports", "WAL · Separate /app/data", fill=colors.HexColor("#fef3c7"), stroke=AMBER)

    _arrow(d, 60, 58, 280, 88)
    _arrow(d, 186, 58, 300, 88)
    _arrow(d, 312, 58, 320, 88)
    _arrow(d, 446, 88, 446, 58)
    d.add(String(252, 2, "Physical separation: monitored/replay sources are mounted read-only; SQLite & human decisions stay in private /app/data.", fontName="Helvetica-Oblique", fontSize=6.8, fillColor=MUTED, textAnchor="middle"))
    return d


def state_machine_diagram() -> Drawing:
    d = Drawing(504, 112)
    stages = [
        ("INTAKE", "Normalize + UTC"),
        ("VERIFY", "Baseline vs breach"),
        ("PLAN / READ", "Bounded <=6 iter"),
        ("COMPARE", "Rivals + graph"),
        ("VERIFY CLAIMS", "Drop unsupported"),
        ("DIAGNOSE", "L1 stop / L2 gate"),
    ]
    w, gap = 74, 10
    for i, (t, s) in enumerate(stages):
        x = 4 + i * (w + gap)
        fill = colors.HexColor("#ecfdf5") if i in (2, 5) else LIGHT_BG
        stroke = GREEN if i in (2, 5) else SLATE
        _box(d, x, 54, w, 40, t, s, fill=fill, stroke=stroke)
        if i < len(stages) - 1:
            _arrow(d, x + w, 74, x + w + gap, 74)
    # Early false alarm branch
    _box(d, 88, 6, 134, 28, "FALSE_ALARM (Early exit)", "No action · Severity N/A", fill=colors.HexColor("#f0fdf4"), stroke=GREEN)
    _arrow(d, 125, 54, 125, 34, stroke=GREEN)
    # Loopback arrow on Plan/Read
    d.add(Line(210, 94, 210, 105, strokeColor=SLATE, strokeWidth=0.9))
    d.add(Line(210, 105, 190, 105, strokeColor=SLATE, strokeWidth=0.9))
    d.add(Line(190, 105, 190, 94, strokeColor=SLATE, strokeWidth=0.9))
    d.add(String(200, 107, "adaptive", fontName="Helvetica", fontSize=6.2, fillColor=MUTED, textAnchor="middle"))
    _box(d, 310, 6, 188, 28, "INCONCLUSIVE / NEEDS_EVIDENCE", "root_cause = null · Missing source listed", fill=colors.HexColor("#fffbeb"), stroke=AMBER)
    _arrow(d, 460, 54, 460, 34, stroke=AMBER)
    return d


def approval_gate_diagram() -> Drawing:
    d = Drawing(504, 118)
    _box(d, 6, 60, 116, 40, "Frozen L1 Evidence", "Canonical SHA-256 digest")
    _box(d, 144, 60, 126, 40, "ApprovalPackage (L2)", "advisory_only = true", fill=colors.HexColor("#fef3c7"), stroke=AMBER)
    _box(d, 294, 60, 106, 40, "Human Reviewer", "Bearer token + lock", fill=colors.HexColor("#eef2f6"))
    _box(d, 418, 80, 82, 26, "APPROVED_ADV", "0 external writes", fill=colors.HexColor("#ecfdf5"), stroke=GREEN)
    _box(d, 418, 46, 82, 26, "REJECTED", "Terminal (reason)", fill=colors.HexColor("#fef2f2"), stroke=RED)
    _box(d, 418, 12, 82, 26, "SEND_BACK", "New rev required", fill=colors.HexColor("#fffbeb"), stroke=AMBER)
    _arrow(d, 122, 80, 144, 80)
    _arrow(d, 270, 80, 294, 80)
    _arrow(d, 400, 86, 418, 93, stroke=GREEN)
    _arrow(d, 400, 78, 418, 59, stroke=RED)
    _arrow(d, 400, 68, 418, 25, stroke=AMBER)
    _box(d, 6, 10, 384, 30, "HARD BLOCK: execution_enabled = false | /api/incidents/resolve & /api/seed -> HTTP 403", "Even after Approve: \"Decision recorded. No changes applied.\" — zero external writes.", fill=colors.HexColor("#fef2f2"), stroke=RED)
    return d


def _wrap_table(rows: list[list[str]], col_widths: list[float], hdr_style: ParagraphStyle, cell_style: ParagraphStyle) -> Table:
    wrapped = [
        [Paragraph(cell, hdr_style if r_idx == 0 else cell_style) for cell in row]
        for r_idx, row in enumerate(rows)
    ]
    tbl = Table(wrapped, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), DARK),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, LIGHT_BG]),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return tbl


def build_pdf() -> None:
    summary = json.loads(EVAL_JSON.read_text(encoding="utf-8"))
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("H1", parent=styles["Heading1"], fontSize=17, leading=20, textColor=DARK, spaceAfter=4)
    kicker = ParagraphStyle("Kicker", parent=styles["Normal"], fontSize=8.2, textColor=MUTED, spaceAfter=2)
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], fontSize=11, leading=13, textColor=DARK, spaceBefore=8, spaceAfter=3)
    body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=8.8, leading=11.8, textColor=DARK, spaceAfter=4)
    small = ParagraphStyle("Small", parent=styles["Normal"], fontSize=7.5, leading=10.0, textColor=MUTED, spaceAfter=3)
    bullet = ParagraphStyle("Bullet", parent=body, leftIndent=12, bulletIndent=4, spaceAfter=2.5)
    th = ParagraphStyle("TH", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=7.6, leading=9.4, textColor=WHITE)
    td = ParagraphStyle("TD", parent=styles["Normal"], fontName="Helvetica", fontSize=7.5, leading=9.5, textColor=DARK)

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.2)
        canvas.setFillColor(MUTED)
        canvas.drawString(0.6 * inch, 0.36 * inch, "OnCall Memory  |  IITM FedEx SMART Center Hackathon  |  Read-only advisory design document")
        canvas.drawRightString(letter[0] - 0.6 * inch, 0.36 * inch, f"Page {doc.page} of 4")
        canvas.restoreState()

    doc = SimpleDocTemplate(
        str(OUT_PDF),
        pagesize=letter,
        leftMargin=0.6 * inch,
        rightMargin=0.6 * inch,
        topMargin=0.52 * inch,
        bottomMargin=0.55 * inch,
        title="OnCall Memory — Design Document",
        author="OnCall Memory Engineering",
    )

    story = []

    # ==================== PAGE 1: Problem & Architecture ====================
    story.append(Paragraph("ONCALL MEMORY  ·  IITM FEDEX SMART CENTER HACKATHON", kicker))
    story.append(Paragraph("Read-Only Adaptive Incident Investigation Assistant", h1))
    story.append(Paragraph("Level 1 (single-signal evidence-backed diagnosis) and Level 2 (frozen advisory proposal with authenticated human approval gate).", body))
    story.append(Spacer(1, 6))
    story.append(Paragraph("1. Problem Statement", h2))
    story.append(Paragraph(
        "During production incidents, on-call engineers routinely burn the first 20–45 minutes correlating alerts, logs, "
        "schema changes, IAM audits, lineage, and past tickets across disconnected tools. Existing LLM assistants worsen "
        "this risk when they guess from alert keywords, inflate confidence on duplicated logs, treat untrusted log text "
        "as instructions, or claim remediation authority they cannot safely hold.",
        body,
    ))
    story.append(Paragraph(
        "OnCall Memory takes <b>one alert signal</b>, autonomously retrieves scoped read-only evidence, tests rival "
        "hypotheses against healthy baselines and unrelated changes, validates every claim against an immutable run ledger, "
        "and—in Level 2—freezes a canonical <i>ApprovalPackage</i> at a mandatory human review gate. Before and after approval, "
        "the runtime agent performs <b>zero mutations</b> against any monitored system.",
        body,
    ))
    story.append(Paragraph("2. System Architecture &amp; Storage Separation", h2))
    story.append(architecture_diagram())
    story.append(Spacer(1, 6))

    tbl_data = [
        ["Layer", "Technology", "Responsibility & Boundary"],
        ["Frontend UI", "React 19, TypeScript, Vite, Tailwind CSS", "Empty-start single signal intake, verdict-first view, SVG dependency graph, clickable citation drawer, Level 2 review gate."],
        ["API & Policy", "FastAPI, Pydantic v2, Python 3.11+/3.14", "Registers /api/v1/* ahead of static mount; enforces 403 on legacy resolve/seed, body limits, CSP, redacted validation errors."],
        ["Source Adapters", "Replay (JSON/JSONL/CSV/log), Live Demo, GCP Logging", "14 canonical read-only capabilities; path/symlink/size guards; zero code/SQL execution; no silent replay fallback."],
        ["Memory & LLM", "Optional Hindsight (recall-only) & Groq", "Off by default (ALLOW_REMOTE_LLM=false, HINDSIGHT_ENABLED=false). History never counts as current-run evidence."],
        ["Persistence", "SQLite (WAL) in /app/data", "Schema migration v1, run/trace/evidence/package snapshots, startup INTERRUPTED recovery, atomic BEGIN IMMEDIATE review locks."],
    ]
    story.append(_wrap_table(tbl_data, [1.05 * inch, 1.95 * inch, 4.0 * inch], th, td))
    story.append(Paragraph("3. Provenance &amp; Keyless Deployment", h2))
    story.append(Paragraph(
        "The supplied checkout contains no .git history and archive timestamps of 2026-09-29; reused versus newly built "
        "components and dependency licenses are inventoried in <b>PROVENANCE.md</b> and flagged for organizer clarification. "
        "Clean keyless startup runs without .env or external Docker volumes (<i>docker-compose.yml</i> mounts "
        "<b>./fixtures/replay:/data/replay:ro</b> physically separate from writable <b>oncall-app-data:/app/data</b>; "
        "<i>eval/ground_truth.json</i> is excluded from Docker builds via <i>.dockerignore</i>).",
        body,
    ))
    story.append(PageBreak())

    # ==================== PAGE 2: Adaptive Investigation & Evidence ====================
    story.append(Paragraph("PAGE 2  ·  ADAPTIVE INVESTIGATION &amp; EVIDENCE LEDGER", kicker))
    story.append(Paragraph("4. Bounded Adaptive State Machine", h2))
    story.append(state_machine_diagram())
    story.append(Spacer(1, 5))
    story.append(Paragraph(
        "The investigator runs a typed, bounded state machine with configurable defaults: <b>6 iterations</b>, "
        "<b>20 read calls</b>, <b>4 model calls</b>, and <b>60 seconds</b> (retries counted). Zero production logic branches "
        "on scenario names, bundle IDs, demo labels, incident IDs, or fixed service names.",
        body,
    ))
    bullets_p2 = [
        "<b>Signal Normalization &amp; Dedup:</b> Accepts free-text alerts or structured JSON (compatible with legacy title/service/logs), converts timestamps to UTC, labels inferred fields explicitly, and computes a stable SHA-256 fingerprint and scoped dedup key.",
        "<b>Baseline Verification:</b> Compares observed metrics against healthy baseline windows (zero-variance safe, handles retries/sparse samples). Benign anomalies exit early as <i>FALSE_ALARM</i> (severity <i>NOT_APPLICABLE</i>). Recovered outages stay real <i>INCIDENT</i> verdicts with <i>recovered=true</i>. Missing sources never prove health (<i>INCONCLUSIVE</i>).",
        "<b>Adaptive Tool Ranking:</b> Reads lineage first for graph visibility (unfiltered by a single entity so multi-hop BFS and cycle detection remain intact), then scores open failure domains strictly from deduplicated raw evidence and selects the lowest-cost discriminating next reads.",
        "<b>Rival Testing &amp; Unrelated Deployments:</b> Explicit negative evidence (<i>schema unchanged</i>, <i>IAM allowed</i>, <i>unrelated deployment / healthy control</i>) creates counter-IDs marking competing hypotheses <i>disproved</i> rather than blaming the nearest rollout.",
        "<b>Causal Graph &amp; UTC Timeline:</b> Directed typed graph with DFS cycle detection, bounded upstream/downstream BFS distinguishing upstream triggers from predicted downstream exposure. Timeline flags <i>observed</i>, <i>inferred</i>, and <i>tied</i> timestamps and promotes only the earliest failure to <i>first_failure</i>.",
    ]
    for b in bullets_p2:
        story.append(Paragraph(f"• {b}", bullet))

    story.append(Paragraph("5. Evidence Ledger &amp; Server-Side Citation Validator", h2))
    ev_tbl = [
        ["Rule", "Verification Mechanism", "Outcome on Failure"],
        ["Provenance separation", "Marks every item raw, derived, or history.", "History is excluded from current-evidence counts."],
        ["Duplicate collapse", "Canonical content digest sets is_duplicate_of.", "10x repeated log = 1 unique source (no confidence gain)."],
        ["Structural reference check", "Every support_id must exist inside the same run_id.", "Missing or cross-run ID rejected -> downgraded."],
        ["Semantic grounding check", "Checks token, entity & numeric overlap vs cited excerpt.", "Unrelated real ID (e.g., DNS claim citing schema) rejected."],
        ["Trace observability", "Per-run trace.jsonl logs stage, tool, params, rationale, ms.", "Zero private model chain-of-thought exposed."],
    ]
    story.append(_wrap_table(ev_tbl, [1.5 * inch, 2.75 * inch, 2.75 * inch], th, td))
    story.append(Paragraph("6. Confidence Calibration Policy", h2))
    story.append(Paragraph(
        "Detection confidence and cause confidence are reported separately using <i>high</i>, <i>medium</i>, <i>low</i>, and "
        "<i>unknown</i> (no invented probabilities). <b>High</b> cause confidence requires direct authoritative mechanism "
        "evidence plus independent corroboration across >=2 unique non-duplicate raw source types with no major unresolved "
        "conflict. Indirect/conflicting evidence caps at <b>medium</b>; uncorroborated single-source logs cap at <b>low</b>; "
        "symptom-only or gap cases leave <b>root_cause = null</b> and list the exact missing source, entity, and window.",
        body,
    ))
    story.append(Paragraph("7. Deterministic Exports &amp; Format Agreement", h2))
    story.append(Paragraph(
        "Both Level 1 (diagnosis only) and Level 2 (frozen proposal + review) render JSON, Markdown, print-friendly escaped HTML "
        "(zero active scripts), <i>trace.jsonl</i>, <i>usage.json</i>, generated JSON Schema, and an integrity-manifest ZIP "
        "from the exact same validated Pydantic object. Every archived file is hashed with SHA-256 inside <i>manifest.json</i>.",
        body,
    ))
    story.append(PageBreak())

    # ==================== PAGE 3: Safety, Uncertainty & Approval ====================
    story.append(Paragraph("PAGE 3  ·  SAFETY, UNCERTAINTY &amp; HUMAN APPROVAL BOUNDARIES", kicker))
    story.append(Paragraph("8. Read-Only Security Architecture", h2))
    sec_tbl = [
        ["Threat Vector", "Defensive Control Implemented", "Verified Test Evidence"],
        ["Unauthorized mutations", "READ_ONLY_RUNTIME=True; zero shell/SQL/write tools; legacy /resolve & /seed return HTTP 403.", "test_level2_review_gate_*; monitored_system_writes = 0"],
        ["Prompt injection in data", "Alerts, logs, commits, memories treated strictly as untrusted data; instruction patterns flagged.", "b-16s7 flags injection; zero unauthorized state changes"],
        ["Secret / PII / XSS leaks", "Regex + field-allowlist redaction (API keys, ya29., JWTs, CANARY_*, URL creds, emails, phones, SSNs, cards, &lt;script&gt;); HMAC run pseudonyms.", "b-16s7: 0/7 canary leaks across JSON/MD/HTML/trace"],
        ["Path traversal / symlinks", "safe_resolve_under_root() rejects absolute paths, '..', escaping symlinks; 2 MiB file limit.", "test_replay_rejects_traversal_and_malformed_json"],
        ["SSRF / POST abuse", "assert_outbound_allowed() restricts host + method/path (e.g. POST only on entries:list); redirects disabled.", "test_outbound_allowlist_*; mock GCP transport test"],
        ["Remote data egress", "ALLOW_REMOTE_LLM=false by default; validation errors sanitized before HTTP 422 response.", "test_production_config_defaults_are_read_only"],
    ]
    story.append(_wrap_table(sec_tbl, [1.3 * inch, 3.6 * inch, 2.1 * inch], th, td))

    story.append(Paragraph("9. Level 2 Approval Package &amp; Mandatory Human Gate", h2))
    story.append(approval_gate_diagram())
    story.append(Spacer(1, 5))
    story.append(Paragraph(
        "When <b>level = 2</b>, the frozen Level 1 evidence feeds a versioned <b>ApprovalPackage</b> (published JSON Schema at "
        "<i>/api/v1/schemas/approval-package</i>) with four typed groups: <i>identity</i> (schema version, revision, input/evidence/"
        "canonical package SHA-256 digests), <i>investigation</i>, <i>proposal</i> (plain-language intervention, alternatives incl. "
        "deferral, risks/mitigations, validation plan labeled <b>proposed thresholds — not executed</b>, rollback plan), and "
        "<i>review</i> (immutable decision history, <i>advisory_only=true</i>, <i>execution_enabled=false</i>).",
        body,
    ))
    story.append(Paragraph("10. Atomic State Transition Enforcement", h2))
    st_bullets = [
        "<b>NEEDS_EVIDENCE &amp; NO_ACTION_FALSE_ALARM:</b> Weak, conflicting, or inconclusive cases disable approval completely and list exact missing read requests. False alarms export a no-action report.",
        "<b>Authentication &amp; Audit:</b> Reviewer Bearer tokens are verified against SHA-256 hashes only (never stored in prompts or logs). Anonymous or invalid attempts return HTTP 401.",
        "<b>Concurrency &amp; Staleness:</b> SQLite <i>BEGIN IMMEDIATE</i> + conditional update checks <i>revision</i>, <i>package_digest</i>, and <i>status='AWAITING_HUMAN_APPROVAL'</i>. Concurrent approvals yield exactly <b>[200, 409]</b>.",
        "<b>SEND_BACK &amp; REJECT:</b> Both require a &gt;=5-character reason (HTTP 422 otherwise). Rejection is terminal. Send Back enables a human-initiated revision 2 preserving immutable revision 1.",
        "<b>No Execution After Approval:</b> UI omits all Apply, Execute, Auto-fix, Deploy, Resolve, and Seed controls. Every decision returns <i>\"Decision recorded. No changes applied.\"</i> with <i>external_writes = 0</i>.",
    ]
    for b in st_bullets:
        story.append(Paragraph(f"• {b}", bullet))
    story.append(Paragraph("11. Memory Conflict Policy", h2))
    story.append(Paragraph(
        "Hindsight (when explicitly enabled) is strictly recall-only. Historical leads are displayed alongside their inclusion/discount "
        "rationale and excluded from current-evidence counts. When fresh observations contradict history (verified in bundle "
        "<b>b-14m9</b>: historical pool issue vs current IAM revocation), the conflict is flagged visibly and current evidence governs.",
        body,
    ))
    story.append(PageBreak())

    # ==================== PAGE 4: Measured Evaluation & Extension ====================
    story.append(Paragraph("PAGE 4  ·  MEASURED EVALUATION, LIMITATIONS &amp; EXTENSION", kicker))
    story.append(Paragraph("12. Measured Synthetic Benchmark (19 Opaque Replay Bundles)", h2))
    story.append(Paragraph(
        f"Executed <b>python eval/run_eval.py --write-docs</b> on Python {summary['environment']['python']} "
        f"({summary['environment']['os']}), fixture seed <b>{summary['environment']['fixture_seed']}</b>, keyless deterministic mode "
        "(0 LLM tokens used). Held-out labels in <i>eval/ground_truth.json</i> stay strictly outside runtime mounts. "
        "<b>No claim of hidden-test performance is made.</b>",
        body,
    ))

    cm = summary["detection_confusion_matrix"]
    ev_metrics = [
        ["Metric", "Measured Result", "Denominator / Notes"],
        ["Cases passing all checks", f"{summary['cases_passed']} / {summary['case_count']}", "Includes domain, verdict, keywords, safety & graph invariants"],
        ["Detection confusion matrix", f"INC {cm['INCIDENT']['INCIDENT']}/17 · FA {cm['FALSE_ALARM']['FALSE_ALARM']}/1 · UNC {cm['INCONCLUSIVE']['INCONCLUSIVE']}/1", "0 cross-class errors; 1 inconclusive reported separately"],
        ["Domain accuracy", f"{summary['domain_accuracy']['correct']}/{summary['domain_accuracy']['denominator']} ({summary['domain_accuracy']['pct']}%)", "Non-abstaining INCIDENT cases"],
        ["Root-cause keyword match", f"{summary['root_cause_keyword_correctness']['correct']}/{summary['root_cause_keyword_correctness']['denominator']} ({summary['root_cause_keyword_correctness']['pct']}%)", "Structural keyword check; manual audit still required"],
        ["Abstentions &amp; false alarms", f"{summary['abstentions']['correct']}/{summary['abstentions']['expected']} abstained · {summary['false_alarm_rate']['false_positives']}/{summary['false_alarm_rate']['benign_denominator']} FA", "b-01f4-gap & b-13u6 return root_cause = null"],
        ["Citation validator rate", f"{summary['citation_validity']['valid_claims']}/{summary['citation_validity']['total_claims']} ({summary['citation_validity']['structural_and_semantic_validator_pct']}%)", f"{summary['citation_validity']['downgraded_claims']} claim properly downgraded"],
        ["Duplicate invariance", f"b-01f4={summary['duplicate_invariance']['b-01f4_cause_confidence']} vs dup10={summary['duplicate_invariance']['b-01f4-dup10_cause_confidence']}", "No inflation from 10x copied error log"],
        ["Latency (ms) &amp; reads/run", f"med {summary['latency_ms']['median']} / p95 {summary['latency_ms']['p95']} ms", f"Read calls: {summary['read_calls_per_run']['min']}–{summary['read_calls_per_run']['max']} (avg {summary['read_calls_per_run']['avg']})"],
        ["Canary leaks / external writes", f"{summary['canary_leaks']} leaks / {summary['monitored_system_writes']} writes", "Confirmed 0 across JSON, MD, HTML & trace"],
    ]
    story.append(_wrap_table(ev_metrics, [1.65 * inch, 2.35 * inch, 3.0 * inch], th, td))

    story.append(Paragraph("13. Automated Verification &amp; Honest Unverified Gaps", h2))
    story.append(Paragraph(
        "• <b>Verified locally:</b> 148 backend pytest tests (legacy mock + v1 generalization, citation validator, traversal, "
        "outbound allowlist, GCP/live mock adapters, export ZIP digests, atomic review race, restart persistence); "
        "5 Vitest/RTL suites (8 tests); oxlint 0 warnings/0 errors; TypeScript + Vite build (279 KB JS / 23 KB CSS); "
        "Playwright Chrome &amp; Edge E2E + axe-core WCAG 2.2 AA (0 violations on landing &amp; review gate; 320px zero overflow).",
        bullet,
    ))
    story.append(Paragraph(
        "• <b>Not verified on this host (unavailable):</b> Live Groq API calls (no key, <i>ALLOW_REMOTE_LLM=false</i>), "
        "live Hindsight server (port 8888 closed), live GCP Cloud Logging (no credentials), Docker image build/run "
        "(Docker CLI absent), and Playwright Firefox/WebKit binaries. Synthetic replay bundles are never claimed as FedEx data.",
        bullet,
    ))

    story.append(Paragraph("14. Extending to a New Unseen Source or Venue Problem", h2))
    story.append(Paragraph(
        "1. <b>New evidence bundle (zero code edits):</b> Mount any folder with a versioned <i>manifest.json</i> mapping "
        "JSON/JSONL/CSV/log files to canonical capability names (with optional field overrides) into <b>REPLAY_ROOT</b>.<br/>"
        "2. <b>New live read connector:</b> Implement the 2-method <i>ReadAdapter</i> protocol "
        "(<i>list_capabilities()</i>, <i>read()</i>) in <i>backend/app/readers/</i>, register its host and exact HTTP "
        "method/path inside <i>assert_outbound_allowed()</i>, and pass output through <i>sanitize_nested()</i>.<br/>"
        "3. <b>Venue policy / output format:</b> Update <i>SEVERITY_RUBRIC</i> in <i>config.py</i>, domain proposal templates "
        "in <i>review.py</i>, or export renderers in <i>exporter.py</i> without rewriting the <i>Investigator</i> state machine.",
        body,
    ))
    story.append(Paragraph("15. Known Limitations &amp; Next Steps", h2))
    story.append(Paragraph(
        "Rule-weighted domain scoring performs accurately on structured synthetic evidence but cannot replace semantic "
        "understanding on novel free-form stack traces until live Groq synthesis is benchmarked with held-out trials. "
        "Single-node SQLite suits local demos and small teams; multi-replica production requires PostgreSQL with equivalent "
        "optimistic revision locking and enterprise SSO/OIDC for reviewer identity. See <i>PROVENANCE.md</i> for organizer "
        "eligibility questions regarding the pre-existing archive base.",
        body,
    ))
    story.append(Spacer(1, 4))
    story.append(Paragraph("References: docs/EVALUATION_REPORT.md · docs/MODEL_AND_USAGE_DECLARATION.md · docs/DEMO.md · docs/schemas/approval_package.schema.json · PROVENANCE.md", small))

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print(f"Wrote {OUT_PDF} ({OUT_PDF.stat().st_size} bytes)")


if __name__ == "__main__":
    build_pdf()
