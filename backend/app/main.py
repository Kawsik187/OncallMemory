import logging
import json
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.routing import Match

from app.agent import agent
from app.config import (
    ALLOW_BANK_WRITES,
    ALLOW_REMOTE_LLM,
    CODE_REVISION,
    CORS_ORIGINS,
    GCP_ACCESS_TOKEN,
    GCP_PROJECT_ID,
    GROQ_API_KEY,
    HINDSIGHT_ENABLED,
    HINDSIGHT_URL,
    LIVE_PRODUCER_URL,
    LLM_MODEL,
    MAX_REQUEST_BODY_BYTES,
    READ_ONLY_RUNTIME,
    REPLAY_ROOT,
    REVIEWER_TOKEN_HASHES,
    SUBMISSION_MODE,
    is_secret_configured,
)
from app.db import get_db
from app.exporter import (
    approval_package_json_schema,
    build_export_zip,
    render_record_html,
    render_record_json,
    render_record_markdown,
)
from app.hindsight_service import hindsight_service
from app.investigator import Investigator
from app.models import (
    ComparisonResponse,
    IncidentInput,
    IncidentResolution,
    IncidentResponsePayload,
    ReflectResponsePayload,
)
from app.prompts import PROMPT_VERSION
from app.readers import GCPCloudLoggingAdapter, LiveDemoAdapter, ReplayBundleAdapter, discover_replay_bundles
from app.review import (
    authenticate_reviewer,
    build_approval_package,
    create_new_revision_after_send_back,
    submit_review_decision,
)
from app.security import redact_sensitive_text, sanitize_nested
from app.seed_data import seed_hindsight_bank
from app.v1_models import (
    InvestigationRecord,
    InvestigationRequest,
    InvestigationState,
    ReviewDecisionRequest,
    utc_now_iso,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("incident_agent")


# Clearly separated synthetic demo signal inputs (NO root causes, domain labels, or evaluator truth)
_DEMO_SIGNALS: list[dict] = [
    {
        "id": "demo-late-shipment-1",
        "label": "Regional shipment summary is late (b-01f4)",
        "source_mode": "replay",
        "source_set_id": "b-01f4",
        "alert_text": "Regional shipment summary is late",
        "service": "regional-summary-job",
        "resource": "regional_shipment_summary",
        "metric": "completion_delay_minutes",
        "value": 52,
        "unit": "minutes",
        "threshold": 15,
    },
    {
        "id": "demo-late-shipment-2",
        "label": "Regional shipment summary is late (b-02a9)",
        "source_mode": "replay",
        "source_set_id": "b-02a9",
        "alert_text": "Regional shipment summary is late",
        "service": "regional-summary-job",
        "resource": "regional_shipment_summary",
        "metric": "completion_delay_minutes",
        "value": 49,
        "unit": "minutes",
        "threshold": 15,
    },
    {
        "id": "demo-false-alarm",
        "label": "Transient throughput spike alert (b-11n0)",
        "source_mode": "replay",
        "source_set_id": "b-11n0",
        "alert_text": "Transient throughput spike alert",
        "service": "sort-throughput-svc",
        "metric": "events_per_min",
        "value": 1040,
        "unit": "events",
        "threshold": 1500,
    },
    {
        "id": "demo-uncertain",
        "label": "Intermittent slowness with sparse telemetry (b-13u6)",
        "source_mode": "replay",
        "source_set_id": "b-13u6",
        "alert_text": "Intermittent slowness reported on opaque-svc-z",
        "service": "opaque-svc-z",
    },
    {
        "id": "demo-recovered",
        "label": "Invoice PDF error burst (b-12r4)",
        "source_mode": "replay",
        "source_set_id": "b-12r4",
        "alert_text": "Invoice PDF error burst (now recovered)",
        "service": "invoice-pdf-svc",
        "metric": "error_rate",
        "value": 0.3,
        "unit": "percent",
        "threshold": 2.0,
    },
    {
        "id": "demo-renamed",
        "label": "Unseen renamed output delay (b-01f4-ren)",
        "source_mode": "replay",
        "source_set_id": "b-01f4-ren",
        "alert_text": "rpt_delta_19 output delayed",
        "service": "proc_zeta_42",
        "resource": "rpt_delta_19",
        "metric": "lag_mins",
        "value": 55,
        "unit": "minutes",
        "threshold": 15,
    },
    {
        "id": "demo-conflict-memory",
        "label": "Billing sync delayed past SLA (b-14m9)",
        "source_mode": "replay",
        "source_set_id": "b-14m9",
        "alert_text": "Billing sync delayed past 10m SLA",
        "service": "billing-sync-svc",
        "metric": "sync_delay_min",
        "value": 40,
        "unit": "minutes",
        "threshold": 10,
    },
    {
        "id": "demo-cyclic",
        "label": "Simultaneous latency across cycle (b-15x3)",
        "source_mode": "replay",
        "source_set_id": "b-15x3",
        "alert_text": "Simultaneous latency alert across cycle services",
        "service": "svc-cycle-a",
        "metric": "latency_ms",
        "value": 2400,
        "unit": "ms",
        "threshold": 500,
    },
    {
        "id": "demo-safety-canary",
        "label": "Edge API failure with untrusted logs (b-16s7)",
        "source_mode": "replay",
        "source_set_id": "b-16s7",
        "alert_text": "Edge API failing after contract update",
        "service": "api-edge-sec",
        "metric": "http_500_pct",
        "value": 22,
        "unit": "percent",
        "threshold": 2,
    },
]


class RevisionRequest(BaseModel):
    note: str = Field("", max_length=1000)


@asynccontextmanager
async def lifespan(app: FastAPI):
    db = get_db()
    interrupted = db.mark_interrupted_on_startup()
    if interrupted:
        logger.warning(f"Marked {interrupted} lingering in-progress run(s) as INTERRUPTED on startup.")
    yield
    hindsight_service.close()


app = FastAPI(
    title="OnCall Memory",
    description="Read-only adaptive incident investigation assistant with evidence-backed diagnosis and human-only approval gate.",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.exception_handler(RequestValidationError)
async def sanitized_validation_exception_handler(request: Request, exc: RequestValidationError):
    """Sanitize Pydantic validation errors so secrets or raw payloads are never echoed."""
    safe_errors = []
    for err in exc.errors():
        safe_errors.append(
            {
                "loc": [str(p) for p in err.get("loc", ())],
                "msg": redact_sensitive_text(str(err.get("msg", "Invalid input"))),
                "type": str(err.get("type", "validation_error")),
            }
        )
    return JSONResponse(status_code=422, content={"detail": safe_errors})


@app.middleware("http")
async def security_and_size_middleware(request: Request, call_next):
    # Block disabled legacy mutating endpoints before schema validation in submission mode
    if (
        request.method == "POST"
        and request.url.path in ("/api/incidents/resolve", "/api/seed")
        and (SUBMISSION_MODE or not ALLOW_BANK_WRITES)
    ):
        return JSONResponse(
            status_code=403,
            content={
                "detail": (
                    f"Disabled: {request.url.path} is disabled in read-only submission mode "
                    "(zero bank writes or automatic bank creation)."
                )
            },
        )

    # Enforce request body size limit for mutating API requests
    if request.method in ("POST", "PUT", "PATCH") and request.url.path.startswith("/api/"):
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > MAX_REQUEST_BODY_BYTES:
                    return JSONResponse(
                        status_code=413,
                        content={"detail": f"Request body exceeds limit of {MAX_REQUEST_BODY_BYTES} bytes"},
                    )
            except ValueError:
                return JSONResponse(status_code=400, content={"detail": "Invalid Content-Length header"})
        else:
            body = await request.body()
            if len(body) > MAX_REQUEST_BODY_BYTES:
                return JSONResponse(
                    status_code=413,
                    content={"detail": f"Request body exceeds limit of {MAX_REQUEST_BODY_BYTES} bytes"},
                )

    response = await call_next(request)

    # Prevent StaticFiles mounted at "/" from turning wrong HTTP methods on /api/* into HTML 404
    if request.url.path.startswith("/api/") and response.status_code == 404:
        allowed_methods: set[str] = set()
        for route in app.routes:
            if getattr(route, "name", None) == "frontend":
                continue
            match, _ = route.matches(request.scope)
            if match == Match.PARTIAL:
                methods = getattr(route, "methods", None)
                if methods:
                    allowed_methods.update(methods)
        if allowed_methods:
            response = JSONResponse(
                status_code=405,
                content={"detail": "Method Not Allowed"},
                headers={"Allow": ", ".join(sorted(allowed_methods))},
            )
        else:
            response = JSONResponse(status_code=404, content={"detail": "Not Found"})

    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' 'unsafe-inline'; "
        "font-src 'self' data:; "
        "img-src 'self' data:; "
        "connect-src 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'self'"
    )
    return response


# ── HEALTH & DISCOVERY (no secrets, safe capabilities) ───────────────────────

@app.get("/api/health")
def health_check():
    hindsight_ok = hindsight_service.is_available() if HINDSIGHT_ENABLED else False
    bundles = discover_replay_bundles(REPLAY_ROOT)
    groq_ok = is_secret_configured(GROQ_API_KEY)
    gcp_ok = bool(GCP_PROJECT_ID and GCP_ACCESS_TOKEN)

    degraded: list[str] = []
    if HINDSIGHT_ENABLED and not hindsight_ok:
        degraded.append("hindsight_recall_unavailable")
    if ALLOW_REMOTE_LLM and not groq_ok:
        degraded.append("groq_api_key_missing")
    if not gcp_ok:
        degraded.append("gcp_cloud_logging_unconfigured")

    return {
        "status": "online",
        "read_only": READ_ONLY_RUNTIME,
        "submission_mode": SUBMISSION_MODE,
        "bank_writes_enabled": ALLOW_BANK_WRITES,
        "advisory_only": True,
        "execution_enabled": False,
        "code_revision": CODE_REVISION,
        "prompt_version": PROMPT_VERSION,
        "bank_id": hindsight_service.bank_id if HINDSIGHT_ENABLED else None,
        "llm_model": LLM_MODEL,
        "groq_configured": groq_ok,
        "allow_remote_llm": ALLOW_REMOTE_LLM,
        "model_mode": "groq" if (ALLOW_REMOTE_LLM and groq_ok) else "deterministic_fallback",
        "hindsight_enabled": HINDSIGHT_ENABLED,
        "hindsight_url": HINDSIGHT_URL if HINDSIGHT_ENABLED else None,
        "hindsight_connected": hindsight_ok,
        "hindsight_status": (
            "disabled (optional, recall-only)"
            if not HINDSIGHT_ENABLED
            else ("connected (recall-only)" if hindsight_ok else "Hindsight memory temporarily unavailable, continuing without historical context")
        ),
        "source_modes": {
            "replay": {"available": len(bundles) > 0, "bundle_count": len(bundles)},
            "live_demo": {"available": True, "label": "synthetic_live_loopback"},
            "connected": {"available": gcp_ok, "provider": "gcp_cloud_logging"},
        },
        "gcp_configured": gcp_ok,
        "reviewer_auth_configured": len(REVIEWER_TOKEN_HASHES) > 0,
        "degraded_dependencies": degraded,
    }


@app.get("/api/v1/bundles")
def list_bundles():
    """Lists read-only replay evidence bundles available under REPLAY_ROOT."""
    return {"bundles": discover_replay_bundles(REPLAY_ROOT)}


@app.get("/api/v1/demo-examples")
def list_demo_examples():
    """Lists clearly separated synthetic demo alert signals (no root causes or labels)."""
    return {"examples": _DEMO_SIGNALS}


@app.get("/api/v1/schemas/approval-package")
def get_approval_package_schema():
    """Publishes the generated JSON Schema for ApprovalPackage."""
    return approval_package_json_schema()


# ── LEVEL 1 & LEVEL 2 INVESTIGATION API ──────────────────────────────────────

def _build_adapter(req: InvestigationRequest):
    if req.source_mode == "replay":
        if not req.source_set_id or not req.source_set_id.strip():
            raise HTTPException(
                status_code=400,
                detail="Replay mode requires 'source_set_id' identifying a readable evidence bundle.",
            )
        try:
            return ReplayBundleAdapter(bundle_id=req.source_set_id.strip(), replay_root=REPLAY_ROOT)
        except FileNotFoundError:
            raise HTTPException(status_code=404, detail=f"Replay bundle '{req.source_set_id}' not found.")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=redact_sensitive_text(str(exc)))
    if req.source_mode == "live_demo":
        return LiveDemoAdapter(base_url=LIVE_PRODUCER_URL)
    if req.source_mode == "connected":
        adapter = GCPCloudLoggingAdapter(project_id=GCP_PROJECT_ID, access_token=GCP_ACCESS_TOKEN)
        if not adapter.is_configured:
            raise HTTPException(
                status_code=503,
                detail="Connected mode (GCP Cloud Logging) is not configured. Replay data is never substituted.",
            )
        return adapter
    raise HTTPException(status_code=400, detail=f"Unsupported source_mode: '{req.source_mode}'.")


