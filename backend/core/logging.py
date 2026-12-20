"""Structured JSON logging with correlation context and secret redaction."""

import contextvars
import json
import logging
import re
import sys
from datetime import UTC, datetime
from typing import Any

_request_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "skillvault_request_id", default=None
)
_trace_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "skillvault_trace_id", default=None
)
_user_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "skillvault_user_id", default=None
)

SECRET_REDACTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"sk-[a-zA-Z0-9_-]{16,}", re.IGNORECASE),
    re.compile(r"ghp_[a-zA-Z0-9]{20,}", re.IGNORECASE),
    re.compile(r"github_pat_[a-zA-Z0-9_]{20,}", re.IGNORECASE),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"ASIA[0-9A-Z]{16}"),
    re.compile(r"(?i)(aws_secret_access_key|secret|password|api_key|token)\s*[:=]\s*['\"]?[^\s'\",;}]+"),
    re.compile(r"(?i)bearer\s+[A-Za-z0-9\-._~+/]+=*"),
    re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
)

SENSITIVE_KEYS: frozenset[str] = frozenset(
    {
        "authorization",
        "cookie",
        "set-cookie",
        "password",
        "secret",
        "api_key",
        "token",
        "access_token",
        "id_token",
        "refresh_token",
        "aws_secret_access_key",
        "aws_session_token",
        "private_key",
        "x-hub-signature-256",
    }
)


def set_correlation_context(
    *,
    request_id: str | None = None,
    trace_id: str | None = None,
    user_id: str | None = None,
) -> tuple[contextvars.Token[str | None], ...]:
    """Bind request correlation fields for the current async execution context."""
    tokens = []
    if request_id is not None:
        tokens.append(_request_id_var.set(request_id))
    if trace_id is not None:
        tokens.append(_trace_id_var.set(trace_id))
    if user_id is not None:
        tokens.append(_user_id_var.set(user_id))
    return tuple(tokens)


def set_user_context(user_id: str | None) -> None:
    """Attach authenticated user ID to subsequent structured logs in this request."""
    _user_id_var.set(user_id)


def get_request_id() -> str | None:
    return _request_id_var.get()


def get_trace_id() -> str | None:
    return _trace_id_var.get()


def get_user_id() -> str | None:
    return _user_id_var.get()


def redact_sensitive_text(text: str) -> str:
    """Redact credentials, tokens, and JWTs from free-form log strings."""
    cleaned = text
    for pattern in SECRET_REDACTION_PATTERNS:
        cleaned = pattern.sub("[REDACTED]", cleaned)
    return cleaned


def sanitize_log_value(value: Any, *, key: str | None = None) -> Any:
    """Recursively redact sensitive keys and secret-looking values."""
    if key and key.lower() in SENSITIVE_KEYS:
        return "[REDACTED]"
    if isinstance(value, str):
        return redact_sensitive_text(value)
    if isinstance(value, dict):
        return {str(k): sanitize_log_value(v, key=str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [sanitize_log_value(item) for item in value]
    return value


class StructuredJsonFormatter(logging.Formatter):
    """Formats log records as single-line CloudWatch-friendly JSON objects."""

    _RESERVED_ATTRS = frozenset(logging.LogRecord("", 0, "", 0, "", (), None).__dict__.keys())

    def __init__(self, service_name: str = "skillvault-backend") -> None:
        super().__init__()
        self.service_name = service_name

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            "level": record.levelname,
            "service": self.service_name,
            "logger": record.name,
            "message": redact_sensitive_text(record.getMessage()),
        }
        request_id = get_request_id()
        trace_id = get_trace_id()
        user_id = get_user_id()
        if request_id:
            payload["request_id"] = request_id
        if trace_id:
            payload["trace_id"] = trace_id
        if user_id:
            payload["user_id"] = user_id

        for key, value in record.__dict__.items():
            if key not in self._RESERVED_ATTRS and key not in ("message", "asctime"):
                payload[key] = sanitize_log_value(value, key=key)

        if record.exc_info:
            payload["exception"] = redact_sensitive_text(self.formatException(record.exc_info))

        return json.dumps(payload, default=str, ensure_ascii=False)


def configure_logging(*, level: str = "INFO", service_name: str = "skillvault-backend") -> None:
    """Configure root logger for structured JSON output to stdout."""
    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(StructuredJsonFormatter(service_name=service_name))
    root.handlers = [handler]
