"""Integration tests for canonical REPOSITORY_ANALYSIS worker & API workflow."""

import json

import pytest

from backend.agents.bedrock_client import AnalysisReport
from backend.agents.bedrock_client import CompetencyRecord as AICompetencyRecord
from backend.agents.bedrock_client import EvidenceItem as AIEvidenceItem
from backend.app import get_default_app
from backend.jobs.handlers import build_repository_analysis_handler
from backend.jobs.worker import AsyncJobWorker
from backend.repositories.github_client import RepositorySnapshot
from backend.schemas.common import JobStatus, JobType, RepositoryStatus


def test_production_entrypoint_is_canonical_app():
    """Ensure backend.app:get_default_app serves the canonical authenticated API."""
    app = get_default_app()
    paths = set(app.openapi()["paths"].keys())
    assert "/health" in paths
    assert "/api/v1/repositories/import" in paths
    assert "/api/v1/analysis/{job_id}" in paths
    assert "/api/v1/skills" in paths
    assert "/api/v1/jobs/{job_id}" in paths


def test_import_persists_repository_before_enqueuing_job(client, container, token_factory, monkeypatch):
    """Verify the race condition fix: repository record exists in DynamoDB before SQS enqueue."""
    headers = {"Authorization": f"Bearer {token_factory(sub='cand-race-1')}"}
    observed: dict[str, object] = {}

    original_enqueue = container.job_service.enqueue_job

    def spy_enqueue(*args, **kwargs):
        repo_id = kwargs["repository_id"]
        job_id = kwargs["job_id"]
        existing = container.repositories.get_by_id(repo_id)
        observed["repo_exists_at_enqueue"] = existing is not None
        observed["latest_job_id_matches"] = existing is not None and existing.latest_job_id == job_id
        return original_enqueue(*args, **kwargs)

    monkeypatch.setattr(container.job_service, "enqueue_job", spy_enqueue)

    resp = client.post(
        "/api/v1/repositories/import",
        json={"repository_url": "https://github.com/skillvault-labs/skillvault"},
        headers=headers,
    )
    assert resp.status_code == 202
    assert observed["repo_exists_at_enqueue"] is True
    assert observed["latest_job_id_matches"] is True

    body = resp.json()
    repo = container.repositories.get_by_id(body["repository_id"])
    assert repo is not None
    assert repo.latest_job_id == body["job_id"]
    assert repo.status == RepositoryStatus.PENDING


def test_import_idempotency_does_not_create_duplicate_repositories(client, container, token_factory):
    """Fast-path idempotency returns the existing job without creating duplicate repository rows."""
    headers = {
        "Authorization": f"Bearer {token_factory(sub='cand-idem-1')}",
        "Idempotency-Key": "idem-race-check-0001",
    }
    first = client.post(
        "/api/v1/repositories/import",
        json={"repository_url": "https://github.com/skillvault-labs/skillvault"},
        headers=headers,
    )
    second = client.post(
        "/api/v1/repositories/import",
        json={"repository_url": "https://github.com/skillvault-labs/skillvault"},
        headers=headers,
    )
    assert first.status_code == 202
    assert second.status_code == 202
    assert first.json()["job_id"] == second.json()["job_id"]
    assert first.json()["idempotent_replay"] is False
    assert second.json()["idempotent_replay"] is True

    repos, _ = container.repositories.list_by_user("cand-idem-1")
    assert len(repos) == 1


