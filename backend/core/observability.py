"""Observability middleware, correlation tracing, and CloudWatch EMF metrics."""

import json
import logging
import threading
import time
import uuid
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from backend.core.logging import set_correlation_context

logger = logging.getLogger("skillvault.access")
emf_logger = logging.getLogger("skillvault.metrics")


class MetricsRegistry:
    """Lightweight thread-safe counters and latency summaries for diagnostics."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.request_count: int = 0
        self.error_count_4xx: int = 0
        self.error_count_5xx: int = 0
        self.total_latency_ms: float = 0.0
        self.routes: dict[str, int] = {}

    def record_request(self, route: str, status_code: int, latency_ms: float) -> None:
        with self._lock:
            self.request_count += 1
            self.total_latency_ms += latency_ms
            if 400 <= status_code < 500:
                self.error_count_4xx += 1
            elif status_code >= 500:
                self.error_count_5xx += 1
            self.routes[route] = self.routes.get(route, 0) + 1

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            avg_latency = (
                round(self.total_latency_ms / self.request_count, 2)
                if self.request_count
                else 0.0
            )
            return {
                "request_count": self.request_count,
                "error_count_4xx": self.error_count_4xx,
                "error_count_5xx": self.error_count_5xx,
                "avg_latency_ms": avg_latency,
                "routes": dict(self.routes),
            }


def build_emf_metric_payload(
    *,
    namespace: str,
    dimensions: dict[str, str],
    metrics: dict[str, tuple[float | int, str]],
    properties: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a CloudWatch Embedded Metric Format (EMF) JSON payload.

    Args:
        namespace: CloudWatch namespace (e.g., ``SkillVault/Backend``).
        dimensions: Key/value dimensions (e.g., ``{"Service": "api", "Environment": "prod"}``).
        metrics: Mapping of metric name -> ``(value, unit)``.
        properties: Optional non-indexed structured log properties.
    """
    payload: dict[str, Any] = {
        "_aws": {
            "Timestamp": int(time.time() * 1000),
            "CloudWatchMetrics": [
                {
                    "Namespace": namespace,
                    "Dimensions": [list(dimensions.keys())],
                    "Metrics": [
                        {"Name": name, "Unit": unit}
                        for name, (_, unit) in metrics.items()
                    ],
                }
            ],
        },
        **dimensions,
        **{name: val for name, (val, _) in metrics.items()},
    }
    if properties:
        payload.update(properties)
    return payload


def emit_emf_metric(
    *,
    namespace: str,
    dimensions: dict[str, str],
    metrics: dict[str, tuple[float | int, str]],
    properties: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Emit a CloudWatch EMF metric line to stdout logs and return the payload."""
    payload = build_emf_metric_payload(
        namespace=namespace,
        dimensions=dimensions,
        metrics=metrics,
        properties=properties,
    )
    emf_logger.info(json.dumps(payload, default=str))
    return payload


class ObservabilityMiddleware(BaseHTTPMiddleware):
    """Propagates request/trace IDs, times requests, emits access logs and EMF metrics."""

    def __init__(
        self,
        app: Any,
        *,
        service_name: str = "skillvault-backend",
        environment: str = "local",
        metrics_namespace: str = "SkillVault/Backend",
        enable_emf_metrics: bool = True,
        registry: MetricsRegistry | None = None,
    ) -> None:
        super().__init__(app)
        self.service_name = service_name
        self.environment = environment
        self.metrics_namespace = metrics_namespace
        self.enable_emf_metrics = enable_emf_metrics
        self.registry = registry or MetricsRegistry()

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        trace_id = (
            request.headers.get("X-Amzn-Trace-Id")
            or request.headers.get("traceparent")
            or request_id
        )
        set_correlation_context(request_id=request_id, trace_id=trace_id, user_id=None)
        request.state.request_id = request_id
        request.state.trace_id = trace_id

        start = time.perf_counter()
        response: Response | None = None
        try:
            response = await call_next(request)
            return response
        finally:
            latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
            status_code = response.status_code if response is not None else 500
            route_obj = request.scope.get("route")
            route_path = getattr(route_obj, "path", request.url.path)

            if response is not None:
                response.headers["X-Request-ID"] = request_id
                response.headers["X-Response-Time-Ms"] = str(latency_ms)

            self.registry.record_request(route_path, status_code, latency_ms)

            logger.info(
                "http_request",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "route": route_path,
                    "status_code": status_code,
                    "latency_ms": latency_ms,
                    "client_ip": request.client.host if request.client else None,
                },
            )

            if self.enable_emf_metrics and route_path not in ("/health", "/ready"):
                emit_emf_metric(
                    namespace=self.metrics_namespace,
                    dimensions={
                        "Service": self.service_name,
                        "Environment": self.environment,
                    },
                    metrics={
                        "RequestCount": (1, "Count"),
                        "LatencyMs": (latency_ms, "Milliseconds"),
                        "Error4xx": (1 if 400 <= status_code < 500 else 0, "Count"),
                        "Error5xx": (1 if status_code >= 500 else 0, "Count"),
                    },
                    properties={"method": request.method, "route": route_path, "status_code": status_code},
                )
