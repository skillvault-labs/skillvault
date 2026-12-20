"""Member 3 contracts. Public questions must never include private rubric fields."""
from __future__ import annotations
from datetime import datetime, timezone
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt, model_validator

class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

BoundedText = Annotated[str, Field(min_length=1, max_length=600)]
Score = Annotated[StrictFloat, Field(ge=0, le=100, allow_inf_nan=False)]
CriterionScore = Annotated[StrictInt, Field(ge=0, le=4)]

class Evidence(StrictModel):
    file_path: str = Field(min_length=1, max_length=512)
    start_line: int = Field(ge=1)
    end_line: int = Field(ge=1)
    description: str = Field(min_length=1, max_length=2000)
    excerpt: str | None = Field(default=None, max_length=2000)
    attribution_status: Literal["individual", "team", "unknown", "known", "provisional", "commit-verified"] = "unknown"

    @model_validator(mode="after")
    def lines_valid(self):
        if self.end_line < self.start_line:
            raise ValueError("end_line must be >= start_line")
        if self.file_path.startswith("/") or "\\" in self.file_path or ".." in self.file_path.split("/"):
            raise ValueError("unsafe evidence path")
        return self

class SkillContext(StrictModel):
    skill_id: str = Field(min_length=1, max_length=128)
    skill_name: str = Field(min_length=1, max_length=200)
    repository_id: str = Field(min_length=1, max_length=128)
    analysis_id: str = Field(min_length=1, max_length=128)
    commit_sha: str = Field(pattern=r"^[a-fA-F0-9]{40}$")
    evidence: list[Evidence] = Field(min_length=1, max_length=12)
    assessment_topics: list[BoundedText] = Field(default_factory=list, max_length=12)

class Criterion(StrictModel):
    key: str = Field(pattern=r"^[a-z][a-z0-9_]{0,47}$")
    description: str = Field(min_length=3, max_length=600)
    weight: int = Field(ge=1, le=100)
    anchors: list[BoundedText] = Field(min_length=2, max_length=5)

class Rubric(StrictModel):
    criteria: list[Criterion] = Field(min_length=2, max_length=8)

    @model_validator(mode="after")
    def weights_valid(self):
        if sum(c.weight for c in self.criteria) != 100:
            raise ValueError("criterion weights must total 100")
        if len({c.key for c in self.criteria}) != len(self.criteria):
            raise ValueError("duplicate criterion keys")
        return self

class QuestionPublic(StrictModel):
    question_id: str
    skill_id: str
    prompt: str = Field(min_length=15, max_length=3000)
    evidence: list[Evidence]
    sequence: int = Field(ge=1)
    difficulty: Literal["foundational", "intermediate", "advanced"] = "intermediate"

class QuestionPrivate(QuestionPublic):
    rubric: Rubric
    expected_concepts: list[BoundedText] = Field(min_length=1, max_length=12)
    kind: Literal["interview", "assessment"]
    def public(self) -> QuestionPublic:
        return QuestionPublic.model_validate(self.model_dump(exclude={"rubric", "expected_concepts", "kind"}))

class AssessmentPublic(QuestionPublic):
    submission_format: Literal["text", "code"] = "text"
    evaluation_method: Literal["ai_static_review"] = "ai_static_review"

class EvaluationResult(StrictModel):
    criterion_scores: dict[str, CriterionScore]
    criterion_feedback: dict[str, BoundedText]
    summary: str = Field(min_length=1, max_length=1500)

class StoredEvaluation(StrictModel):
    question_id: str
    answer_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    criterion_scores: dict[str, CriterionScore]
    criterion_feedback: dict[str, BoundedText] = Field(default_factory=dict)
    answer_text: str = Field(default="", max_length=20000)
    review_required: bool = False
    score: float = Field(ge=0, le=100)
    summary: str
    evaluated_at: datetime
    evaluator_version: str

    def public(self) -> dict:
        return self.model_dump(mode="json", include={"score", "summary", "criterion_scores", "criterion_feedback", "review_required"})

class InterviewSession(StrictModel):
    session_id: str
    user_id: str
    repository_id: str
    analysis_id: str
    skill_id: str
    commit_sha: str = Field(pattern=r"^[a-fA-F0-9]{40}$")
    kind: Literal["interview", "assessment"] = "interview"
    max_questions: int = Field(default=4, ge=1, le=6)
    status: Literal["active", "completed"] = "active"
    questions: list[QuestionPrivate] = Field(default_factory=list)
    evaluations: list[StoredEvaluation] = Field(default_factory=list)
    version: int = Field(default=0, ge=0)

class DimensionScores(StrictModel):
    repository_evidence: Score | None = None
    practical_assessment: Score | None = None
    project_defence: Score | None = None
    individual_contribution: Score | None = None
    engineering_quality: Score | None = None

class VerificationRecord(StrictModel):
    user_id: str
    repository_id: str
    skill_id: str
    score: float | None
    evidence_coverage: float = Field(ge=0, le=1)
    verification_confidence: float = Field(ge=0, le=1)
    status: Literal["verified", "provisional", "insufficient_evidence"]
    level: Literal["Foundational", "Intermediate", "Proficient", "Advanced"] | None
    dimensions: DimensionScores
    scoring_version: str
    evaluated_at: datetime
    rationale: str
    evidence_refs: list[str] = Field(default_factory=list)