@pytest.mark.asyncio
async def test_handler_blocks_cross_tenant_ownership_and_fails_fast(client, container, token_factory):
    """Cross-tenant job must fail immediately without retries and never call analyze_github_repository."""
    owner_headers = {"Authorization": f"Bearer {token_factory(sub='owner-user')}"}
    imp = client.post(
        "/api/v1/repositories/import",
        json={"repository_url": "https://github.com/skillvault-labs/skillvault"},
        headers=owner_headers,
    )
    assert imp.status_code == 202
    repo_id = imp.json()["repository_id"]

    # Forge a job owned by a different user targeting owner-user's repository.
    forged_job, _ = container.job_service.enqueue_job(
        owner_user_id="attacker-user",
        job_type=JobType.REPOSITORY_ANALYSIS,
        repository_id=repo_id,
        repository_url="https://github.com/skillvault-labs/skillvault",
    )

    called = False

    async def fail_if_called(rid, url):
        nonlocal called
        called = True
        raise AssertionError("analyze_github_repository must not be called for unauthorized jobs")

    worker = AsyncJobWorker(container.job_service, container.queue)
    worker.register_handler(
        JobType.REPOSITORY_ANALYSIS,
        build_repository_analysis_handler(container, analyze_fn=fail_if_called),
    )

    # Drain until we process forged_job
    messages = container.queue.receive(max_messages=10)
    target = [m for m in messages if m.body.get("job_id") == forged_job.job_id]
    assert len(target) == 1
    status = await worker.process_message(target[0])

    assert status == JobStatus.FAILED
    assert called is False
    updated = container.job_service.get_job(forged_job.job_id)
    assert updated.attempt == 1  # non-retryable, failed on first attempt
    assert updated.error_code == "AUTHORIZATIONERROR"
    dlq_msgs = container.queue._client.receive_message(
        QueueUrl=container.queue.dlq_url, MaxNumberOfMessages=10
    ).get("Messages", [])
    assert len(dlq_msgs) == 1

    # Original owner's repository status remains untouched
    repo = container.repositories.get_by_id(repo_id)
    assert repo is not None
    assert repo.status == RepositoryStatus.PENDING


@pytest.mark.asyncio
async def test_handler_marks_repository_failed_on_missing_repo(container):
    """Job targeting a deleted/missing repository fails fast to DLQ."""
    job, _ = container.job_service.enqueue_job(
        owner_user_id="cand-missing",
        job_type=JobType.REPOSITORY_ANALYSIS,
        repository_id="nonexistent-repo-id",
        repository_url="https://github.com/skillvault-labs/skillvault",
    )
    worker = AsyncJobWorker(container.job_service, container.queue)
    worker.register_handler(
        JobType.REPOSITORY_ANALYSIS,
        build_repository_analysis_handler(container),
    )

    statuses = await worker.poll_once(max_messages=5)
    assert statuses == [JobStatus.FAILED]
    updated = container.job_service.get_job(job.job_id)
    assert updated.error_code == "NOTFOUNDERROR"
    assert updated.attempt == 1
    dlq_msgs = container.queue._client.receive_message(
        QueueUrl=container.queue.dlq_url, MaxNumberOfMessages=10
    ).get("Messages", [])
    assert len(dlq_msgs) == 1


