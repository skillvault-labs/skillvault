"""FastAPI dependency container wiring repositories, AWS services, and helpers."""

import uuid
from dataclasses import dataclass
from typing import Any

from fastapi import Depends, Request

from backend.aws.events import EventPublisher
from backend.aws.s3 import S3ArtifactStore
from backend.aws.secrets import SecretsProvider
from backend.core.config import Settings
from backend.core.logging import get_request_id
from backend.core.observability import MetricsRegistry
from backend.db.dynamodb import DynamoDBClient
from backend.db.repositories import (
    AssessmentRepository,
    AuditLogRepository,
    CompetencyRepository,
    InterviewRepository,
    JobRepository,
    PublishedPortfolioRepository,
    RepositoryRepository,
    ShareLinkRepository,
    UserRepository,
)
from backend.jobs.queue import JobQueue
from backend.jobs.service import JobService
from backend.schemas.audit import AuditLogEntry


@dataclass
class ServiceContainer:
    """Application-scoped dependency container stored on ``app.state.container``."""

    settings: Settings
    db: DynamoDBClient
    users: UserRepository
    repositories: RepositoryRepository
    jobs: JobRepository
    competencies: CompetencyRepository
    assessments: AssessmentRepository
    interviews: InterviewRepository
    share_links: ShareLinkRepository
    published: PublishedPortfolioRepository
    audit_logs: AuditLogRepository
    queue: JobQueue
    events: EventPublisher
    job_service: JobService
    s3: S3ArtifactStore
    secrets: SecretsProvider
    metrics: MetricsRegistry

    def record_audit(
        self,
        *,
        actor_user_id: str | None,
        action: str,
        resource_type: str,
        resource_id: str,
        outcome: str = "success",
        ip_address: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> AuditLogEntry:
        entry = AuditLogEntry(
            audit_id=str(uuid.uuid4()),
            actor_user_id=actor_user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            outcome=outcome,
            request_id=get_request_id(),
            ip_address=ip_address,
            metadata=metadata or {},
        )
        return self.audit_logs.append(entry)


def build_container(
    settings: Settings,
    *,
    db_client: DynamoDBClient | None = None,
    queue: JobQueue | None = None,
    events: EventPublisher | None = None,
    s3: S3ArtifactStore | None = None,
    secrets: SecretsProvider | None = None,
    metrics: MetricsRegistry | None = None,
) -> ServiceContainer:
    db = db_client or DynamoDBClient(settings)
    job_repo = JobRepository(db, ttl_days=settings.job_ttl_days)
    q = queue or JobQueue(settings)
    ev = events or EventPublisher(settings)
    return ServiceContainer(
        settings=settings,
        db=db,
        users=UserRepository(db),
        repositories=RepositoryRepository(db),
        jobs=job_repo,
        competencies=CompetencyRepository(db),
        assessments=AssessmentRepository(db),
        interviews=InterviewRepository(db),
        share_links=ShareLinkRepository(db),
        published=PublishedPortfolioRepository(db),
        audit_logs=AuditLogRepository(db, ttl_days=settings.audit_ttl_days),
        queue=q,
        events=ev,
        job_service=JobService(
            job_repo=job_repo,
            queue=q,
            events=ev,
            default_max_attempts=settings.job_max_attempts,
        ),
        s3=s3 or S3ArtifactStore(settings),
        secrets=secrets or SecretsProvider(settings),
        metrics=metrics or MetricsRegistry(),
    )


def get_container(request: Request) -> ServiceContainer:
    return request.app.state.container


def get_settings_dep(container: ServiceContainer = Depends(get_container)) -> Settings:
    return container.settings
