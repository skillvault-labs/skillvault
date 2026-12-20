"""Sliding-window API rate limiting middleware."""

import threading
import time
from collections import deque
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from backend.core.logging import get_request_id
from backend.schemas.common import ErrorDetail, ErrorResponse


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter.

    Supports both sustained per-minute and burst per-10-second ceilings.
    For multi-instance horizontal scaling, enforce an edge WAF/API Gateway
    throttle in front of the service or plug in a Redis-backed limiter.
    """

    def __init__(
        self,
        *,
        requests_per_minute: int = 120,
        burst_per_10s: int = 30,
        time_fn=time.monotonic,
    ) -> None:
        self.requests_per_minute = requests_per_minute
        self.burst_per_10s = burst_per_10s
        self._time = time_fn
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = {}

    def check(self, key: str) -> tuple[bool, int, int]:
        """Return ``(allowed, remaining, retry_after_seconds)``."""
        now = self._time()
        minute_cutoff = now - 60.0
        burst_cutoff = now - 10.0

        with self._lock:
            dq = self._buckets.setdefault(key, deque())
            while dq and dq[0] <= minute_cutoff:
                dq.popleft()

            if len(dq) >= self.requests_per_minute:
                retry_after = max(1, int(60.0 - (now - dq[0])) + 1)
                return False, 0, retry_after

            burst_count = sum(1 for ts in dq if ts > burst_cutoff)
            if burst_count >= self.burst_per_10s:
                return False, 0, 1

            dq.append(now)
            remaining = max(0, self.requests_per_minute - len(dq))
            return True, remaining, 0


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Applies per-client sliding-window throttling to API routes."""

    _EXEMPT_PATHS = frozenset({"/health", "/ready"})

    def __init__(
        self,
        app: Any,
        limiter: SlidingWindowRateLimiter | None = None,
        *,
        enabled: bool = True,
        trust_forwarded_for: bool = False,
    ) -> None:
        super().__init__(app)
        self.limiter = limiter or SlidingWindowRateLimiter()
        self.enabled = enabled
        self.trust_forwarded_for = trust_forwarded_for

    def _client_key(self, request: Request) -> str:
        user_id = getattr(request.state, "rate_limit_subject", None)
        if user_id:
            return f"user:{user_id}"
        forwarded = (
            request.headers.get("X-Forwarded-For", "").split(",")[-1].strip()
            if self.trust_forwarded_for
            else ""
        )
        ip = forwarded or (request.client.host if request.client else "unknown")
        return f"ip:{ip}"

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if not self.enabled or request.url.path in self._EXEMPT_PATHS:
            return await call_next(request)

        key = self._client_key(request)
        allowed, remaining, retry_after = self.limiter.check(key)
        if not allowed:
            payload = ErrorResponse(
                error=ErrorDetail(
                    code="RATE_LIMIT_EXCEEDED",
                    message="Too many requests. Please slow down and retry.",
                    details={"retry_after_seconds": retry_after},
                    request_id=get_request_id(),
                )
            )
            return JSONResponse(
                status_code=429,
                content=payload.model_dump(),
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(self.limiter.requests_per_minute),
                    "X-RateLimit-Remaining": "0",
                },
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(self.limiter.requests_per_minute)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response
