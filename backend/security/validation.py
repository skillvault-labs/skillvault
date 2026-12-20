"""Input validation and SSRF-safe canonical URL parsers."""

import re
from urllib.parse import urlparse

from backend.core.exceptions import ValidationError

_GITHUB_SEGMENT_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9._-]{0,99})$")
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")


def parse_canonical_github_url(url: str) -> tuple[str, str, str]:
    """Validate and normalize a GitHub repository URL.

    Defends against SSRF, embedded credentials, non-HTTPS schemes, path
    traversal, and non-GitHub hosts.

    Returns:
        ``(canonical_url, owner, repo)``
    """
    if not url or not isinstance(url, str):
        raise ValidationError("Repository URL is required")

    raw = url.strip()
    if len(raw) > 512:
        raise ValidationError("Repository URL is too long")

    parsed = urlparse(raw)
    if parsed.scheme != "https":
        raise ValidationError("Repository URL must use https://")
    if parsed.username or parsed.password:
        raise ValidationError("Repository URL must not contain embedded credentials")
    if parsed.hostname not in ("github.com", "www.github.com"):
        raise ValidationError("Only github.com repository URLs are permitted")
    if parsed.port is not None:
        raise ValidationError("Non-standard ports are not allowed in repository URLs")
    if parsed.query or parsed.fragment:
        raise ValidationError("Repository URL must not contain query parameters or fragments")

    segments = [seg for seg in parsed.path.split("/") if seg]
    if len(segments) != 2:
        raise ValidationError("Repository URL must have the format https://github.com/<owner>/<repo>")

    owner, repo = segments
    if repo.endswith(".git"):
        repo = repo[:-4]
    if ".." in owner or ".." in repo:
        raise ValidationError("Invalid repository path segment")
    if not _GITHUB_SEGMENT_RE.match(owner) or not _GITHUB_SEGMENT_RE.match(repo):
        raise ValidationError("Invalid GitHub owner or repository name")

    canonical = f"https://github.com/{owner}/{repo}"
    return canonical, owner, repo


def validate_identifier(value: str, *, field_name: str = "id") -> str:
    """Ensure resource identifiers contain only safe characters."""
    if not value or not _ID_RE.match(value):
        raise ValidationError(f"Invalid {field_name}")
    return value


def sanitize_filename(name: str, *, fallback: str = "artifact") -> str:
    """Strip path traversal and unsafe characters from object filenames."""
    base = name.replace("\\", "/").split("/")[-1].strip()
    cleaned = _SAFE_FILENAME_RE.sub("_", base).strip("._")
    return cleaned[:128] or fallback
