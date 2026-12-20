"""Cryptographically secure share token generation and verification."""

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta


def generate_share_token() -> tuple[str, str]:
    """Generate a URL-safe opaque share token and its SHA-256 hex digest.

    Only the digest is persisted in DynamoDB; the raw token is returned ONCE
    to the owner at creation time.
    """
    raw_token = f"sv_{secrets.token_urlsafe(32)}"
    return raw_token, hash_share_token(raw_token)


def hash_share_token(raw_token: str) -> str:
    """Compute SHA-256 digest of a raw share token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def verify_share_token_hash(raw_token: str, expected_hash: str) -> bool:
    """Constant-time verification of a raw share token against its stored hash."""
    if not raw_token or not expected_hash:
        return False
    return hmac.compare_digest(hash_share_token(raw_token), expected_hash)


def compute_expiry(days: int) -> tuple[str, int]:
    """Return ``(iso_expires_at, unix_ttl_epoch_seconds)``."""
    expires = datetime.now(UTC) + timedelta(days=days)
    return expires.isoformat().replace("+00:00", "Z"), int(expires.timestamp())


def is_expired(iso_expires_at: str) -> bool:
    """Return True if an ISO-8601 UTC timestamp is in the past."""
    try:
        dt = datetime.fromisoformat(iso_expires_at.replace("Z", "+00:00"))
    except ValueError:
        return True
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return datetime.now(UTC) >= dt