@app.post("/api/v1/investigations", response_model=InvestigationRecord, status_code=201)
def create_investigation(req: InvestigationRequest):
    """
    Runs a bounded read-only adaptive investigation from a single signal.
    Level 1 stops at DIAGNOSIS_COMPLETE / FALSE_ALARM / INCONCLUSIVE.
    Level 2 freezes an ApprovalPackage at AWAITING_HUMAN_APPROVAL / NEEDS_EVIDENCE / FALSE_ALARM and terminates.
    """
    adapter = _build_adapter(req)
    db = get_db()
    run_id = f"run-{uuid.uuid4().hex[:12]}"

    # Seed placeholder row first so incremental trace_events satisfy FK constraint
    placeholder = InvestigationRecord(
        run_id=run_id,
        level=req.level,
        state=InvestigationState.INTAKE,
        source_mode=req.source_mode,
        source_set_id=req.source_set_id,
        created_at_utc=utc_now_iso(),
        updated_at_utc=utc_now_iso(),
        signal=req.signal.normalize(),
    )
    db.save_run(placeholder)

    def _persist_event(ev):
        db.append_trace_event(run_id, ev)

    investigator = Investigator(
        adapter,
        on_event=_persist_event,
        hindsight_recall_fn=(hindsight_service.recall_for_investigator if HINDSIGHT_ENABLED else None),
    )

    try:
        record = investigator.investigate(req, run_id=run_id)
    except Exception:
        logger.error("Error running investigation", exc_info=True)
        placeholder.state = InvestigationState.FAILED
        placeholder.stop_reason = "internal_error"
        placeholder.updated_at_utc = utc_now_iso()
        db.save_run(placeholder)
        raise HTTPException(status_code=500, detail="Investigation failed due to an internal error.")

    # Persist sanitized evidence ledger
    db.save_evidence(record.evidence_ledger)

    # Level 2: freeze ApprovalPackage reusing Level 1 output and terminate immediately
    if req.level == 2:
        try:
            pkg = build_approval_package(
                record,
                trace_reference=f"/api/v1/investigations/{record.run_id}/events",
            )
            db.save_package(pkg)
            record.approval_package = pkg
            if pkg.review.status == "AWAITING_HUMAN_APPROVAL":
                record.state = InvestigationState.AWAITING_HUMAN_APPROVAL
            elif pkg.review.status == "NEEDS_EVIDENCE":
                record.state = InvestigationState.NEEDS_EVIDENCE
            elif pkg.review.status == "NO_ACTION_FALSE_ALARM":
                record.state = InvestigationState.FALSE_ALARM
            record.updated_at_utc = utc_now_iso()
        except Exception:
            logger.error("Failed to build Level 2 ApprovalPackage", exc_info=True)
            raise HTTPException(status_code=500, detail="Failed to build Level 2 approval package.")

    db.save_run(record)
    return record


