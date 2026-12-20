"""Contract-backed verification endpoints (Member 3 integration surface)."""

import uuid

from fastapi import APIRouter, Depends, Query, Request, status

from backend.api.deps import ServiceContainer, get_container
from backend.auth.rbac import get_current_user, require_owner_or_admin
from backend.core.exceptions import ConflictError, NotFoundError
from backend.schemas.auth import AuthenticatedUser
from backend.schemas.common import (
    AssessmentStatus,
    InterviewStatus,
    JobType,
    PaginatedResponse,
    utc_now_iso,
)
from backend.schemas.intelligence import CompetencyRecord
from backend.schemas.verification import (
    AssessmentCreateRequest,
    AssessmentRecord,
    AssessmentSubmissionRequest,
    InterviewResponseRequest,
    InterviewSession,
    InterviewStartRequest,
    InterviewTurn,
)
from backend.security.validation import validate_identifier

router = APIRouter(prefix="/api/v1", tags=["verification"])


@router.get("/competencies", response_model=PaginatedResponse[CompetencyRecord])
def list_competencies(
    repository_id: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    cursor: str | None = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> PaginatedResponse[CompetencyRecord]:
    rid = validate_identifier(repository_id, field_name="repository_id") if repository_id else None
    items, next_cursor = container.competencies.list_by_user(
        user.user_id, repository_id=rid, limit=limit, cursor=cursor
    )
    return PaginatedResponse(items=items, next_cursor=next_cursor, count=len(items))


@router.post("/assessments", response_model=AssessmentRecord, status_code=status.HTTP_201_CREATED)
def create_assessment(
    payload: AssessmentCreateRequest,
    request: Request,
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> AssessmentRecord:
    record = AssessmentRecord(
        assessment_id=str(uuid.uuid4()),
        owner_user_id=user.user_id,
        skill_id=payload.skill_id,
        skill_name=payload.skill_name,
        repository_id=payload.repository_id,
        difficulty=payload.difficulty,
        status=AssessmentStatus.IN_PROGRESS,
        prompt=f"Demonstrate practical proficiency in {payload.skill_name} ({payload.difficulty}).",
    )
    container.assessments.create(record)
    container.record_audit(
        actor_user_id=user.user_id,
        action="assessment.create",
        resource_type="assessment",
        resource_id=record.assessment_id,
        ip_address=request.client.host if request.client else None,
    )
    return record


@router.get("/assessments", response_model=PaginatedResponse[AssessmentRecord])
def list_assessments(
    limit: int = Query(default=25, ge=1, le=100),
    cursor: str | None = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> PaginatedResponse[AssessmentRecord]:
    items, next_cursor = container.assessments.list_by_user(user.user_id, limit=limit, cursor=cursor)
    return PaginatedResponse(items=items, next_cursor=next_cursor, count=len(items))


@router.get("/assessments/{assessment_id}", response_model=AssessmentRecord)
def get_assessment(
    assessment_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> AssessmentRecord:
    aid = validate_identifier(assessment_id, field_name="assessment_id")
    record = container.assessments.get_by_id(aid)
    if record is None:
        raise NotFoundError(f"Assessment '{aid}' not found")
    require_owner_or_admin(record.owner_user_id, user)
    return record


@router.post("/assessments/{assessment_id}/submit", response_model=AssessmentRecord)
def submit_assessment(
    assessment_id: str,
    payload: AssessmentSubmissionRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> AssessmentRecord:
    aid = validate_identifier(assessment_id, field_name="assessment_id")
    record = container.assessments.get_by_id(aid)
    if record is None:
        raise NotFoundError(f"Assessment '{aid}' not found")
    require_owner_or_admin(record.owner_user_id, user)
    if record.status != AssessmentStatus.IN_PROGRESS:
        raise ConflictError(f"Assessment cannot be submitted from status '{record.status.value}'")

    expected_version = record.version
    record.submission_text = payload.answer_text
    record.submission_code = payload.code_snippet
    record.language = payload.language
    record.status = AssessmentStatus.SUBMITTED
    record.submitted_at = utc_now_iso()
    saved = container.assessments.save(record, expected_version=expected_version)

    container.job_service.enqueue_job(
        owner_user_id=user.user_id,
        job_type=JobType.ASSESSMENT_EVALUATION,
        repository_id=record.repository_id,
        payload={"assessment_id": record.assessment_id},
    )
    return saved


@router.post("/interviews", response_model=InterviewSession, status_code=status.HTTP_201_CREATED)
def start_interview(
    payload: InterviewStartRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> InterviewSession:
    rid = validate_identifier(payload.repository_id, field_name="repository_id")
    repo = container.repositories.get_by_id(rid)
    if repo is None:
        raise NotFoundError(f"Repository '{rid}' not found")
    require_owner_or_admin(repo.owner_user_id, user)

    first_topic = payload.target_skills[0] if payload.target_skills else f"{repo.github_repo} architecture"
    session = InterviewSession(
        interview_id=str(uuid.uuid4()),
        owner_user_id=user.user_id,
        repository_id=rid,
        target_skills=payload.target_skills,
        status=InterviewStatus.IN_PROGRESS,
        turns=[
            InterviewTurn(
                turn_number=1,
                question=f"Walk through your key engineering decisions for {first_topic}.",
            )
        ],
    )
    container.interviews.create(session)
    return session


@router.get("/interviews", response_model=PaginatedResponse[InterviewSession])
def list_interviews(
    limit: int = Query(default=25, ge=1, le=100),
    cursor: str | None = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> PaginatedResponse[InterviewSession]:
    items, next_cursor = container.interviews.list_by_user(user.user_id, limit=limit, cursor=cursor)
    return PaginatedResponse(items=items, next_cursor=next_cursor, count=len(items))


@router.get("/interviews/{interview_id}", response_model=InterviewSession)
def get_interview(
    interview_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> InterviewSession:
    iid = validate_identifier(interview_id, field_name="interview_id")
    session = container.interviews.get_by_id(iid)
    if session is None:
        raise NotFoundError(f"Interview '{iid}' not found")
    require_owner_or_admin(session.owner_user_id, user)
    return session


@router.post("/interviews/{interview_id}/respond", response_model=InterviewSession)
def respond_to_interview(
    interview_id: str,
    payload: InterviewResponseRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> InterviewSession:
    iid = validate_identifier(interview_id, field_name="interview_id")
    session = container.interviews.get_by_id(iid)
    if session is None:
        raise NotFoundError(f"Interview '{iid}' not found")
    require_owner_or_admin(session.owner_user_id, user)
    if session.status != InterviewStatus.IN_PROGRESS:
        raise ConflictError(f"Interview is not in progress (status='{session.status.value}')")
    if not session.turns:
        raise ConflictError("Interview has no active question")

    expected_version = session.version
    session.turns[-1].answer = payload.answer
    saved = container.interviews.save(session, expected_version=expected_version)

    container.job_service.enqueue_job(
        owner_user_id=user.user_id,
        job_type=JobType.INTERVIEW_EVALUATION,
        repository_id=session.repository_id,
        payload={"interview_id": session.interview_id, "turn_number": session.turns[-1].turn_number},
    )
    return saved
