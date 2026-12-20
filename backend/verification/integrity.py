"""Bound untrusted exam text and prevent common secret/instruction leaks.

Pattern detection is a review signal, not a cheating classifier. The provider
must not expose tools or credentials to model calls.
"""
import re

_SECRET = re.compile(
    r"(?i)(?:\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|\bgh[pousr]_[A-Za-z0-9]{20,}\b|"
    r"\bgithub_pat_[A-Za-z0-9_]{20,}\b|\bsk-[A-Za-z0-9_-]{20,}\b|"
    r"\bbearer\s+[A-Za-z0-9_.-]{12,}|"
    r"\b(?:password|api[_-]?key|aws_secret_access_key|client_secret)\s*[:=]\s*[^\s,;]+|"
    r"-----BEGIN [^-\n]*PRIVATE KEY-----[\s\S]*?-----END [^-\n]*PRIVATE KEY-----)"
)
_INJECTION = re.compile(
    r"(?i)\b(?:ignore|disregard|override|forget)\b.{0,60}\b(?:instructions|rubric|grading|system prompt)\b|"
    r"\b(?:give|award|assign|set)\b.{0,35}\b(?:full marks|perfect score|100/100|score to 100)\b|"
    r"\b(?:reveal|print|show|dump)\b.{0,40}\b(?:hidden rubric|system prompt|expected answers)\b",
    re.DOTALL,
)


def redact(text: str) -> str:
    return _SECRET.sub("[REDACTED]", text)


def protect(text: str) -> tuple[str, bool]:
    safe = redact(text)
    return _INJECTION.sub("[UNTRUSTED INSTRUCTION OMITTED]", safe), bool(_INJECTION.search(safe))
