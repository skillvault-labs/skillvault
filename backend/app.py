"""Production FastAPI application factory for SkillVault backend infrastructure.

Kept separate from Member 2's ``backend/main.py`` to avoid merge conflicts while
``feat/ai-intelligence`` PR #1 is open. Once merged, ``backend/main.py`` can simply
expose ``app = create_app()``.
"""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api import (
    routes_admin,
    routes_auth,
    routes_contract,
    routes_health,
    routes_jobs,
    routes_portfolio,
    routes_repositories,
    routes_verification,
    routes_webhooks,
)
from backend.api.deps import ServiceContainer, build_container
from backend.auth.cognito import CognitoJWTVerifier
from backend.core.config import Settings, get_settings
from backend.core.exceptions import register_exception_handlers
from backend.core.logging import configure_logging
from backend.core.observability import ObservabilityMiddleware
from backend.security.body_limit import BodySizeLimitMiddleware
from backend.security.headers import SecurityHeadersMiddleware
from backend.security.rate_limit import RateLimitMiddleware, SlidingWindowRateLimiter

logger = logging.getLogger(__name__)


def create_app(
    settings: Settings | None = None,
    *,
    container: ServiceContainer | None = None,
    jwt_verifier: CognitoJWTVerifier | None = None,
) -> FastAPI:
    """Build and configure the FastAPI application with all security and platform layers."""
    cfg = settings or get_settings()
    configure_logging(level=cfg.log_level, service_name=cfg.service_name)

    app = FastAPI(
        title=cfg.app_name,
        version=cfg.version,
        description=(
            "SkillVault canonical backend API — authentication, authorisation, DynamoDB "
            "single-table persistence, asynchronous SQS jobs, AWS services, observability, "
            "and shared contracts across all four team workstreams."
        ),
        docs_url=None if cfg.environment == "production" else "/docs",
        redoc_url=None if cfg.environment == "production" else "/redoc",
        openapi_url="/openapi.json",
    )

    svc_container = container or build_container(cfg)
    app.state.settings = cfg
    app.state.container = svc_container
    app.state.jwt_verifier = jwt_verifier or CognitoJWTVerifier(cfg)

    register_exception_handlers(app)

    # Middleware execution order (last added runs first on request):
    # Observability -> SecurityHeaders -> RateLimit -> CORS -> Router
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins_list,
        allow_credentials=cfg.cors_allow_credentials,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "X-Request-ID",
            "X-Amzn-Trace-Id",
            "Idempotency-Key",
        ],
        expose_headers=[
            "X-Request-ID",
            "X-Response-Time-Ms",
            "X-RateLimit-Limit",
            "X-RateLimit-Remaining",
            "Retry-After",
        ],
    )
    app.add_middleware(
        RateLimitMiddleware,
        limiter=SlidingWindowRateLimiter(
            requests_per_minute=cfg.rate_limit_requests_per_minute,
            burst_per_10s=cfg.rate_limit_burst_per_10s,
        ),
        enabled=cfg.rate_limit_enabled,
        trust_forwarded_for=cfg.trust_forwarded_for,
    )
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=cfg.max_request_body_bytes)
    app.add_middleware(SecurityHeadersMiddleware, hsts_enabled=cfg.hsts_enabled)
    app.add_middleware(
        ObservabilityMiddleware,
        service_name=cfg.service_name,
        environment=cfg.environment,
        metrics_namespace=cfg.metrics_namespace,
        enable_emf_metrics=cfg.enable_emf_metrics,
        registry=svc_container.metrics,
    )

    app.include_router(routes_health.router)
    app.include_router(routes_auth.router)
    app.include_router(routes_repositories.router)
    app.include_router(routes_jobs.router)
    app.include_router(routes_verification.router)
    app.include_router(routes_portfolio.router)
    app.include_router(routes_contract.router)
    app.include_router(routes_admin.router)
    app.include_router(routes_webhooks.router)

    return app


def get_default_app() -> FastAPI:
    """Factory entrypoint for uvicorn ``--factory backend.app:get_default_app``."""
    return create_app()
