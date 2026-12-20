"""GitHub repository import and metadata schemas."""

from pydantic import BaseModel, ConfigDict, Field

from backend.schemas.common import RepositoryStatus, utc_now_iso


class ImportRepoRequest(BaseModel):
    """Request payload for importing a GitHub repository (compatible with Member 2)."""

    model_config = ConfigDict(extra="ignore")

    repository_url: str = Field(..., description="Canonical GitHub repository URL")
    idempotency_key: str | None = Field(
        default=None,
        min_length=8,
        max_length=128,
        description="Optional client-supplied key to deduplicate repeated import requests",
    )


class CommitSnapshot(BaseModel):
    """Immutable reference to an analysed repository commit."""

    commit_sha: str
    default_branch: str = "main"
    committed_at: str | None = None
    author_login: str | None = None


class RepositoryRecord(BaseModel):
    """Persistent repository entity stored in DynamoDB."""

    repository_id: str
    owner_user_id: str
    repository_url: str
    github_owner: str
    github_repo: str
    default_branch: str = "main"
    latest_commit_sha: str | None = None
    status: RepositoryStatus = RepositoryStatus.PENDING
    latest_job_id: str | None = None
    overall_score: float = Field(default=0.0, ge=0.0, le=100.0)
    competency_count: int = Field(default=0, ge=0)
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)
    version: int = 1


class RepositorySummary(BaseModel):
    """Lightweight repository representation for portfolio and list views."""

    repository_id: str
    repository_url: str
    github_owner: str
    github_repo: str
    default_branch: str
    latest_commit_sha: str | None = None
    status: RepositoryStatus
    overall_score: float = 0.0
    competency_count: int = 0
    updated_at: str
