"""Async job handlers for the canonical SkillVault SQS worker."""

import logging
from collections.abc import Awaitable, Callable
from typing import Any

from backend.agents.repository_analysis import analyze_github_repository
from backend.api.deps import ServiceContainer
from backend.core.exceptions import AuthorizationError, NotFoundError, ValidationError
from backend.schemas.common import RepositoryStatus
from backend.schemas.intelligence import CompetencyRecord, EvidenceItem, JobRecord

logger = logging.getLogger("skillvault.worker.handlers")

AnalyzeFn = Callable[[str, str], Awaitable[tuple[Any, Any]]]


def _compute_provisional_competency_score(confidence: float | None, evidence_count: int) -> float:
    """Compute per-competency provisional score matching SupervisorAgent._calculate_scores."""
    if evidence_count <= 0:
        return 0.0
    conf = max(0.0, min(1.0, float(confidence or 0.0)))
    evidence_quality = min(evidence_count / 3.0, 1.0)
    return round(min(((conf * 0.7) + (evidence_quality * 0.3)) * 100.0, 100.0), 2)


def build_repository_analysis_handler(
    container: ServiceContainer,
    *,
    analyze_fn: AnalyzeFn | None = None,
) -> Callable[[JobRecord], Awaitable[dict[str, Any]]]:
    """Build the canonical REPOSITORY_ANALYSIS handler for AsyncJobWorker.

    Enforces repository lookup and ownership validation BEFORE invoking
    ``backend.agents.repository_analysis.analyze_github_repository``.
    Never persists raw source code in DynamoDB or job results.
    """
    run_analysis: AnalyzeFn = analyze_fn or analyze_github_repository

    async def handle_repository_analysis(job: JobRecord) -> dict[str, Any]:
        if not job.repository_id:
            raise ValidationError("REPOSITORY_ANALYSIS job is missing repository_id")

        repo = container.repositories.get_by_id(job.repository_id)
        if repo is None:
            raise NotFoundError(f"Repository '{job.repository_id}' not found")

        if repo.owner_user_id != job.owner_user_id:
            logger.warning(
                "Blocked cross-tenant analysis job %s: job owner %s != repository owner %s",
                job.job_id,
                job.owner_user_id,
                repo.owner_user_id,
            )
            raise AuthorizationError("Job owner does not own the target repository")

        # Mark repository as actively analyzing
        repo.status = RepositoryStatus.ANALYZING
        repo.latest_job_id = job.job_id
        container.repositories.save(repo)

        try:
            report, snapshot = await run_analysis(repo.repository_id, repo.repository_url)
        except Exception:
            repo.status = RepositoryStatus.FAILED
            repo.latest_job_id = job.job_id
            container.repositories.save(repo)
            raise

        if report.repository_id != repo.repository_id or report.commit_sha != snapshot.commit_sha:
            repo.status = RepositoryStatus.FAILED
            repo.latest_job_id = job.job_id
            container.repositories.save(repo)
            raise ValidationError(
                "Analysis report repository_id or commit_sha does not match pinned snapshot"
            )

        # Persist validated competencies (preserving evidence validation & provisional status)
        persisted_competencies: list[CompetencyRecord] = []
        for comp in report.competencies:
            evidence_items = [
                EvidenceItem(
                    file_path=ev.file_path,
                    start_line=ev.start_line,
                    end_line=ev.end_line,
                    description=ev.description,
                    attribution_status=ev.attribution_status,
                    commit_sha=snapshot.commit_sha,
                    repository_id=repo.repository_id,
                )
                for ev in comp.evidence
            ]
            # Keep supervisor's deterministic verification status; never upgrade it here.
            verification_status = (
                comp.verification_status if evidence_items else "insufficient_evidence"
            )
            record = CompetencyRecord(
                skill_id=comp.skill_id,
                skill_name=comp.skill_name,
                category=comp.category,
                evidence=evidence_items,
                verification_status=verification_status,
                confidence=max(0.0, min(1.0, float(comp.confidence))),
                score=_compute_provisional_competency_score(comp.confidence, len(evidence_items)),
                assessment_topics=list(comp.assessment_topics),
                repository_id=repo.repository_id,
                commit_sha=snapshot.commit_sha,
            )
            saved = container.competencies.upsert(repo.owner_user_id, repo.repository_id, record)
            persisted_competencies.append(saved)

        overall_score = round(max(0.0, min(100.0, float(report.overall_score))), 2)

        # Reconcile repository record with snapshot metadata and analysis outcome
        repo.default_branch = snapshot.default_branch
        repo.latest_commit_sha = snapshot.commit_sha
        repo.latest_job_id = job.job_id
        repo.status = RepositoryStatus.ANALYZED
        repo.overall_score = overall_score
        repo.competency_count = len(persisted_competencies)
        container.repositories.save(repo)

        container.record_audit(
            actor_user_id=repo.owner_user_id,
            action="repository.analyzed",
            resource_type="repository",
            resource_id=repo.repository_id,
            metadata={
                "job_id": job.job_id,
                "commit_sha": snapshot.commit_sha,
                "default_branch": snapshot.default_branch,
                "eligible_files": snapshot.eligible_files,
                "files_analyzed": len(snapshot.files),
                "competency_count": len(persisted_competencies),
                "overall_score": overall_score,
            },
        )

        # Never store raw source code in job results.
        snapshot_metadata = {
            "default_branch": snapshot.default_branch,
            "commit_sha": snapshot.commit_sha,
            "eligible_files": snapshot.eligible_files,
            "files_analyzed": len(snapshot.files),
        }
        return {
            "repository_id": repo.repository_id,
            "commit_sha": snapshot.commit_sha,
            "default_branch": snapshot.default_branch,
            "completed_competencies": len(persisted_competencies),
            "overall_score": overall_score,
            "overall_proficiency": report.overall_proficiency,
            "report": {
                "repository_id": report.repository_id,
                "commit_sha": snapshot.commit_sha,
                "overall_score": overall_score,
                "overall_proficiency": report.overall_proficiency,
                "competency_count": len(persisted_competencies),
                "competencies": [c.model_dump(mode="json") for c in persisted_competencies],
            },
            "snapshot": snapshot_metadata,
        }

    return handle_repository_analysis
