"""Portfolio aggregation, revocable share links, public view, and S3 export routes."""

import uuid

from fastapi import APIRouter, Depends, Request, status

from backend.api.deps import ServiceContainer, get_container
from backend.auth.rbac import get_current_user
from backend.auth.share_tokens import (
    compute_expiry,
    generate_share_token,
    hash_share_token,
    is_expired,
)
from backend.core.exceptions import NotFoundError
from backend.schemas.auth import AuthenticatedUser
from backend.schemas.common import (
    AttributionStatus,
    JobType,
    ShareScope,
    VerificationStatus,
)
from backend.schemas.portfolio import (
    PortfolioExportResponse,
    PublicPortfolioView,
    ShareLinkCreateRequest,
    ShareLinkPublicMetadata,
    ShareLinkRecord,
    ShareLinkResponse,
    SkillPortfolio,
)
from backend.schemas.repository import RepositorySummary
from backend.schemas.verification import (
    CompetencyScoreBreakdown,
    compute_weighted_score,
    proficiency_for_score,
)
from backend.security.validation import validate_identifier

router = APIRouter(prefix="/api/v1", tags=["portfolio"])

_VERIFIED_STATES = frozenset(
    {
        VerificationStatus.VERIFIED,
        VerificationStatus.ASSESSMENT_VERIFIED,
        VerificationStatus.INTERVIEW_VERIFIED,
        VerificationStatus.EVIDENCE_VALIDATED,
        "verified",
        "assessment_verified",
        "interview_verified",
        "evidence_validated",
    }
)


def _assemble_portfolio(container: ServiceContainer, owner_user_id: str) -> SkillPortfolio:
    profile = container.users.get(owner_user_id)
    repos, _ = container.repositories.list_by_user(owner_user_id, limit=50)
    competencies, _ = container.competencies.list_by_user(owner_user_id, limit=100)
    assessments, _ = container.assessments.list_by_user(owner_user_id, limit=50)
    interviews, _ = container.interviews.list_by_user(owner_user_id, limit=50)

    repo_scores = [r.overall_score for r in repos if r.overall_score > 0]
    repo_component = sum(repo_scores) / len(repo_scores) if repo_scores else 0.0

    graded_scores = [a.result.score for a in assessments if a.result is not None]
    assess_component = sum(graded_scores) / len(graded_scores) if graded_scores else 0.0

    interview_scores = [i.overall_score for i in interviews if i.overall_score > 0]
    interview_component = sum(interview_scores) / len(interview_scores) if interview_scores else 0.0

    evidence_items = [e for c in competencies for e in c.evidence]
    known_ev = [
        e
        for e in evidence_items
        if e.attribution_status in (AttributionStatus.KNOWN, AttributionStatus.COMMIT_VERIFIED, "known", "commit-verified")
    ]
    contrib_component = (len(known_ev) / len(evidence_items) * 100.0) if evidence_items else 0.0

    verified_comps = [c for c in competencies if c.verification_status in _VERIFIED_STATES]
    quality_component = (len(verified_comps) / len(competencies) * 100.0) if competencies else 0.0

    overall = compute_weighted_score(
        repository_evidence=repo_component,
        practical_assessments=assess_component,
        project_defence_interview=interview_component,
        individual_contributions=contrib_component,
        engineering_quality=quality_component,
    )
    proficiency = proficiency_for_score(overall)

    breakdown = CompetencyScoreBreakdown(
        repository_evidence=round(repo_component, 2),
        practical_assessments=round(assess_component, 2),
        project_defence_interview=round(interview_component, 2),
        individual_contributions=round(contrib_component, 2),
        engineering_quality=round(quality_component, 2),
        overall_score=overall,
        proficiency_level=proficiency,
    )

    repo_summaries = [
        RepositorySummary(
            repository_id=r.repository_id,
            repository_url=r.repository_url,
            github_owner=r.github_owner,
            github_repo=r.github_repo,
            default_branch=r.default_branch,
            latest_commit_sha=r.latest_commit_sha,
            status=r.status,
            overall_score=r.overall_score,
            competency_count=r.competency_count,
            updated_at=r.updated_at,
        )
        for r in repos
    ]

    return SkillPortfolio(
        user_id=owner_user_id,
        display_name=profile.display_name if profile else "",
        headline=profile.headline if profile else "",
        github_username=profile.github_username if profile else None,
        overall_score=overall,
        overall_proficiency=proficiency,
        score_breakdown=breakdown,
        repositories=repo_summaries,
        competencies=competencies,
        verified_competency_count=len(verified_comps),
        total_competency_count=len(competencies),
    )


def build_public_view(portfolio: SkillPortfolio, scope: ShareScope) -> PublicPortfolioView:
    """Privacy-filter a portfolio for public consumption according to its scope."""
    if scope == ShareScope.SUMMARY:
        competencies, repositories = [], []
    elif scope == ShareScope.VERIFIED_SKILLS:
        competencies = [c for c in portfolio.competencies if c.verification_status in _VERIFIED_STATES]
        repositories = []
    else:
        competencies = portfolio.competencies
        repositories = portfolio.repositories
    return PublicPortfolioView(
        display_name=portfolio.display_name,
        headline=portfolio.headline,
        github_username=portfolio.github_username,
        scope=scope,
        overall_score=portfolio.overall_score,
        overall_proficiency=portfolio.overall_proficiency,
        score_breakdown=portfolio.score_breakdown,
        competencies=competencies,
        repositories=repositories,
    )


