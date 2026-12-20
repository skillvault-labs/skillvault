"""AI security: prompt injection defense, secret redaction, and evidence validation."""

import re
from typing import Dict, Any


# Regex patterns for detecting direct/indirect prompt injection attempts
PROMPT_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"system\s+prompt", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+an?\s+", re.IGNORECASE),
    re.compile(r"disregard\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"forget\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
]

# Regex patterns for detecting secrets / credentials in repository content
SECRET_PATTERNS = [
    re.compile(r"sk-[a-zA-Z0-9]{20,}", re.IGNORECASE),
    re.compile(r"AKIA[0-9A-Z]{16}", re.IGNORECASE),
    re.compile(r"aws_secret_access_key\s*=\s*[^\s]+", re.IGNORECASE),
    re.compile(r"password\s*=\s*[^\s]+", re.IGNORECASE),
    re.compile(r"bearer\s+[a-zA-Z0-9_\-\.]+", re.IGNORECASE),
]


def sanitize_prompt(text: str) -> str:
    """Neutralize prompt injection patterns in input text before sending to an LLM.

    Direct and indirect prompt injection attacks attempt to override system
    instructions by embedding malicious instructions inside repository content.
    This function neutralizes known injection patterns so they cannot hijack
    the model's behavior.

    Args:
        text: Raw repository content or prompt text.

    Returns:
        Sanitized text with injection patterns neutralized.
    """
    cleaned = text
    for pattern in PROMPT_INJECTION_PATTERNS:
        cleaned = pattern.sub(lambda m: "[POTENTIAL_INJECTION_NEUTRALIZED]" + "".join(re.findall(r"\r\n|\r|\n", m.group())), cleaned)
    return cleaned


def redact_secrets(text: str) -> str:
    """Redact secrets and credentials from text before AI inference or logging.

    Args:
        text: Text that may contain secrets or credentials.

    Returns:
        Text with secrets replaced by [REDACTED] tokens.
    """
    redacted = text
    for pattern in SECRET_PATTERNS:
        redacted = pattern.sub(lambda m: "[REDACTED]" + "".join(re.findall(r"\r\n|\r|\n", m.group())), redacted)
    return redacted


def validate_evidence(evidence: Dict[str, Any], file_contents: Dict[str, str]) -> bool:
    """Validate that evidence references an existing file with a valid line range.

    Evidence validation confirms that a competency claim is anchored to real,
    retrievable code. This prevents fabricated evidence from entering a
    candidate's profile.

    Args:
        evidence: Evidence dict with keys file_path, start_line, end_line.
        file_contents: Mapping of file paths to their actual file content.

    Returns:
        True if evidence references an existing file with valid line ranges,
        False otherwise.
    """
    file_path = evidence.get("file_path")
    if not file_path or file_path not in file_contents:
        return False

    content = file_contents[file_path]
    lines = content.splitlines()

    start_line = evidence.get("start_line", 1)
    end_line = evidence.get("end_line", len(lines))

    if start_line < 1 or end_line > len(lines) or start_line > end_line:
        return False

    return True