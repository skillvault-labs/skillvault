"""GitHub repository import and CRUD routes backed by DynamoDB and SQS."""

import uuid

from fastapi import APIRouter, Depends, Query, Request, status

from backend.api.deps import ServiceContainer, get_container
from backend.auth.rbac import get_current_user, require_owner_or_admin
from backend.core.exceptions import NotFoundError
from backend.schemas.auth import AuthenticatedUser
from backend.schemas.common import JobType, PaginatedResponse, RepositoryStatus
from backend.schemas.intelligence import AnalysisJobResponse
from backend.schemas.repository import ImportRepoRequest, RepositoryRecord
from backend.security.validation import parse_canonical_github_url, validate_identifier

router = APIRouter(prefix="/api/v1/repositories", tags=["repositories"])


@router.post("/import", response_model=AnalysisJobResponse, status_code=status.HTTP_202_ACCEPTED)
def import_repository(
    payload: ImportRepoRequest,
    request: Request,
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> AnalysisJobResponse:
    """Validate a GitHub URL, persist the repository, and enqueue an async analysis job.

    Supports idempotency via payload ``idempotency_key`` or ``Idempotency-Key`` header.
    """
    canonical_url, owner, repo = parse_canonical_github_url(payload.repository_url)
    idempotency_key = payload.idempotency_key or request.headers.get("Idempotency-Key")

    # Fast-path idempotency check avoids creating an unnecessary repository record.
    if idempotency_key:
        scope = f"{user.user_id}:{JobType.REPOSITORY_ANALYSIS.value}"
        existing_job_id = container.jobs.lookup_idempotency_key(scope, idempotency_key)
        if existing_job_id:
            existing_job = container.jobs.get(existing_job_id)
            if existing_job is not None:
                return AnalysisJobResponse(
                    job_id=existing_job.job_id,
                    repository_id=existing_job.repository_id or "",
                    job_status=existing_job.status,
                    idempotent_replay=True,
                )

    repository_id = str(uuid.uuid4())
    job_id = str(uuid.uuid4())

    # Persist the repository record BEFORE enqueuing the SQS message to eliminate
    # the race condition where a fast worker receives a job for a missing repository.
    record = RepositoryRecord(
        repository_id=repository_id,
        owner_user_id=user.user_id,
        repository_url=canonical_url,
        github_owner=owner,
        github_repo=repo,
        status=RepositoryStatus.PENDING,
        latest_job_id=job_id,
    )
    container.repositories.create(record)

    try:
        job, replayed = container.job_service.enqueue_job(
            owner_user_id=user.user_id,
            job_type=JobType.REPOSITORY_ANALYSIS,
            repository_id=repository_id,
            repository_url=canonical_url,
            payload={"owner": owner, "repo": repo, "repository_url": canonical_url},
            idempotency_key=idempotency_key,
            job_id=job_id,
        )
    except Exception:
        container.repositories.delete(user.user_id, repository_id)
        raise

    if replayed:
        # Another concurrent request won the idempotency reservation; remove orphan record.
        container.repositories.delete(user.user_id, repository_id)
    else:
        container.record_audit(
            actor_user_id=user.user_id,
            action="repository.import",
            resource_type="repository",
            resource_id=repository_id,
            ip_address=request.client.host if request.client else None,
            metadata={"repository_url": canonical_url, "job_id": job.job_id},
        )

    return AnalysisJobResponse(
        job_id=job.job_id,
        repository_id=job.repository_id or repository_id,
        job_status=job.status,
        idempotent_replay=replayed,
    )


@router.get("", response_model=PaginatedResponse[RepositoryRecord])
def list_repositories(
    limit: int = Query(default=25, ge=1, le=100),
    cursor: str | None = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> PaginatedResponse[RepositoryRecord]:
    items, next_cursor = container.repositories.list_by_user(user.user_id, limit=limit, cursor=cursor)
    return PaginatedResponse(items=items, next_cursor=next_cursor, count=len(items))


@router.get("/{repository_id}", response_model=RepositoryRecord)
def get_repository(
    repository_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> RepositoryRecord:
    rid = validate_identifier(repository_id, field_name="repository_id")
    repo = container.repositories.get_by_id(rid)
    if repo is None:
        raise NotFoundError(f"Repository '{rid}' not found")
    require_owner_or_admin(repo.owner_user_id, user)
    return repo


@router.delete("/{repository_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_repository(
    repository_id: str,
    request: Request,
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> None:
    rid = validate_identifier(repository_id, field_name="repository_id")
    repo = container.repositories.get_by_id(rid)
    if repo is None:
        raise NotFoundError(f"Repository '{rid}' not found")
    require_owner_or_admin(repo.owner_user_id, user)
    container.repositories.delete(repo.owner_user_id, rid)
    container.record_audit(
        actor_user_id=user.user_id,
        action="repository.delete",
        resource_type="repository",
        resource_id=rid,
        ip_address=request.client.host if request.client else None,
    )