@router.get("/portfolio", response_model=SkillPortfolio)
def get_my_portfolio(
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> SkillPortfolio:
    """Return the authenticated candidate's server-computed SkillVault portfolio."""
    return _assemble_portfolio(container, user.user_id)


@router.post("/portfolio/share", response_model=ShareLinkResponse, status_code=status.HTTP_201_CREATED)
def create_share_link(
    payload: ShareLinkCreateRequest,
    request: Request,
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> ShareLinkResponse:
    raw_token, token_hash = generate_share_token()
    expires_at, ttl = compute_expiry(payload.expires_in_days)
    share_id = str(uuid.uuid4())
    record = ShareLinkRecord(
        share_id=share_id,
        owner_user_id=user.user_id,
        token_hash=token_hash,
        label=payload.label,
        scope=payload.scope,
        expires_at=expires_at,
        ttl=ttl,
    )
    container.share_links.create(record)
    container.record_audit(
        actor_user_id=user.user_id,
        action="portfolio.share.create",
        resource_type="share_link",
        resource_id=share_id,
        ip_address=request.client.host if request.client else None,
        metadata={"scope": payload.scope.value, "expires_at": expires_at},
    )
    base = container.settings.public_base_url.rstrip("/")
    return ShareLinkResponse(
        share_id=share_id,
        token=raw_token,
        share_url=f"{base}/api/v1/public/portfolios/{raw_token}",
        label=record.label,
        scope=record.scope,
        expires_at=record.expires_at,
    )


@router.get("/portfolio/share", response_model=list[ShareLinkPublicMetadata])
def list_share_links(
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> list[ShareLinkPublicMetadata]:
    links, _ = container.share_links.list_by_user(user.user_id)
    return [
        ShareLinkPublicMetadata(
            share_id=link.share_id,
            label=link.label,
            scope=link.scope,
            revoked=link.revoked,
            expires_at=link.expires_at,
            created_at=link.created_at,
            access_count=link.access_count,
            last_accessed_at=link.last_accessed_at,
        )
        for link in links
    ]


@router.delete("/portfolio/share/{share_id}", response_model=ShareLinkPublicMetadata)
def revoke_share_link(
    share_id: str,
    request: Request,
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> ShareLinkPublicMetadata:
    sid = validate_identifier(share_id, field_name="share_id")
    revoked = container.share_links.revoke(user.user_id, sid)
    container.record_audit(
        actor_user_id=user.user_id,
        action="portfolio.share.revoke",
        resource_type="share_link",
        resource_id=sid,
        ip_address=request.client.host if request.client else None,
    )
    return ShareLinkPublicMetadata(
        share_id=revoked.share_id,
        label=revoked.label,
        scope=revoked.scope,
        revoked=revoked.revoked,
        expires_at=revoked.expires_at,
        created_at=revoked.created_at,
        access_count=revoked.access_count,
        last_accessed_at=revoked.last_accessed_at,
    )


@router.get("/public/portfolios/{share_token}", response_model=PublicPortfolioView)
def get_public_portfolio(
    share_token: str,
    container: ServiceContainer = Depends(get_container),
) -> PublicPortfolioView:
    """Serve a privacy-filtered public portfolio for a valid, unrevoked share token."""
    token_hash = hash_share_token(share_token)
    share = container.share_links.get_by_token_hash(token_hash)
    if share is None or share.revoked or is_expired(share.expires_at):
        # Uniform 404 prevents token enumeration/oracle leakage.
        raise NotFoundError("Shared portfolio not found or expired")

    container.share_links.record_access(share)
    portfolio = _assemble_portfolio(container, share.owner_user_id)
    return build_public_view(portfolio, share.scope)


@router.post("/portfolio/export", response_model=PortfolioExportResponse, status_code=status.HTTP_202_ACCEPTED)
def export_portfolio(
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> PortfolioExportResponse:
    """Snapshot the user's portfolio to S3 (when configured) and enqueue export job."""
    job, _ = container.job_service.enqueue_job(
        owner_user_id=user.user_id,
        job_type=JobType.PORTFOLIO_EXPORT,
    )
    download_url: str | None = None
    ttl: int | None = None

    if container.settings.s3_artifacts_bucket and container.s3._client is not None:
        portfolio = _assemble_portfolio(container, user.user_id)
        key = container.s3.build_object_key(user.user_id, "exports", f"portfolio-{job.job_id}.json")
        container.s3.put_json(key, portfolio.model_dump(mode="json"))
        ttl = container.settings.s3_presigned_url_ttl_seconds
        download_url = container.s3.generate_presigned_download_url(key, expires_in=ttl)

    return PortfolioExportResponse(
        job_id=job.job_id,
        status=job.status.value,
        download_url=download_url,
        expires_in_seconds=ttl,
    )
