"""Skill verification schemas for Member 3 (assessments, interviews, scoring)."""

from pydantic import BaseModel, ConfigDict, Field

from backend.schemas.common import (
    AssessmentStatus,
    InterviewStatus,
    ProficiencyLevel,
    utc_now_iso,
)


class ScoringWeights(BaseModel):
    """Canonical SkillVault scoring weights per Master Specification.

    Weights must sum to 1.0:
    - Repository evidence: 25%
    - Practical assessments: 30%
    - Project defence interview: 25%
    - Individual contributions: 10%
    - Engineering quality: 10%
    """

    repository_evidence: float = Field(default=0.25, ge=0.0, le=1.0)
    practical_assessments: float = Field(default=0.30, ge=0.0, le=1.0)
    project_defence_interview: float = Field(default=0.25, ge=0.0, le=1.0)
    individual_contributions: float = Field(default=0.10, ge=0.0, le=1.0)
    engineering_quality: float = Field(default=0.10, ge=0.0, le=1.0)


def proficiency_for_score(score: float) -> ProficiencyLevel:
    """Map numeric score (0-100) to canonical SkillVault proficiency band."""
    if score >= 85.0:
        return ProficiencyLevel.ADVANCED
    if score >= 70.0:
        return ProficiencyLevel.PROFICIENT
    if score >= 50.0:
        return ProficiencyLevel.INTERMEDIATE
    return ProficiencyLevel.FOUNDATIONAL


def compute_weighted_score(
    *,
    repository_evidence: float = 0.0,
    practical_assessments: float = 0.0,
    project_defence_interview: float = 0.0,
    individual_contributions: float = 0.0,
    engineering_quality: float = 0.0,
    weights: ScoringWeights | None = None,
) -> float:
    """Compute bounded weighted competency score (0.0 to 100.0)."""
    w = weights or ScoringWeights()
    raw = (
        repository_evidence * w.repository_evidence
        + practical_assessments * w.practical_assessments
        + project_defence_interview * w.project_defence_interview
        + individual_contributions * w.individual_contributions
        + engineering_quality * w.engineering_quality
    )
    return round(max(0.0, min(100.0, raw)), 2)


class CompetencyScoreBreakdown(BaseModel):
    """Transparent component breakdown explaining a candidate's verified score."""

    repository_evidence: float = Field(default=0.0, ge=0.0, le=100.0)
    practical_assessments: float = Field(default=0.0, ge=0.0, le=100.0)
    project_defence_interview: float = Field(default=0.0, ge=0.0, le=100.0)
    individual_contributions: float = Field(default=0.0, ge=0.0, le=100.0)
    engineering_quality: float = Field(default=0.0, ge=0.0, le=100.0)
    overall_score: float = Field(default=0.0, ge=0.0, le=100.0)
    proficiency_level: ProficiencyLevel = ProficiencyLevel.FOUNDATIONAL


class AssessmentCreateRequest(BaseModel):
    """Request to start a new practical skill assessment."""

    model_config = ConfigDict(extra="forbid")

    skill_id: str = Field(..., min_length=1, max_length=100)
    skill_name: str = Field(..., min_length=1, max_length=120)
    repository_id: str | None = None
    difficulty: str = Field(default="intermediate", pattern=r"^(foundational|intermediate|proficient|advanced)$")


class AssessmentSubmissionRequest(BaseModel):
    """Candidate submission payload for a practical assessment."""

    model_config = ConfigDict(extra="forbid")

    answer_text: str = Field(..., min_length=1, max_length=50000)
    code_snippet: str | None = Field(default=None, max_length=50000)
    language: str | None = Field(default=None, max_length=40)


class AssessmentResult(BaseModel):
    """Evaluation outcome produced by Member 3's grading service."""

    score: float = Field(..., ge=0.0, le=100.0)
    passed: bool
    feedback: str = ""
    rubric_scores: dict[str, float] = Field(default_factory=dict)
    evaluated_at: str = Field(default_factory=utc_now_iso)


class AssessmentRecord(BaseModel):
    """Persistent practical assessment entity stored in DynamoDB."""

    assessment_id: str
    owner_user_id: str
    skill_id: str
    skill_name: str
    repository_id: str | None = None
    difficulty: str = "intermediate"
    status: AssessmentStatus = AssessmentStatus.IN_PROGRESS
    prompt: str = ""
    submission_text: str | None = None
    submission_code: str | None = None
    language: str | None = None
    result: AssessmentResult | None = None
    created_at: str = Field(default_factory=utc_now_iso)
    submitted_at: str | None = None
    updated_at: str = Field(default_factory=utc_now_iso)
    version: int = 1


class InterviewTurn(BaseModel):
    """Single Q&A exchange inside an adaptive project defence interview."""

    turn_number: int = Field(..., ge=1)
    question: str
    answer: str | None = None
    score: float | None = Field(default=None, ge=0.0, le=100.0)
    feedback: str | None = None
    referenced_files: list[str] = Field(default_factory=list)
    created_at: str = Field(default_factory=utc_now_iso)


class InterviewStartRequest(BaseModel):
    """Request to initiate an adaptive project defence interview."""

    model_config = ConfigDict(extra="forbid")

    repository_id: str = Field(..., min_length=1, max_length=128)
    target_skills: list[str] = Field(default_factory=list, max_length=10)


class InterviewResponseRequest(BaseModel):
    """Candidate's answer to the current interview question."""

    model_config = ConfigDict(extra="forbid")

    answer: str = Field(..., min_length=1, max_length=20000)


class InterviewSession(BaseModel):
    """Persistent adaptive interview session entity stored in DynamoDB."""

    interview_id: str
    owner_user_id: str
    repository_id: str
    target_skills: list[str] = Field(default_factory=list)
    status: InterviewStatus = InterviewStatus.CREATED
    turns: list[InterviewTurn] = Field(default_factory=list)
    overall_score: float = Field(default=0.0, ge=0.0, le=100.0)
    summary: str | None = None
    created_at: str = Field(default_factory=utc_now_iso)
    completed_at: str | None = None
    updated_at: str = Field(default_factory=utc_now_iso)
    version: int = 1
