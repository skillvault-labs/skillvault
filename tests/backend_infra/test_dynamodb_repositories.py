"""Tests for DynamoDB single-table repositories, optimistic locking, pagination, and GSIs."""

import pytest

from backend.core.exceptions import ConflictError
from backend.schemas.auth import UserProfile
from backend.schemas.common import JobStatus, JobType
from backend.schemas.intelligence import CompetencyRecord, EvidenceItem, JobRecord
from backend.schemas.repository import RepositoryRecord


def test_user_profile_optimistic_locking(container):
    profile = UserProfile(user_id="u-opt", display_name="Shreyas", headline="Backend Engineer")
    container.users.upsert(profile)

    loaded = container.users.get("u-opt")
    assert loaded is not None and loaded.version == 1

    loaded.headline = "Senior Backend Engineer"
    updated = container.users.save_with_version(loaded, expected_version=1)
    assert updated.version == 2

    # Stale write must fail with ConflictError
    stale = UserProfile(user_id="u-opt", display_name="Stale", version=1)
    with pytest.raises(ConflictError):
        container.users.save_with_version(stale, expected_version=1)


def test_repository_crud_and_pagination(container):
    for i in range(5):
        container.repositories.create(
            RepositoryRecord(
                repository_id=f"repo-{i}",
                owner_user_id="u-page",
                repository_url=f"https://github.com/org/repo-{i}",
                github_owner="org",
                github_repo=f"repo-{i}",
            )
        )

    page1, cursor = container.repositories.list_by_user("u-page", limit=2)
    assert len(page1) == 2
    assert cursor is not None

    page2, cursor2 = container.repositories.list_by_user("u-page", limit=2, cursor=cursor)
    assert len(page2) == 2
    assert cursor2 is not None

    page3, cursor3 = container.repositories.list_by_user("u-page", limit=2, cursor=cursor2)
    assert len(page3) == 1
    assert cursor3 is None

    # Direct GSI1 lookup
    found = container.repositories.get_by_id("repo-3")
    assert found is not None and found.github_repo == "repo-3"

    # Other user sees zero repositories
    other, _ = container.repositories.list_by_user("u-other")
    assert other == []


def test_job_gsi_and_idempotency_lock(container):
    assert container.jobs.reserve_idempotency_key("u1:repo", "idem-key-1234", "job-a") is True
    assert container.jobs.reserve_idempotency_key("u1:repo", "idem-key-1234", "job-b") is False
    assert container.jobs.lookup_idempotency_key("u1:repo", "idem-key-1234") == "job-a"

    job = JobRecord(
        job_id="job-a",
        owner_user_id="u1",
        job_type=JobType.REPOSITORY_ANALYSIS,
        status=JobStatus.QUEUED,
        repository_id="r1",
    )
    container.jobs.create(job)

    by_user, _ = container.jobs.list_by_user("u1")
    assert [j.job_id for j in by_user] == ["job-a"]

    by_status, _ = container.jobs.list_by_status(JobStatus.QUEUED)
    assert [j.job_id for j in by_status] == ["job-a"]


def test_competency_decimal_roundtrip(container):
    comp = CompetencyRecord(
        skill_id="dynamodb",
        skill_name="Amazon DynamoDB",
        category="Cloud",
        confidence=0.92,
        score=88.5,
        evidence=[
            EvidenceItem(
                file_path="backend/db/dynamodb.py",
                start_line=1,
                end_line=50,
                description="Single-table wrapper",
                attribution_status="commit-verified",
            )
        ],
    )
    container.competencies.upsert("u1", "repo-1", comp)
    items, _ = container.competencies.list_by_user("u1", repository_id="repo-1")
    assert len(items) == 1
    assert items[0].confidence == 0.92
    assert items[0].score == 88.5
