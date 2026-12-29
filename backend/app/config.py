import hashlib
import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file from project root or current working dir (never printed or exposed)
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
for _candidate in (_PROJECT_ROOT / ".env", Path.cwd() / ".env"):
    if _candidate.exists():
        load_dotenv(_candidate)
        break
else:
    load_dotenv()

_PLACEHOLDER_KEYS = {
    "",
    "your_groq_api_key_here",
    "your_api_key_here",
    "your_hindsight_api_key_here",
    "your_reviewer_token_here",
    "your_gcp_token_here",
    "changeme",
    "placeholder",
}


def is_secret_configured(value: str | None) -> bool:
    """Returns True only when a non-empty, non-placeholder secret/token is configured."""
    if not value:
        return False
    stripped = value.strip()
    return len(stripped) > 5 and stripped.lower() not in _PLACEHOLDER_KEYS


def _parse_bool(raw: str | None, default: bool) -> bool:
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _parse_int(raw: str | None, default: int, minimum: int = 1, maximum: int = 100000) -> int:
    try:
        val = int(raw) if raw is not None else default
        return val if minimum <= val <= maximum else default
    except (TypeError, ValueError):
        return default


def _parse_port(raw: str | None, default: int = 8000) -> int:
    return _parse_int(raw, default, 1, 65535)


def _parse_list(raw: str | None, default: list[str]) -> list[str]:
    if not raw or not raw.strip():
        return list(default)
    return [item.strip() for item in raw.split(",") if item.strip()]


def _parse_reviewer_tokens() -> dict[str, dict[str, str]]:
    """
    Loads SHA-256 hashed reviewer tokens without storing raw tokens in memory logs.
    Supports local demo reviewer token via DEMO_REVIEWER_TOKEN env var or
    REVIEWER_TOKENS_JSON='{"<token>": {"id": "rev_lead_01", "role": "oncall_lead"}}'
    In local dev/demo without REVIEWER_TOKENS configured, a documented default demo token is disabled
    unless ENABLE_LOCAL_DEMO_REVIEWER=true is explicitly set.
    """
    import json

    result: dict[str, dict[str, str]] = {}
    raw_json = os.getenv("REVIEWER_TOKENS_JSON", "").strip()
    if raw_json:
        try:
            parsed = json.loads(raw_json)
            if isinstance(parsed, dict):
                for tok, meta in parsed.items():
                    if isinstance(tok, str) and is_secret_configured(tok) and isinstance(meta, dict):
                        h = hashlib.sha256(tok.encode("utf-8")).hexdigest()
                        result[h] = {
                            "reviewer_id": str(meta.get("id", "reviewer_01"))[:64],
                            "role": str(meta.get("role", "oncall_lead"))[:64],
                        }
        except ValueError:
            pass

    demo_tok = os.getenv("DEMO_REVIEWER_TOKEN", "").strip()
    if is_secret_configured(demo_tok):
        h = hashlib.sha256(demo_tok.encode("utf-8")).hexdigest()
        result[h] = {
            "reviewer_id": os.getenv("DEMO_REVIEWER_ID", "rev_demo_lead").strip()[:64] or "rev_demo_lead",
            "role": os.getenv("DEMO_REVIEWER_ROLE", "oncall_lead").strip()[:64] or "oncall_lead",
        }
    elif _parse_bool(os.getenv("ENABLE_LOCAL_DEMO_REVIEWER"), False):
        # Explicit opt-in only; token documented in README for local evaluation
        local_tok = "local-demo-reviewer-token"
        result[hashlib.sha256(local_tok.encode("utf-8")).hexdigest()] = {
            "reviewer_id": "rev_demo_lead",
            "role": "oncall_lead",
        }
    return result


# Runtime safety & submission flags
SUBMISSION_MODE: bool = _parse_bool(os.getenv("SUBMISSION_MODE"), True)
READ_ONLY_RUNTIME: bool = True  # Hard invariant: runtime agent may only observe monitored systems
ALLOW_BANK_WRITES: bool = False if SUBMISSION_MODE else _parse_bool(os.getenv("ALLOW_BANK_WRITES"), False)
ALLOW_PROTECTED_BANK_CLEAR: bool = False if SUBMISSION_MODE else _parse_bool(os.getenv("ALLOW_PROTECTED_BANK_CLEAR"), False)

# Remote LLM configuration (never send real incident data unless explicitly allowed)
GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "").strip()
LLM_MODEL: str = (os.getenv("LLM_MODEL") or "openai/gpt-oss-120b").strip()
ALLOW_REMOTE_LLM: bool = _parse_bool(os.getenv("ALLOW_REMOTE_LLM"), False)
LLM_TEMPERATURE: float = 0.1
LLM_SEED: int = _parse_int(os.getenv("LLM_SEED"), 42, 0, 2**31 - 1)