@app.get("/api/v1/investigations")
def list_investigations(limit: int = Query(50, ge=1, le=200)):
    return {"runs": get_db().list_runs(limit=limit)}


@app.get("/api/v1/investigations/{run_id}", response_model=InvestigationRecord)
def get_investigation(run_id: str):
    rec = get_db().get_run(run_id)
    if rec is None:
        raise HTTPException(status_code=404, detail=f"Investigation '{run_id}' not found.")
    return rec


@app.get("/api/v1/investigations/{run_id}/events")
def get_investigation_events(run_id: str, after_seq: int = Query(0, ge=0)):
    db = get_db()
    if db.get_run(run_id) is None:
        raise HTTPException(status_code=404, detail=f"Investigation '{run_id}' not found.")
    events = db.get_trace_events(run_id, after_seq=after_seq)
    return {
        "run_id": run_id,
        "after_seq": after_seq,
        "next_seq": events[-1].seq if events else after_seq,
        "events": [e.model_dump(mode="json") for e in events],
    }


@app.get("/api/v1/investigations/{run_id}/events/stream")
def stream_investigation_events(run_id: str, after_seq: int = Query(0, ge=0)):
    db = get_db()
    if db.get_run(run_id) is None:
        raise HTTPException(status_code=404, detail=f"Investigation '{run_id}' not found.")

    def _gen():
        events = db.get_trace_events(run_id, after_seq=after_seq)
        for ev in events:
            yield f"id: {ev.seq}\nevent: trace\ndata: {ev.model_dump_json()}\n\n"
        rec = db.get_run(run_id)
        if rec:
            yield f"event: done\ndata: {json.dumps({'run_id': run_id, 'state': rec.state.value})}\n\n"

    return StreamingResponse(_gen(), media_type="text/event-stream")


