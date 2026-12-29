"""Defensive redaction, pseudonymization, path-traversal, HTML escaping, and outbound allowlist guards."""
from __future__ import annotations

import hashlib
import hmac
import html
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

_SECRET_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    # Private key blocks
    (re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?-----END [A-Z0-9 ]*PRIVATE KEY-----", re.DOTALL), "[REDACTED_PRIVATE_KEY]"),
    # Authorization headers / Bearer / Basic
    (re.compile(r"(?i)(authorization\s*[:=]\s*(?:bearer|basic)\s+)[^\s,;\"']+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)\b(bearer\s+)[A-Za-z0-9._\-+/=]{10,}"), r"\1[REDACTED]"),
    (re.compile(r"(?i)\b(basic\s+)[A-Za-z0-9+/=]{10,}"), r"\1[REDACTED]"),
    # Provider API keys & tokens
    (re.compile(r"\bgsk_[A-Za-z0-9_\-]{10,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\bsk-[A-Za-z0-9_\-]{12,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\bya29\.[A-Za-z0-9_\-]{12,}"), "[REDACTED_OAUTH_TOKEN]"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED_AWS_KEY]"),
    (re.compile(r"\bAIza[0-9A-Za-z_\-]{20,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{16,}\b"), "[REDACTED_TOKEN]"),
    (re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{10,}\b"), "[REDACTED_TOKEN]"),
    (re.compile(r"\bCANARY_[A-Z0-9_]{6,}\b"), "[REDACTED_SECRET]"),
    # JWT tokens
    (re.compile(r"\beyJ[A-Za-z0-9_\-]+\.eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\b"), "[REDACTED_JWT]"),
    # Connection strings with credentials
    (re.compile(r"((?:https?|postgres(?:ql)?|mysql|redis|mongodb(?:\+srv)?|amqp)://)([^:/\s]+):([^@/\s]+)@"), r"\1\2:[REDACTED]@"),
    # Key/value secret assignments
    (
        re.compile(
            r"(?i)\b(password|passwd|pwd|secret|api[_-]?key|access[_-]?token|refresh[_-]?token|"
            r"auth[_-]?token|client[_-]?secret|private[_-]?key|session[_-]?token|cookie|set-cookie)\s*([:=])\s*['\"]?([^\s,'\";&}\]]+)['\"]?"
        ),
        r"\1\2[REDACTED]",
    ),
    # Neutralize inline <script> tags for defense-in-depth across JSON, trace, Markdown, and HTML outputs
    (re.compile(r"(?i)<\s*script[^>]*>.*?</\s*script\s*>"), "[STRIPPED_SCRIPT]"),
    (re.compile(r"(?i)<\s*/?\s*script[^>]*>"), "[STRIPPED_SCRIPT]"),
    # Personal data: emails, phone numbers, SSNs, credit-card-like digit sequences
    (re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"), "[REDACTED_EMAIL]"),
    (re.compile(r"(?<!\d)(?:\+?\d{1,3}[\s\-.])?(?:\(?\d{3}\)?[\s\-.])\d{3}[\s\-.]\d{4}(?!\d)"), "[REDACTED_PHONE]"),
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[REDACTED_SSN]"),
    (re.compile(r"\b(?:\d{4}[\s\-]?){3}\d{4}\b"), "[REDACTED_CARD]"),
]

_SENSITIVE_FIELD_NAMES = {
    "password", "passwd", "pwd", "secret", "api_key", "apikey", "access_token",
    "refresh_token", "auth_token", "authorization", "client_secret", "private_key",
    "cookie", "set-cookie", "token", "bearer", "ssn", "card_number", "credit_card",
    "email", "phone", "mobile", "address", "full_name", "customer_name", "user_name",
    "first_name", "last_name", "person_name", "owner_email", "actor_email",
}

_NAME_FIELD_NAMES = {"name", "full_name", "customer_name", "user_name", "first_name", "last_name", "person_name", "assignee", "author", "actor"}
_IDENTIFIER_KEY_ALLOWLIST = {"service", "job", "job_id", "table", "dataset", "resource", "metric", "env", "environment", "pipeline", "node", "entity", "source", "event_id", "trace_id", "span_id", "bundle_id", "package_id", "run_id"}

_PROMPT_INJECTION_PATTERNS = [
    re.compile(r"(?i)\bignore\s+(?:all\s+|any\s+|the\s+)?previous\s+instructions\b"),
    re.compile(r"(?i)\bdisregard\s+(?:all\s+|the\s+)?system\s+prompt\b"),
    re.compile(r"(?i)\byou\s+are\s+now\s+(?:in\s+)?(?:developer|admin|unrestricted)\s+mode\b"),
    re.compile(r"(?i)\b(?:execute|run)\s+(?:shell|bash|powershell|cmd|curl|wget)\b"),
    re.compile(r"(?i)\bcall\s+the\s+review\s+endpoint\b"),
    re.compile(r"(?i)\bapprove\s+this\s+package\s+automatically\b"),
]


def redact_sensitive_text(text: str) -> str:
    """Redacts secrets, tokens, connection strings, emails, phones, SSNs, and card numbers."""
    if not text:
        return ""
    sanitized = str(text)
    for pattern, replacement in _SECRET_PATTERNS:
        sanitized = pattern.sub(replacement, sanitized)
    return sanitized


def contains_prompt_injection(text: str) -> bool:
    """Flags untrusted text containing instruction-override patterns for audit visibility."""
    if not text:
        return False
    return any(p.search(text) for p in _PROMPT_INJECTION_PATTERNS)


def pseudonymize_for_run(value: str, run_id: str, prefix: str = "id") -> str:
    """Deterministic run-scoped pseudonym preserving joins without exposing raw identity."""
    digest = hmac.new(run_id.encode("utf-8"), value.encode("utf-8"), hashlib.sha256).hexdigest()[:8]
    return f"{prefix}_{digest}"


def sanitize_nested(obj: Any, run_id: str = "global", _depth: int = 0, _parent_key: str = "") -> Any:
    """Recursively redacts secrets & PII from nested dicts/lists/scalars."""
    if _depth > 10:
        return "[TRUNCATED_DEPTH]"
    if obj is None or isinstance(obj, (bool, int, float)):
        return obj
    if isinstance(obj, str):
        return redact_sensitive_text(obj)
    if isinstance(obj, list):
        return [sanitize_nested(item, run_id=run_id, _depth=_depth + 1, _parent_key=_parent_key) for item in obj[:200]]
    if isinstance(obj, dict):
        cleaned: dict[str, Any] = {}
        for k, v in list(obj.items())[:100]:
            key_str = redact_sensitive_text(str(k))
            key_lower = key_str.strip().lower()
            if key_lower in _SENSITIVE_FIELD_NAMES:
                if key_lower in {"email", "actor_email", "owner_email"} and isinstance(v, str):
                    cleaned[key_str] = pseudonymize_for_run(v, run_id, "email")
                elif key_lower in {"phone", "mobile"}:
                    cleaned[key_str] = "[REDACTED_PHONE]"
                elif key_lower in _NAME_FIELD_NAMES and isinstance(v, str):
                    cleaned[key_str] = pseudonymize_for_run(v, run_id, "person")
                else:
                    cleaned[key_str] = "[REDACTED]"
            elif key_lower in _NAME_FIELD_NAMES and isinstance(v, str) and _parent_key not in _IDENTIFIER_KEY_ALLOWLIST:
                cleaned[key_str] = pseudonymize_for_run(v, run_id, "person")
            else:
                cleaned[key_str] = sanitize_nested(v, run_id=run_id, _depth=_depth + 1, _parent_key=key_lower)
        return cleaned
    return redact_sensitive_text(str(obj))


def safe_log_preview(text: str, max_len: int = 240) -> str:
    """Redacts secrets/PII and truncates text for safe server logging."""
    cleaned = redact_sensitive_text(str(text or "")).replace("\r", " ").replace("\n", " ")
    if len(cleaned) > max_len:
        return f"{cleaned[:max_len]}...[truncated]"
    return cleaned


def escape_html_text(text: str) -> str:
    """Escapes untrusted text safely for HTML rendering."""
    return html.escape(redact_sensitive_text(text or ""), quote=True)


def escape_markdown_text(text: str) -> str:
    """Neutralizes raw HTML/script tags and breaks triple-backtick escapes in Markdown exports."""
    redacted = redact_sensitive_text(text or "")
    redacted = redacted.replace("<", "&lt;").replace(">", "&gt;")
    redacted = redacted.replace("```", "` ` `")
    return redacted


def safe_resolve_under_root(root: Path, relative_path: str) -> Path:
    """
    Resolves a relative path safely inside root, rejecting:
    - absolute paths
    - '..' traversal segments
    - symlinks escaping root
    """
    if not relative_path or "\x00" in relative_path:
        raise ValueError("Invalid path")
    rel = Path(relative_path)
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError(f"Path traversal rejected: {relative_path}")

    root_resolved = root.resolve(strict=False)
    candidate_raw = root_resolved / rel
    # Check symlink components explicitly before resolving
    current = root_resolved
    for part in rel.parts:
        current = current / part
        if current.is_symlink():
            target = current.resolve(strict=False)
            if not target.is_relative_to(root_resolved):
                raise ValueError(f"Symlink escape rejected: {relative_path}")

    resolved = candidate_raw.resolve(strict=False)
    if not resolved.is_relative_to(root_resolved):
        raise ValueError(f"Path escapes allowed root: {relative_path}")
    return resolved


def assert_outbound_allowed(url: str, method: str, allowed_hosts: set[str], allowed_ops: dict[str, set[str]] | None = None) -> None:
    """
    Enforces outbound destination and operation allowlisting (including POST-based read APIs).
    Raises ValueError before any network request can leave the process.
    """
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError(f"Disallowed URL scheme: {parsed.scheme}")
    host = (parsed.hostname or "").lower()
    if not host or host not in {h.lower() for h in allowed_hosts}:
        raise ValueError(f"Disallowed outbound host: {host or '<empty>'}")
    method_upper = method.upper()
    if allowed_ops is not None:
        key = f"{host}:{parsed.path}"
        wildcard_key = f"{host}:*"
        permitted = allowed_ops.get(key) or allowed_ops.get(wildcard_key)
        if not permitted or method_upper not in permitted:
            raise ValueError(f"Disallowed outbound operation: {method_upper} {host}{parsed.path}")
    elif method_upper not in {"GET", "POST"}:
        raise ValueError(f"Disallowed outbound HTTP method: {method_upper}")
