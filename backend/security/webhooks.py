"""GitHub webhook HMAC-SHA256 signature verification."""

import hashlib
import hmac


def compute_github_signature(payload: bytes, secret: str) -> str:
    """Compute ``sha256=<hex>`` HMAC signature matching GitHub webhooks."""
    digest = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def verify_github_signature(payload: bytes, signature_header: str | None, secret: str) -> bool:
    """Verify GitHub ``X-Hub-Signature-256`` header in constant time."""
    if not signature_header or not secret or not signature_header.startswith("sha256="):
        return False
    expected = compute_github_signature(payload, secret)
    return hmac.compare_digest(expected, signature_header)