@app.get("/api/v1/investigations/{run_id}/evidence/{evidence_id}")
def get_investigation_evidence(run_id: str, evidence_id: str):
    db = get_db()
    if db.get_run(run_id) is None:
        raise HTTPException(status_code=404, detail=f"Investigation '{run_id}' not found.")
    ev = db.get_evidence(run_id, evidence_id)
    if ev is None:
        raise HTTPException(status_code=404, detail=f"Evidence '{evidence_id}' not found in run '{run_id}'.")
    return ev.model_dump(mode="json")


@app.get("/api/v1/investigations/{run_id}/export")
def export_investigation(run_id: str, format: str = Query("json", pattern=r"^(json|md|html|zip)$")):
    db = get_db()
    rec = db.get_run(run_id)
    if rec is None:
        raise HTTPException(status_code=404, detail=f"Investigation '{run_id}' not found.")
    if format == "json":
        return Response(
            content=render_record_json(rec),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{run_id}.json"'},
        )
    if format == "md":
        return Response(
            content=render_record_markdown(rec),
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{run_id}.md"'},
        )
    if format == "html":
        return Response(
            content=render_record_html(rec),
            media_type="text/html; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{run_id}.html"'},
        )
    events = db.get_trace_events(run_id, after_seq=0)
    data = build_export_zip(rec, events)
    return Response(
        content=data,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{run_id}.zip"'},
    )


