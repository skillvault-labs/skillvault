"""Deterministic, missingness-aware verification policy; never delegate arithmetic to an LLM."""
from datetime import UTC, datetime

from .schemas import DimensionScores, InterviewSession, SkillContext, VerificationRecord

SCORING_VERSION = "verification-v1.1"
WEIGHTS = {
    "repository_evidence": 25,
    "practical_assessment": 30,
    "project_defence": 25,
    "individual_contribution": 10,
    "engineering_quality": 10,
}
REQUIRED = ("repository_evidence", "practical_assessment", "project_defence")


def score_competency(*, user_id: str, repository_id: str, skill_id: str,
                     dimensions: DimensionScores, evidence_refs: list[str] | None = None,
                     evaluated_at: datetime | None = None) -> VerificationRecord:
    """Coverage is weight available / total. Missing values are not treated as zero.

    Thresholds are provisional product policy, not empirical hiring calibration.
    Critical dimensions must all exist, have linked evidence and coverage >= 0.80.
    """
    values = dimensions.model_dump()
    available = {k: v for k, v in values.items() if v is not None}
    coverage = sum(WEIGHTS[k] for k in available) / 100
    refs = list(dict.fromkeys(ref.strip() for ref in (evidence_refs or []) if ref.strip()))
    weighted_score = (sum(WEIGHTS[k] * v for k, v in available.items()) /
                      sum(WEIGHTS[k] for k in available)) if available else None
    final_score = round(weighted_score, 2) if weighted_score is not None else None
    missing_critical = [k for k in REQUIRED if k not in available]
    if not available or not refs:
        status = "insufficient_evidence"
    elif missing_critical or coverage < 0.8:
        status = "provisional"
    elif final_score is not None and final_score >= 70:
        status = "verified"
    else:
        status = "provisional"
    if final_score is None:
        level = None
    elif final_score >= 85:
        level = "Advanced"
    elif final_score >= 70:
        level = "Proficient"
    elif final_score >= 50:
        level = "Intermediate"
    else:
        level = "Foundational"
    # A low score is not transformed into a cheating accusation or hiring decision.
    return VerificationRecord(
        user_id=user_id, repository_id=repository_id, skill_id=skill_id,
        score=final_score, evidence_coverage=round(coverage, 2),
        verification_confidence=round(coverage if refs else 0, 3),
        status=status, level=level, dimensions=dimensions,
        scoring_version=SCORING_VERSION,
        evaluated_at=evaluated_at or datetime.now(UTC),
        rationale=("Missing critical dimensions: " + ", ".join(missing_critical) + ". " if missing_critical else "")
                  + ("Linked evidence is absent. " if not refs else "")
                  + f"Available evidence weight: {coverage:.0%}. Verification requires complete critical dimensions, linked evidence, >=80% coverage and score >=70.",
        evidence_refs=refs,
    )


def score_from_sessions(*, user_id: str, skill: SkillContext,
                        interview: InterviewSession | None = None,
                        assessment: InterviewSession | None = None,
                        repository_evidence: float | None = None,
                        individual_contribution: float | None = None,
                        engineering_quality: float | None = None) -> VerificationRecord:
    """Use completed, owner-bound attempts, not client-supplied assessment scores.

    Review-flagged or incomplete attempts are missing critical evidence until a
    human has reviewed them. Reassessment creates a new attempt; it never adds
    extra weight or overwrites a historical evaluation.
    """
    refs = [f"{skill.commit_sha}:{e.file_path}:{e.start_line}-{e.end_line}" for e in skill.evidence]

    def completed_score(session, kind):
        if session is None:
            return None
        if (session.user_id, session.repository_id, session.analysis_id, session.skill_id,
            session.commit_sha, session.kind) != (user_id, skill.repository_id, skill.analysis_id,
                                                  skill.skill_id, skill.commit_sha, kind):
            raise ValueError("Attempt does not match user and skill snapshot")
        ids = [q.question_id for q in session.questions]
        if (session.status != "completed" or len(ids) != session.max_questions or
            len(set(ids)) != len(ids) or ids != [e.question_id for e in session.evaluations] or
            any(e.review_required for e in session.evaluations)):
            return None
        refs.append(f"{kind}:{session.session_id}:v{session.version}")
        # Recompute from stored rubric judgments instead of trusting a stored aggregate.
        scores = []
        for question, evaluation in zip(session.questions, session.evaluations, strict=True):
            if set(evaluation.criterion_scores) != {c.key for c in question.rubric.criteria}:
                raise ValueError("Stored evaluation rubric mismatch")
            scores.append(sum(c.weight * evaluation.criterion_scores[c.key] / 4
                              for c in question.rubric.criteria))
        return sum(scores) / len(scores)

    dimensions = DimensionScores(repository_evidence=repository_evidence,
        practical_assessment=completed_score(assessment, "assessment"),
        project_defence=completed_score(interview, "interview"),
        individual_contribution=individual_contribution, engineering_quality=engineering_quality)
    return score_competency(user_id=user_id, repository_id=skill.repository_id,
                            skill_id=skill.skill_id, dimensions=dimensions, evidence_refs=refs)
