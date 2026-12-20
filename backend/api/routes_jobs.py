"""Asynchronous job status, listing, cancellation, and retry routes."""

from fastapi import APIRouter, Depends, Query, Request

from backend.api.deps import ServiceContainer, get_container
from backend.auth.rbac import get_current_user, require_owner_or_admin
from backend.schemas.auth import AuthenticatedUser
from backend.schemas.common import PaginatedResponse
from backend.schemas.intelligence import AnalysisStatusResponse, JobRecord
from backend.security.validation import validate_identifier

router = APIRouter(prefix="/api/v1", tags=["jobs"])


@router.get("/jobs", response_model=PaginatedResponse[JobRecord])
def list_my_jobs(
    limit: int = Query(default=25, ge=1, le=100),
    cursor: str | None = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> PaginatedResponse[JobRecord]:
    items, next_cursor = container.jobs.list_by_user(user.user_id, limit=limit, cursor=cursor)
    return PaginatedResponse(items=items, next_cursor=next_cursor, count=len(items))


@router.get("/jobs/{job_id}", response_model=JobRecord)
def get_job_detail(
    job_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> JobRecord:
    jid = validate_identifier(job_id, field_name="job_id")
    job = container.job_service.get_job(jid)
    require_owner_or_admin(job.owner_user_id, user)
    return job


@router.get("/analysis/{job_id}", response_model=AnalysisStatusResponse)
def get_analysis_status(
    job_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> AnalysisStatusResponse:
    """Compact polling endpoint compatible with Member 2's intelligence contract."""
    jid = validate_identifier(job_id, field_name="job_id")
    job = container.job_service.get_job(jid)
    require_owner_or_admin(job.owner_user_id, user)
    return AnalysisStatusResponse(
        job_id=job.job_id,
        status=job.status,
        repository_id=job.repository_id or "",
        completed_competencies=job.completed_competencies,
        overall_score=job.overall_score,
        error=job.error,
        updated_at=job.updated_at,
    )


@router.post("/jobs/{job_id}/cancel", response_model=JobRecord)
def cancel_job(
    job_id: str,
    request: Request,
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> JobRecord:
    jid = validate_identifier(job_id, field_name="job_id")
    job = container.job_service.get_job(jid)
    require_owner_or_admin(job.owner_user_id, user)
    cancelled = container.job_service.cancel_job(jid)
    container.record_audit(
        actor_user_id=user.user_id,
        action="job.cancel",
        resource_type="job",
        resource_id=jid,
        ip_address=request.client.host if request.client else None,
    )
    return cancelled


@router.post("/jobs/{job_id}/retry", response_model=JobRecord)
def retry_job(
    job_id: str,
    request: Request,
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> JobRecord:
    jid = validate_identifier(job_id, field_name="job_id")
    job = container.job_service.get_job(jid)
    require_owner_or_admin(job.owner_user_id, user)
    requeued = container.job_service.retry_failed_job(jid)
    container.record_audit(
        actor_user_id=user.user_id,
        action="job.retry",
        resource_type="job",
        resource_id=jid,
        ip_address=request.client.host if request.client else None,
    )
    return requeued