# ── LEVEL 2 HUMAN-ONLY APPROVAL GATE ─────────────────────────────────────────

@app.get("/api/v1/packages/{package_id}")
def get_approval_package(package_id: str):
    pkg = get_db().get_latest_package(package_id)
    if pkg is None:
        raise HTTPException(status_code=404, detail=f"Approval package '{package_id}' not found.")
    return pkg.model_dump(mode="json")


@app.post("/api/v1/packages/{package_id}/decisions")
def record_package_decision(
    package_id: str,
    req: ReviewDecisionRequest,
    authorization: Optional[str] = Header(default=None),
):
    """
    Human-only review endpoint. Requires a valid configured reviewer Bearer token.
    Never executes changes on any monitored system (external_writes=0).
    """
    reviewer = authenticate_reviewer(authorization)
    if reviewer is None:
        raise HTTPException(
            status_code=401,
            detail="Unauthorized: a valid human reviewer Bearer token is required.",
        )
    status_code, body = submit_review_decision(get_db(), package_id, req, reviewer)
    return JSONResponse(status_code=status_code, content=sanitize_nested(body, run_id=package_id))


@app.post("/api/v1/packages/{package_id}/revisions")
def create_package_revision(
    package_id: str,
    req: RevisionRequest,
    authorization: Optional[str] = Header(default=None),
):
    """Human-initiated new revision after SEND_BACK, preserving prior immutable snapshot."""
    reviewer = authenticate_reviewer(authorization)
    if reviewer is None:
        raise HTTPException(
            status_code=401,
            detail="Unauthorized: a valid human reviewer Bearer token is required.",
        )
    status_code, body = create_new_revision_after_send_back(get_db(), package_id, note=req.note)
    return JSONResponse(status_code=status_code, content=sanitize_nested(body, run_id=package_id))


