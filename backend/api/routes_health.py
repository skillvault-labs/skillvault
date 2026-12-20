"""Health, readiness, and internal diagnostics endpoints."""

import time

from fastapi import APIRouter, Depends, Response, status

from backend.api.deps import ServiceContainer, get_container
from backend.auth.rbac import require_roles
from backend.schemas.auth import AuthenticatedUser
from backend.schemas.common import DependencyCheck, HealthResponse, ReadinessResponse, Role

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def liveness_check(container: ServiceContainer = Depends(get_container)) -> HealthResponse:
    """Fast liveness probe (does not hit downstream AWS dependencies)."""
    return HealthResponse(
        status="healthy",
        service=container.settings.service_name,
        version=container.settings.version,
    )


@router.get("/ready", response_model=ReadinessResponse)
def readiness_check(
    response: Response,
    container: ServiceContainer = Depends(get_container),
) -> ReadinessResponse:
    """Readiness probe verifying DynamoDB reachability and SQS configuration."""
    checks: list[DependencyCheck] = []

    t0 = time.perf_counter()
    db_ok = container.db.health_check()
    db_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    checks.append(
        DependencyCheck(
            name="dynamodb",
            status="ok" if db_ok else "unavailable",
            latency_ms=db_ms,
        )
    )

    if container.queue.is_configured:
        t1 = time.perf_counter()
        q_ok = container.queue.health_check()
        q_ms = round((time.perf_counter() - t1) * 1000.0, 2)
        checks.append(
            DependencyCheck(
                name="sqs",
                status="ok" if q_ok else "degraded",
                latency_ms=q_ms,
            )
        )
    else:
        checks.append(DependencyCheck(name="sqs", status="degraded", detail="not configured"))

    ready = db_ok
    if not ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return ReadinessResponse(
        status="ready" if ready else "not_ready",
        service=container.settings.service_name,
        version=container.settings.version,
        environment=container.settings.environment,
        checks=checks,
    )


@router.get("/api/v1/admin/metrics")
def get_metrics(
    _: AuthenticatedUser = Depends(require_roles(Role.ADMIN)),
    container: ServiceContainer = Depends(get_container),
) -> dict:
    """Return in-process request and error counters (admin only)."""
    return container.metrics.snapshot()
