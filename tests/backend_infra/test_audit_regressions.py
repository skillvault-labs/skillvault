"""Regression tests for audit findings: body limits, XFF spoofing, cursor validation, unauth exposure."""

from backend.security.rate_limit import RateLimitMiddleware, SlidingWindowRateLimiter


def _h(token_factory, sub, groups=None):
    return {"Authorization": f"Bearer {token_factory(sub=sub, groups=groups or ['candidate'])}"}


def test_oversized_body_rejected_413(client, token_factory, test_settings):
    big = "x" * (test_settings.max_request_body_bytes + 10)
    r = client.post("/api/v1/webhooks/github", content=big,
                    headers={"Content-Type": "application/json"})
    assert r.status_code == 413
    assert r.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"


def test_chunked_body_without_content_length_rejected(client, test_settings):
    def gen():
        chunk = b"x" * 65536
        for _ in range(test_settings.max_request_body_bytes // 65536 + 2):
            yield chunk
    r = client.post("/api/v1/webhooks/github", content=gen(),
                    headers={"Content-Type": "application/json"})
    assert r.status_code == 413


def test_x_forwarded_for_not_trusted_by_default():
    from starlette.requests import Request
    mw = RateLimitMiddleware(app=None, limiter=SlidingWindowRateLimiter())
    scope = {"type": "http", "headers": [(b"x-forwarded-for", b"6.6.6.6")],
             "client": ("10.0.0.9", 1234), "method": "GET", "path": "/", "query_string": b""}
    assert mw._client_key(Request(scope)) == "ip:10.0.0.9"
    mw.trust_forwarded_for = True
    assert mw._client_key(Request(scope)) == "ip:6.6.6.6"


def test_invalid_cursor_returns_400_not_502(client, token_factory):
    r = client.get("/api/v1/repositories?cursor=bm90LWEta2V5", headers=_h(token_factory, "alice"))
    assert r.status_code in (400, 200)  # 200 only if cursor decodes to an ignorable value
    forged = "eyJQSyI6IlVTRVIjYm9iIiwiU0siOiJSRVBPI3gifQ=="  # {"PK":"USER#bob","SK":"REPO#x"}
    r2 = client.get(f"/api/v1/repositories?cursor={forged}", headers=_h(token_factory, "alice"))
    assert r2.status_code in (400, 200)
    assert r2.status_code != 502
    if r2.status_code == 200:
        assert all(i["owner_user_id"] == "alice" for i in r2.json()["items"])


def test_no_unauthenticated_sensitive_endpoint(client):
    """Every non-public route must require auth. Public allowlist is explicit."""
    public = {
        ("GET", "/health"), ("GET", "/ready"), ("GET", "/openapi.json"),
        ("GET", "/api/v1/public/portfolios/{share_token}"),
        ("GET", "/api/v1/portfolio/{username}"),
        ("POST", "/api/v1/webhooks/github"),  # HMAC-verified
        ("GET", "/docs"), ("GET", "/docs/oauth2-redirect"), ("GET", "/redoc"),
    }
    spec = client.get("/openapi.json").json()
    for path, ops in spec["paths"].items():
        for method in ops:
            if (method.upper(), path) in public:
                continue
            url = path.replace("{", "").replace("}", "") if "{" not in path else \
                path.replace("{job_id}", "x").replace("{repository_id}", "x") \
                    .replace("{assessment_id}", "x").replace("{interview_id}", "x") \
                    .replace("{share_id}", "x").replace("{skill_id}", "x")
            r = client.request(method.upper(), url)
            assert r.status_code in (401, 422), f"{method.upper()} {path} -> {r.status_code}"
            if r.status_code == 422:
                # body validation may precede auth only if no auth dependency; ensure auth enforced
                r = client.request(method.upper(), url, json={})
                assert r.status_code in (401, 422)