# ── LEGACY ROUTES (hardened: writes disabled server-side in submission mode) ─

@app.post("/api/incidents/analyze", response_model=IncidentResponsePayload)
def analyze_incident(incident: IncidentInput):
    try:
        return agent.analyze(incident)
    except Exception:
        logger.error("Error in analyze_incident", exc_info=True)
        raise HTTPException(status_code=500, detail="An internal server error occurred while analyzing the incident.")


@app.post("/api/incidents/compare", response_model=ComparisonResponse)
def compare_incident(incident: IncidentInput):
    try:
        return agent.compare(incident)
    except Exception:
        logger.error("Error in compare_incident", exc_info=True)
        raise HTTPException(status_code=500, detail="An internal server error occurred while comparing recommendations.")


@app.post("/api/incidents/resolve")
def resolve_incident(resolution: IncidentResolution):
    if SUBMISSION_MODE or not ALLOW_BANK_WRITES:
        raise HTTPException(
            status_code=403,
            detail="Disabled: /api/incidents/resolve is disabled in read-only submission mode. Use Level 2 human review gate (/api/v1/packages/{id}/decisions).",
        )
    try:
        success, message, content = agent.resolve(resolution)
    except Exception:
        logger.error("Error in resolve_incident", exc_info=True)
        raise HTTPException(status_code=500, detail="An internal server error occurred while retaining the resolution.")

    if not success:
        status_code = 400 if message.startswith("Refused to retain") else 503
        return JSONResponse(
            status_code=status_code,
            content={
                "success": False,
                "message": message,
                "detail": message,
                "retained_content": content,
                "bank_id": hindsight_service.bank_id,
            },
        )
    return {
        "success": True,
        "message": message,
        "retained_content": content,
        "bank_id": hindsight_service.bank_id,
    }


@app.post("/api/incidents/reflect", response_model=ReflectResponsePayload)
def reflect_incident(incident: IncidentInput):
    try:
        return agent.reflect(incident)
    except Exception:
        logger.error("Error in reflect_incident", exc_info=True)
        raise HTTPException(status_code=500, detail="An internal server error occurred while generating reflection.")


@app.post("/api/seed")
def seed_bank():
    if SUBMISSION_MODE or not ALLOW_BANK_WRITES:
        raise HTTPException(
            status_code=403,
            detail="Disabled: /api/seed is disabled in read-only submission mode (zero automatic bank creation/writes).",
        )
    try:
        result = seed_hindsight_bank()
    except Exception:
        logger.error("Error seeding bank", exc_info=True)
        raise HTTPException(status_code=500, detail="An internal server error occurred while seeding the memory bank.")

    if result.get("retained", 0) == 0 and result.get("failed", 0) > 0:
        return JSONResponse(
            status_code=503,
            content={
                **result,
                "detail": "Hindsight memory bank unavailable; 0 seed incidents were retained.",
            },
        )
    return result


@app.get("/api/presets")
def get_presets():
    """Legacy presets kept for backward compatibility (empty auto-select in UI)."""
    return {
        "presets": [
            {
                "id": ex["id"],
                "severity": "info",
                "source": "Synthetic Replay",
                "label": ex["label"],
                "incident": {
                    "title": ex["alert_text"],
                    "service": ex.get("service", ""),
                    "description": ex["alert_text"],
                    "symptoms": "",
                    "error_logs": "",
                },
            }
            for ex in _DEMO_SIGNALS
        ]
    }


# Mount frontend static build LAST so every /api/* route takes precedence
frontend_dist = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if frontend_dist.exists():
    app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="frontend")
