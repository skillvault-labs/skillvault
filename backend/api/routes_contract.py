"""Spec-aligned shared endpoints (master spec section 15).

/skills, /skills/{id}/evidence, /analysis/start, /portfolio/publish, /portfolio/{username}.
Registered AFTER routes_portfolio so /portfolio/share and /portfolio/export keep priority.
"""

import re

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field

from backend.api.deps import ServiceContainer, get_container
from backend.api.routes_portfolio import _assemble_portfolio, build_public_view
from backend.auth.rbac import get_current_user, require_owner_or_admin
from backend.core.exceptions import NotFoundError, ValidationError
from backend.schemas.auth import AuthenticatedUser
from backend.schemas.common import JobType, PaginatedResponse, ShareScope
from backend.schemas.intelligence import AnalysisJobResponse, CompetencyRecord, EvidenceItem
from backend.security.validation import validate_identifier

router = APIRouter(prefix="/api/v1", tags=["contract"])

_USERNAME_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{1,38})[a-z0-9]$")
_RESERVED_USERNAMES = frozenset({"share", "export", "publish", "admin", "me", "api"})


class AnalysisStartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    repository_id: str = Field(..., min_length=1, max_length=128)
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=128)


class PublishRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(..., min_length=3, max_length=40)
    scope: ShareScope = ShareScope.VERIFIED_SKILLS
    consent: bool = Field(..., description="Must be true: explicit consent to publish publicly")


class PublishResponse(BaseModel):
    username: str
    scope: ShareScope
    public_path: str
    consented_at: str


@router.get("/skills", response_model=PaginatedResponse[CompetencyRecord])
def list_skills(
    repository_id: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    cursor: str | None = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> PaginatedResponse[CompetencyRecord]:
    rid = validate_identifier(repository_id, field_name="repository_id") if repository_id else None
    items, nxt = container.competencies.list_by_user(
        user.user_id, repository_id=rid, limit=limit, cursor=cursor
    )
    return PaginatedResponse(items=items, next_cursor=nxt, count=len(items))


@router.get("/skills/{skill_id}/evidence", response_model=list[EvidenceItem])
def skill_evidence(
    skill_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> list[EvidenceItem]:
    sid = validate_identifier(skill_id, field_name="skill_id")
    items, _ = container.competencies.list_by_user(user.user_id, limit=100)
    matches = [c for c in items if c.skill_id == sid]
    if not matches:
        raise NotFoundError(f"Skill '{sid}' not found")
    return [e for c in matches for e in c.evidence]


@router.post("/analysis/start", response_model=AnalysisJobResponse, status_code=status.HTTP_202_ACCEPTED)
def start_analysis(
    payload: AnalysisStartRequest,
    request: Request,
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> AnalysisJobResponse:
    """(Re)start analysis of an already-imported repository owned by the caller."""
    rid = validate_identifier(payload.repository_id, field_name="repository_id")
    repo = container.repositories.get_by_id(rid)
    if repo is None:
        raise NotFoundError(f"Repository '{rid}' not found")
    require_owner_or_admin(repo.owner_user_id, user)
    job, replayed = container.job_service.enqueue_job(
        owner_user_id=repo.owner_user_id,
        job_type=JobType.REPOSITORY_ANALYSIS,
        repository_id=rid,
        repository_url=repo.repository_url,
        payload={"owner": repo.github_owner, "repo": repo.github_repo, "repository_url": repo.repository_url},
        idempotency_key=payload.idempotency_key or request.headers.get("Idempotency-Key"),
    )
    return AnalysisJobResponse(
        job_id=job.job_id, repository_id=rid, job_status=job.status, idempotent_replay=replayed
    )


@router.post("/portfolio/publish", response_model=PublishResponse)
def publish_portfolio(
    payload: PublishRequest,
    request: Request,
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> PublishResponse:
    """Publish at /portfolio/{username}. Requires explicit consent=true; never automatic."""
    if payload.consent is not True:
        raise ValidationError("Explicit consent is required to publish a public portfolio")
    username = payload.username.strip().lower()
    if not _USERNAME_RE.match(username) or username in _RESERVED_USERNAMES:
        raise ValidationError("Username must be 3-40 chars of a-z, 0-9 or '-' and not reserved")
    previous = container.published.username_for(user.user_id)
    if previous and previous != username:
        container.published.unpublish(user.user_id)
    record = container.published.publish(username, user.user_id, payload.scope.value)
    container.record_audit(
        actor_user_id=user.user_id,
        action="portfolio.publish",
        resource_type="portfolio",
        resource_id=username,
        ip_address=request.client.host if request.client else None,
        metadata={"scope": payload.scope.value},
    )
    return PublishResponse(
        username=username,
        scope=payload.scope,
        public_path=f"/api/v1/portfolio/{username}",
        consented_at=record["consented_at"],
    )


@router.delete("/portfolio/publish", status_code=status.HTTP_204_NO_CONTENT)
def unpublish_portfolio(
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> None:
    container.published.unpublish(user.user_id)
    container.record_audit(
        actor_user_id=user.user_id,
        action="portfolio.unpublish",
        resource_type="portfolio",
        resource_id=user.user_id,
    )


@router.get("/portfolio/{username}")
def get_published_portfolio(
    username: str,
    container: ServiceContainer = Depends(get_container),
):
    """Public, unauthenticated, privacy-filtered portfolio. Unpublished -> uniform 404."""
    cfg = container.published.get(username.strip().lower())
    if cfg is None:
        raise NotFoundError("Portfolio not found")
    portfolio = _assemble_portfolio(container, cfg["owner_user_id"])
    return build_public_view(portfolio, ShareScope(cfg["scope"]))
