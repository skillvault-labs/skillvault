"""Shared enums and common API envelope models for SkillVault.

Canonical source of truth consumed by:
- Member 1 (Frontend & Portfolio)
- Member 2 (AI & Repository Intelligence)
- Member 3 (Skill Verification & Assessments)
- Member 4 (Backend Infrastructure & Platform)
"""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


class Role(StrEnum):
    """Platform RBAC roles mapped from Cognito groups."""

    CANDIDATE = "candidate"
    RECRUITER = "recruiter"
    ADMIN = "admin"


class JobType(StrEnum):
    """Supported asynchronous background job types."""

    REPOSITORY_ANALYSIS = "repository_analysis"
    ASSESSMENT_EVALUATION = "assessment_evaluation"
    INTERVIEW_EVALUATION = "interview_evaluation"
    PORTFOLIO_EXPORT = "portfolio_export"


class JobStatus(StrEnum):
    """Strict state machine statuses for asynchronous jobs."""

    QUEUED = "queued"
    RUNNING = "running"
    RETRYING = "retrying"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


TERMINAL_JOB_STATUSES: frozenset[JobStatus] = frozenset(
    {JobStatus.SUCCEEDED, JobStatus.FAILED, JobStatus.CANCELLED}
)


class RepositoryStatus(StrEnum):
    """Lifecycle status of an imported GitHub repository."""

    PENDING = "pending"
    ANALYZING = "analyzing"
    ANALYZED = "analyzed"
    FAILED = "failed"


class AttributionStatus(StrEnum):
    """Attribution confidence for code evidence (aligned with Member 2)."""

    KNOWN = "known"
    UNKNOWN = "unknown"
    PROVISIONAL = "provisional"
    COMMIT_VERIFIED = "commit-verified"


class VerificationStatus(StrEnum):
    """Verification state for a detected or assessed competency."""

    PROVISIONAL = "provisional"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    EVIDENCE_VALIDATED = "evidence_validated"
    ASSESSMENT_VERIFIED = "assessment_verified"
    INTERVIEW_VERIFIED = "interview_verified"
    VERIFIED = "verified"
    DISPUTED = "disputed"


class ProficiencyLevel(StrEnum):
    """Proficiency band derived from overall weighted score."""

    FOUNDATIONAL = "Foundational"  # < 50
    INTERMEDIATE = "Intermediate"  # 50 - 69.99
    PROFICIENT = "Proficient"      # 70 - 84.99
    ADVANCED = "Advanced"          # 85 - 100


class AssessmentStatus(StrEnum):
    """Lifecycle status for practical skill assessments."""

    DRAFT = "draft"
    IN_PROGRESS = "in_progress"
    SUBMITTED = "submitted"
    EVALUATING = "evaluating"
    GRADED = "graded"
    EXPIRED = "expired"


class InterviewStatus(StrEnum):
    """Lifecycle status for adaptive project defence interviews."""

    CREATED = "created"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    ABANDONED = "abandoned"


class ShareScope(StrEnum):
    """Visibility scope for public shareable portfolio links."""

    SUMMARY = "summary"
    VERIFIED_SKILLS = "verified_skills"
    FULL_PUBLIC = "full_public"


class ErrorDetail(BaseModel):
    """Structured error payload inside ErrorResponse."""

    code: str = Field(..., examples=["NOT_FOUND"])
    message: str = Field(..., examples=["Resource not found"])
    details: dict[str, Any] | None = None
    request_id: str | None = None


class ErrorResponse(BaseModel):
    """Canonical error response envelope across all SkillVault endpoints."""

    model_config = ConfigDict(extra="forbid")

    error: ErrorDetail


class PaginatedResponse(BaseModel, Generic[T]):
    """Cursor-paginated list response for collection endpoints."""

    items: list[T] = Field(default_factory=list)
    next_cursor: str | None = None
    count: int = 0


class HealthResponse(BaseModel):
    """Liveness check response."""

    status: str = "healthy"
    service: str = "skillvault-backend"
    version: str = "1.0.0"
    timestamp: str = Field(default_factory=utc_now_iso)


class DependencyCheck(BaseModel):
    """Readiness state for a single downstream dependency."""

    name: str
    status: str  # "ok" | "degraded" | "unavailable"
    latency_ms: float | None = None
    detail: str | None = None


class ReadinessResponse(BaseModel):
    """Readiness probe response including downstream dependency status."""

    status: str  # "ready" | "not_ready"
    service: str = "skillvault-backend"
    version: str = "1.0.0"
    environment: str
    checks: list[DependencyCheck] = Field(default_factory=list)
    timestamp: str = Field(default_factory=utc_now_iso)
