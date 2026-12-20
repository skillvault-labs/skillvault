"""Bridge Member 2 evidence + Member 4 persistence to Member 3 services.

Call only after authenticating the candidate and checking ownership. Do not
construct SkillContext from request bodies or raw, unvalidated LLM reports.
"""
from .integrity import redact
from .schemas import Evidence, SkillContext


def context_from_competency(*, competency, repository_id: str, analysis_id: str,
                            commit_sha: str, snapshot_files: dict[str, str]) -> SkillContext:
    """Validate each line range against the exact trusted, already fetched snapshot.

    The caller must establish that snapshot_files really belongs to commit_sha
    and that the competency belongs to the authenticated repository and analysis.
    """
    source = competency.model_dump() if hasattr(competency, "model_dump") else competency
    if source.get("repository_id") not in (None, repository_id):
        raise ValueError("Competency repository mismatch")
    if source.get("commit_sha") not in (None, commit_sha):
        raise ValueError("Competency commit mismatch")
    evidence = []
    for item in source.get("evidence", []):
        if item.get("repository_id") not in (None, repository_id) or item.get("commit_sha") not in (None, commit_sha):
            raise ValueError("Evidence snapshot mismatch")
        ref = Evidence.model_validate({k: item[k] for k in ("file_path", "start_line", "end_line", "description", "attribution_status") if k in item})
        content = snapshot_files.get(ref.file_path)
        if content is None or ref.end_line > len(content.splitlines()):
            raise ValueError("Evidence does not match repository snapshot")
        # Use actual pinned source, not model-written snippets; bounded and redacted.
        excerpt = redact("\n".join(content.splitlines()[ref.start_line-1:ref.end_line]))[:2000]
        evidence.append(ref.model_copy(update={"excerpt": excerpt}))
    return SkillContext(skill_id=source["skill_id"], skill_name=source["skill_name"],
        repository_id=repository_id, analysis_id=analysis_id, commit_sha=commit_sha,
        evidence=evidence, assessment_topics=source.get("assessment_topics", []))


def build_service(container, model):
    """Use the existing Member 4 table client, no new AWS resources."""
    from backend.core.exceptions import ConflictError

    from .service import InterviewService
    from .storage import DynamoVerificationStore
    return InterviewService(model, DynamoVerificationStore(container.db, ConflictError))


def to_public_state(session):
    """Candidate-facing projection; private rubrics and stored responses never included."""
    return {
        "session_id": session.session_id,
        "repository_id": session.repository_id,
        "skill_id": session.skill_id,
        "status": session.status,
        "kind": session.kind,
        "total_questions": session.max_questions,
        "question": session.questions[-1].public().model_dump(mode="json") if session.status == "active" else None,
        "evaluations": [result.public() for result in session.evaluations],
    }