@pytest.mark.asyncio
async def test_full_import_sqs_worker_dynamodb_polling_flow(client, container, token_factory):
    """Test import -> SQS -> worker -> analysis -> DynamoDB -> frontend polling without storing raw source."""
    headers = {"Authorization": f"Bearer {token_factory(sub='cand-full-flow')}"}
    imp = client.post(
        "/api/v1/repositories/import",
        json={"repository_url": "https://github.com/skillvault-labs/skillvault"},
        headers=headers,
    )
    assert imp.status_code == 202
    job_id = imp.json()["job_id"]
    repo_id = imp.json()["repository_id"]

    commit_sha = "a" * 40
    secret_marker = "RAW_SOURCE_MUST_NOT_BE_PERSISTED"

    async def fake_analyze(rid: str, url: str):
        assert rid == repo_id
        assert url == "https://github.com/skillvault-labs/skillvault"
        snapshot = RepositorySnapshot(
            default_branch="main",
            commit_sha=commit_sha,
            files={"backend/app.py": f"# {secret_marker}\ndef create_app():\n    return None\n"},
            eligible_files=12,
        )
        report = AnalysisReport(
            repository_id=rid,
            commit_sha=commit_sha,
            competencies=[
                AICompetencyRecord(
                    skill_id="fastapi-backend",
                    skill_name="FastAPI Backend Design",
                    category="Backend",
                    confidence=0.85,
                    verification_status="provisional",
                    assessment_topics=["dependency injection", "middleware"],
                    evidence=[
                        AIEvidenceItem(
                            file_path="backend/app.py",
                            start_line=2,
                            end_line=3,
                            description="Defines FastAPI application factory",
                            attribution_status="unknown",
                        )
                    ],
                ),
                AICompetencyRecord(
                    skill_id="unproven-skill",
                    skill_name="Unproven Skill",
                    category="Other",
                    confidence=0.9,
                    verification_status="provisional",
                    evidence=[],
                ),
            ],
            overall_score=41.5,
            overall_proficiency="Foundational",
        )
        return report, snapshot

    worker = AsyncJobWorker(container.job_service, container.queue)
    worker.register_handler(
        JobType.REPOSITORY_ANALYSIS,
        build_repository_analysis_handler(container, analyze_fn=fake_analyze),
    )

    statuses = await worker.poll_once(max_messages=5)
    assert statuses == [JobStatus.SUCCEEDED]

    # Frontend polling endpoint
    poll = client.get(f"/api/v1/analysis/{job_id}", headers=headers)
    assert poll.status_code == 200
    poll_body = poll.json()
    assert poll_body["status"] == "succeeded"
    assert poll_body["repository_id"] == repo_id
    assert poll_body["completed_competencies"] == 2
    assert poll_body["overall_score"] == 41.5

    # Full job detail contains report & snapshot metadata, never raw source
    job_resp = client.get(f"/api/v1/jobs/{job_id}", headers=headers)
    assert job_resp.status_code == 200
    job_json = job_resp.json()
    assert secret_marker not in json.dumps(job_json)
    assert job_json["result"]["commit_sha"] == commit_sha
    assert job_json["result"]["snapshot"] == {
        "default_branch": "main",
        "commit_sha": commit_sha,
        "eligible_files": 12,
        "files_analyzed": 1,
    }

    # Repository record reconciled
    repo_resp = client.get(f"/api/v1/repositories/{repo_id}", headers=headers)
    assert repo_resp.status_code == 200
    repo_body = repo_resp.json()
    assert repo_body["status"] == "analyzed"
    assert repo_body["default_branch"] == "main"
    assert repo_body["latest_commit_sha"] == commit_sha
    assert repo_body["overall_score"] == 41.5
    assert repo_body["competency_count"] == 2

    # Persisted competencies preserve provisional / insufficient_evidence & attribution_status=unknown
    skills_resp = client.get(f"/api/v1/skills?repository_id={repo_id}", headers=headers)
    assert skills_resp.status_code == 200
    skills = {s["skill_id"]: s for s in skills_resp.json()["items"]}
    assert skills["fastapi-backend"]["verification_status"] == "provisional"
    assert skills["fastapi-backend"]["commit_sha"] == commit_sha
    assert skills["fastapi-backend"]["evidence"][0]["attribution_status"] == "unknown"
    assert skills["unproven-skill"]["verification_status"] == "insufficient_evidence"
    assert skills["unproven-skill"]["score"] == 0.0


@pytest.mark.asyncio
async def test_handler_marks_repository_failed_when_analysis_errors(client, container, token_factory):
    """If analysis throws, repository status is reconciled to FAILED."""
    headers = {"Authorization": f"Bearer {token_factory(sub='cand-fail-1')}"}
    imp = client.post(
        "/api/v1/repositories/import",
        json={"repository_url": "https://github.com/skillvault-labs/skillvault"},
        headers=headers,
    )
    repo_id = imp.json()["repository_id"]

    async def boom(rid: str, url: str):
        raise RuntimeError("GitHub API error 503")

    worker = AsyncJobWorker(container.job_service, container.queue)
    worker.register_handler(
        JobType.REPOSITORY_ANALYSIS,
        build_repository_analysis_handler(container, analyze_fn=boom),
    )

    statuses = await worker.poll_once(max_messages=5)
    assert statuses == [JobStatus.RETRYING]

    repo = container.repositories.get_by_id(repo_id)
    assert repo is not None
    assert repo.status == RepositoryStatus.FAILED
