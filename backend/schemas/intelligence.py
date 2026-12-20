"""AI Intelligence, Evidence, Competency, and Async Job schemas.

Compatible with Member 2's (feat/ai-intelligence) Pydantic models:
- EvidenceItem
- CompetencyRecord
- AnalysisReport
- AnalysisJobResponse
- AnalysisStatusResponse
"""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from backend.schemas.common import (
    AttributionStatus,
    JobStatus,
    JobType,
    ProficiencyLevel,
    VerificationStatus,
    utc_now_iso,
)


class EvidenceItem(BaseModel):
    """A single piece of code evidence supporting a competency claim."""

    file_path: str
    start_line: int = Field(..., ge=1)
    end_line: int = Field(..., ge=1)
    description: str
    attribution_status: AttributionStatus | str = AttributionStatus.UNKNOWN
    commit_sha: str | None = None
    repository_id: str | None = None


class CompetencyRecord(BaseModel):
    """A detected or verified competency with supporting evidence."""

    skill_id: str
    skill_name: str
    category: str
    evidence: list[EvidenceItem] = Field(default_factory=list)
    verification_status: VerificationStatus | str = VerificationStatus.PROVISIONAL
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    score: float = Field(default=0.0, ge=0.0, le=100.0)
    assessment_topics: list[str] = Field(default_factory=list)
    repository_id: str | None = None
    commit_sha: str | None = None
    updated_at: str = Field(default_factory=utc_now_iso)


class AnalysisReport(BaseModel):
    """Full structured analysis report produced by Member 2's SupervisorAgent."""

    repository_id: str
    commit_sha: str
    competencies: list[CompetencyRecord] = Field(default_factory=list)
    overall_score: float = Field(default=0.0, ge=0.0, le=100.0)
    overall_proficiency: ProficiencyLevel | str = ProficiencyLevel.FOUNDATIONAL
    model_id: str | None = None
    analysis_version: str = "1.0.0"
    generated_at: str = Field(default_factory=utc_now_iso)


class AnalysisJobResponse(BaseModel):
    """Immediate response when queuing a repository analysis job (Member 2 compatible)."""

    job_id: str = Field(..., description="Unique identifier for the analysis job")
    repository_id: str = Field(..., description="Internal identifier for the repository")
    job_status: JobStatus | str = Field(..., description="Current status of the analysis job")
    idempotent_replay: bool = False


class AnalysisStatusResponse(BaseModel):
    """Compact polling status response for GET /api/v1/analysis/{job_id}."""

    job_id: str
    status: JobStatus | str
    repository_id: str
    completed_competencies: int = 0
    overall_score: float = 0.0
    error: str | None = None
    updated_at: str | None = None


class JobRecord(BaseModel):
    """Persistent asynchronous job entity stored in DynamoDB."""

    job_id: str
    owner_user_id: str
    job_type: JobType = JobType.REPOSITORY_ANALYSIS
    status: JobStatus = JobStatus.QUEUED
    repository_id: str | None = None
    repository_url: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    result: dict[str, Any] | None = None
    error: str | None = None
    error_code: str | None = None
    attempt: int = Field(default=0, ge=0)
    max_attempts: int = Field(default=3, ge=1, le=10)
    completed_competencies: int = Field(default=0, ge=0)
    overall_score: float = Field(default=0.0, ge=0.0, le=100.0)
    idempotency_key: str | None = None
    correlation_id: str | None = None
    created_at: str = Field(default_factory=utc_now_iso)
    started_at: str | None = None
    completed_at: str | None = None
    updated_at: str = Field(default_factory=utc_now_iso)
    next_retry_at: str | None = None
    ttl: int | None = None
    version: int = 1


class JobCreateRequest(BaseModel):
    """Internal/API request for enqueuing a generic asynchronous job."""

    model_config = ConfigDict(extra="forbid")

    job_type: JobType
    repository_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=128)


class JobTransitionRequest(BaseModel):
    """Worker/service transition update for a job."""

    model_config = ConfigDict(extra="forbid")

    status: JobStatus
    result: dict[str, Any] | None = None
    error: str | None = None
    error_code: str | None = None
    completed_competencies: int | None = Field(default=None, ge=0)
    overall_score: float | None = Field(default=None, ge=0.0, le=100.0)
