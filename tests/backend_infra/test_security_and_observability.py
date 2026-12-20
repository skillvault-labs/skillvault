"""Tests for security headers, rate limiting, webhooks, SSRF URL validation, and observability."""

import json
import logging

import pytest

from backend.core.exceptions import ValidationError
from backend.core.logging import (
    StructuredJsonFormatter,
    redact_sensitive_text,
    set_correlation_context,
)
from backend.core.observability import build_emf_metric_payload
from backend.security.rate_limit import SlidingWindowRateLimiter
from backend.security.validation import parse_canonical_github_url
from backend.security.webhooks import compute_github_signature, verify_github_signature


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://github.com/org/repo",
        "https://evil.com/org/repo",
        "https://user:pass@github.com/org/repo",
        "https://github.com:8443/org/repo",
        "https://github.com/org/repo?foo=bar",
        "https://github.com/org/repo/extra/path",
        "https://127.0.0.1/org/repo",
        "",
    ],
)
def test_ssrf_and_invalid_github_urls_rejected(bad_url):
    with pytest.raises(ValidationError):
        parse_canonical_github_url(bad_url)


def test_canonical_github_url_normalization():
    canonical, owner, repo = parse_canonical_github_url(
        "https://github.com/skillvault-labs/skillvault.git"
    )
    assert canonical == "https://github.com/skillvault-labs/skillvault"
    assert owner == "skillvault-labs"
    assert repo == "skillvault"


def test_security_headers_and_correlation_id(client):
    resp = client.get("/health", headers={"X-Request-ID": "req-trace-123"})
    assert resp.status_code == 200
    assert resp.headers["X-Request-ID"] == "req-trace-123"
    assert "X-Response-Time-Ms" in resp.headers
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["X-Frame-Options"] == "DENY"
    assert "Strict-Transport-Security" in resp.headers
    assert "Content-Security-Policy" in resp.headers


def test_rate_limiter_enforces_limits():
    now = [100.0]
    limiter = SlidingWindowRateLimiter(requests_per_minute=3, burst_per_10s=2, time_fn=lambda: now[0])

    assert limiter.check("ip:1.1.1.1")[0] is True
    assert limiter.check("ip:1.1.1.1")[0] is True
    # 3rd within 10s hits burst limit
    allowed, remaining, retry_after = limiter.check("ip:1.1.1.1")
    assert allowed is False and remaining == 0 and retry_after >= 1

    now[0] += 11.0
    assert limiter.check("ip:1.1.1.1")[0] is True
    # 4th within 60s hits per-minute limit
    assert limiter.check("ip:1.1.1.1")[0] is False


def test_github_webhook_hmac_verification(client):
    body = b'{"action":"opened","repository":{"full_name":"skillvault-labs/skillvault"}}'
    good_sig = compute_github_signature(body, "whsec_test_secret_12345")
    assert verify_github_signature(body, good_sig, "whsec_test_secret_12345") is True
    assert verify_github_signature(body, "sha256=deadbeef", "whsec_test_secret_12345") is False

    # Rejected invalid signature -> 401
    bad = client.post(
        "/api/v1/webhooks/github",
        content=body,
        headers={"X-Hub-Signature-256": "sha256=invalid", "Content-Type": "application/json"},
    )
    assert bad.status_code == 401

    # Accepted valid signature -> 200
    ok = client.post(
        "/api/v1/webhooks/github",
        content=body,
        headers={
            "X-Hub-Signature-256": good_sig,
            "X-GitHub-Event": "push",
            "X-GitHub-Delivery": "deliv-1",
            "Content-Type": "application/json",
        },
    )
    assert ok.status_code == 200
    assert ok.json()["received"] is True


def test_structured_logging_redacts_secrets_and_builds_emf():
    set_correlation_context(request_id="req-99", trace_id="tr-99", user_id="u-99")
    raw = "Error using AKIAIOSFODNN7EXAMPLE and bearer eyJhbGciOiJIUzI1NiJ9.abcdefghijkl.mnopqrstuvwx"
    redacted = redact_sensitive_text(raw)
    assert "AKIAIOSFODNN7EXAMPLE" not in redacted
    assert "eyJhbGciOiJIUzI1NiJ9" not in redacted

    formatter = StructuredJsonFormatter(service_name="skillvault-backend")
    rec = logging.LogRecord("test", logging.INFO, __file__, 1, raw, (), None)
    rec.authorization = "Bearer top-secret"
    parsed = json.loads(formatter.format(rec))
    assert parsed["request_id"] == "req-99"
    assert parsed["user_id"] == "u-99"
    assert parsed["authorization"] == "[REDACTED]"

    emf = build_emf_metric_payload(
        namespace="SkillVault/Backend",
        dimensions={"Service": "api", "Environment": "prod"},
        metrics={"RequestCount": (1, "Count"), "LatencyMs": (12.5, "Milliseconds")},
    )
    assert emf["_aws"]["CloudWatchMetrics"][0]["Namespace"] == "SkillVault/Backend"
    assert emf["LatencyMs"] == 12.5
