"""Portfolio, public sharing, and export schemas (consumed by Member 1)."""

from pydantic import BaseModel, ConfigDict, Field

from backend.schemas.common import ProficiencyLevel, ShareScope, utc_now_iso
from backend.schemas.intelligence import CompetencyRecord
from backend.schemas.repository import RepositorySummary
from backend.schemas.verification import CompetencyScoreBreakdown


class SkillPortfolio(BaseModel):
    """Authenticated owner's full SkillVault portfolio view."""

    user_id: str
    display_name: str = ""
    headline: str = ""
    github_username: str | None = None
    overall_score: float = Field(default=0.0, ge=0.0, le=100.0)
    overall_proficiency: ProficiencyLevel = ProficiencyLevel.FOUNDATIONAL
    score_breakdown: CompetencyScoreBreakdown = Field(default_factory=CompetencyScoreBreakdown)
    repositories: list[RepositorySummary] = Field(default_factory=list)
    competencies: list[CompetencyRecord] = Field(default_factory=list)
    verified_competency_count: int = 0
    total_competency_count: int = 0
    updated_at: str = Field(default_factory=utc_now_iso)


class PublicPortfolioView(BaseModel):
    """Privacy-safe read-only portfolio served via valid share token.

    Explicitly excludes email, internal user_id, audit trails, raw secrets,
    and private job errors.
    """

    display_name: str = ""
    headline: str = ""
    github_username: str | None = None
    scope: ShareScope
    overall_score: float = Field(default=0.0, ge=0.0, le=100.0)
    overall_proficiency: ProficiencyLevel = ProficiencyLevel.FOUNDATIONAL
    score_breakdown: CompetencyScoreBreakdown = Field(default_factory=CompetencyScoreBreakdown)
    competencies: list[CompetencyRecord] = Field(default_factory=list)
    repositories: list[RepositorySummary] = Field(default_factory=list)
    generated_at: str = Field(default_factory=utc_now_iso)


class ShareLinkCreateRequest(BaseModel):
    """Request to create a revocable shareable portfolio link."""

    model_config = ConfigDict(extra="forbid")

    label: str = Field(default="Public Portfolio", min_length=1, max_length=100)
    scope: ShareScope = ShareScope.VERIFIED_SKILLS
    expires_in_days: int = Field(default=30, ge=1, le=365)


class ShareLinkRecord(BaseModel):
    """Persistent share link record (stores SHA-256 hash, never raw token)."""

    share_id: str
    owner_user_id: str
    token_hash: str
    label: str
    scope: ShareScope = ShareScope.VERIFIED_SKILLS
    revoked: bool = False
    expires_at: str
    ttl: int | None = None
    created_at: str = Field(default_factory=utc_now_iso)
    access_count: int = 0
    last_accessed_at: str | None = None


class ShareLinkPublicMetadata(BaseModel):
    """Owner-facing metadata returned when listing share links."""

    share_id: str
    label: str
    scope: ShareScope
    revoked: bool
    expires_at: str
    created_at: str
    access_count: int = 0
    last_accessed_at: str | None = None


class ShareLinkResponse(BaseModel):
    """Returned ONCE upon creation with the raw share token and URL."""

    share_id: str
    token: str
    share_url: str
    label: str
    scope: ShareScope
    expires_at: str


class PortfolioExportResponse(BaseModel):
    """Response for asynchronous portfolio export requests."""

    job_id: str
    status: str
    download_url: str | None = None
    expires_in_seconds: int | None = None