# Optional Hindsight recall-only configuration
HINDSIGHT_ENABLED: bool = _parse_bool(os.getenv("HINDSIGHT_ENABLED"), False)
HINDSIGHT_URL: str = (os.getenv("HINDSIGHT_URL") or "http://localhost:8888").strip()
_raw_hindsight_key = os.getenv("HINDSIGHT_API_KEY") or ""
HINDSIGHT_API_KEY: str | None = _raw_hindsight_key.strip() if is_secret_configured(_raw_hindsight_key) else None
BANK_ID: str = (os.getenv("BANK_ID") or "oncall-memory").strip() or "oncall-memory"

# Adaptive investigation budgets (strictly enforced, retries counted)
MAX_ITERATIONS: int = _parse_int(os.getenv("MAX_ITERATIONS"), 6, 1, 15)
MAX_READ_CALLS: int = _parse_int(os.getenv("MAX_READ_CALLS"), 20, 1, 60)
MAX_MODEL_CALLS: int = _parse_int(os.getenv("MAX_MODEL_CALLS"), 4, 0, 12)
MAX_DURATION_SECONDS: int = _parse_int(os.getenv("MAX_DURATION_SECONDS"), 60, 5, 300)
MAX_TOOL_OUTPUT_BYTES: int = _parse_int(os.getenv("MAX_TOOL_OUTPUT_BYTES"), 65536, 1024, 524288)
MAX_BUNDLE_FILE_BYTES: int = _parse_int(os.getenv("MAX_BUNDLE_FILE_BYTES"), 2_097_152, 4096, 10_485_760)
MAX_REQUEST_BODY_BYTES: int = 1_048_576  # 1 MiB

# Physically separated storage vs read-only source mounts
PROJECT_ROOT: Path = _PROJECT_ROOT
DATABASE_PATH: Path = Path(os.getenv("DATABASE_PATH") or str(_PROJECT_ROOT / "data" / "oncall_app.db"))
ARTIFACT_DIR: Path = Path(os.getenv("ARTIFACT_DIR") or str(_PROJECT_ROOT / "data" / "artifacts"))
REPLAY_ROOT: Path = Path(os.getenv("REPLAY_ROOT") or str(_PROJECT_ROOT / "fixtures" / "replay"))
RETENTION_MAX_RUNS: int = _parse_int(os.getenv("RETENTION_MAX_RUNS"), 200, 10, 10000)

# Live synthetic producer (read-only loopback HTTP GET / file reader)
LIVE_PRODUCER_URL: str = (os.getenv("LIVE_PRODUCER_URL") or "http://127.0.0.1:8090").strip()
LIVE_PRODUCER_DIR: Path = Path(os.getenv("LIVE_PRODUCER_DIR") or str(_PROJECT_ROOT / "data" / "live_producer"))

# Optional connected mode: GCP Cloud Logging entries.list (read-only)
GCP_PROJECT_ID: str = os.getenv("GCP_PROJECT_ID", "").strip()
_raw_gcp_token = os.getenv("GCP_ACCESS_TOKEN") or ""
GCP_ACCESS_TOKEN: str | None = _raw_gcp_token.strip() if is_secret_configured(_raw_gcp_token) else None
GCP_LOGGING_TIMEOUT_SECONDS: float = 10.0

# Network / server / CORS
PORT: int = _parse_port(os.getenv("PORT"), 8000)
HOST: str = (os.getenv("HOST") or "0.0.0.0").strip()
CORS_ORIGINS: list[str] = _parse_list(
    os.getenv("CORS_ORIGINS"),
    [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ],
)
ALLOWED_OUTBOUND_HOSTS: set[str] = {
    h.lower()
    for h in _parse_list(
        os.getenv("ALLOWED_OUTBOUND_HOSTS"),
        ["logging.googleapis.com", "api.groq.com", "127.0.0.1", "localhost"],
    )
}

# Human review auth
REVIEWER_TOKEN_HASHES: dict[str, dict[str, str]] = _parse_reviewer_tokens()

# Severity rubric (configurable)
SEVERITY_RUBRIC: dict[str, str] = {
    "SEV1": "Confirmed outage or data loss affecting critical customer/business flow with no workaround",
    "SEV2": "Confirmed major degradation, failed SLA/SLO, or widespread error spike with partial/manual workaround",
    "SEV3": "Confirmed localized/moderate failure or recovered outage requiring root-cause follow-up",
    "SEV4": "Minor non-urgent anomaly or isolated warning with minimal confirmed impact",
    "UNKNOWN": "Insufficient evidence to assign severity reliably",
    "NOT_APPLICABLE": "Verified false alarm / benign variation; no incident severity applies",
}

# Code revision label (git unavailable in archive checkout)
CODE_REVISION: str = os.getenv("CODE_REVISION", "archive-2026-12-29-v1").strip()
