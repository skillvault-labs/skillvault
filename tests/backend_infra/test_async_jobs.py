"""Tests for async job state machine, idempotency, SQS worker, retries, and DLQ."""

import pytest

from backend.core.exceptions import InvalidStateTransitionError
from backend.jobs.state_machine import compute_backoff_seconds, validate_transition
from backend.jobs.worker import AsyncJobWorker
from backend.schemas.common import JobStatus, JobType


def test_state_machine_transitions():
    validate_transition(JobStatus.QUEUED, JobStatus.RUNNING)
    validate_transition(JobStatus.RUNNING, JobStatus.SUCCEEDED)
    validate_transition(JobStatus.RUNNING, JobStatus.RETRYING)
    validate_transition(JobStatus.RETRYING, JobStatus.RUNNING)
    validate_transition(JobStatus.FAILED, JobStatus.QUEUED)

    with pytest.raises(InvalidStateTransitionError):
        validate_transition(JobStatus.SUCCEEDED, JobStatus.RUNNING)
    with pytest.raises(InvalidStateTransitionError):
        validate_transition(JobStatus.QUEUED, JobStatus.SUCCEEDED)
    with pytest.raises(InvalidStateTransitionError):
        validate_transition(JobStatus.CANCELLED, JobStatus.QUEUED)


def test_backoff_bounds():
    assert compute_backoff_seconds(1, base_seconds=2, jitter=False) == 2.0
    assert compute_backoff_seconds(3, base_seconds=2, jitter=False) == 8.0
    assert compute_backoff_seconds(20, base_seconds=2, max_seconds=60, jitter=False) == 60.0


async def test_idempotent_enqueue_and_worker_success(container):
    job1, replayed1 = container.job_service.enqueue_job(
        owner_user_id="alice",
        job_type=JobType.REPOSITORY_ANALYSIS,
        repository_id="repo-1",
        idempotency_key="import-key-0001",
    )
    job2, replayed2 = container.job_service.enqueue_job(
        owner_user_id="alice",
        job_type=JobType.REPOSITORY_ANALYSIS,
        repository_id="repo-1",
        idempotency_key="import-key-0001",
    )
    assert replayed1 is False
    assert replayed2 is True
    assert job1.job_id == job2.job_id

    async def fake_handler(job):
        return {"completed_competencies": 4, "overall_score": 84.5}

    worker = AsyncJobWorker(container.job_service, container.queue, max_concurrency=2)
    worker.register_handler(JobType.REPOSITORY_ANALYSIS, fake_handler)
    results = await worker.poll_once(max_messages=5, wait_time_seconds=0)
    assert results == [JobStatus.SUCCEEDED]

    stored = container.job_service.get_job(job1.job_id)
    assert stored.status == JobStatus.SUCCEEDED
    assert stored.completed_competencies == 4
    assert stored.overall_score == 84.5


async def test_worker_retry_and_dlq_escalation(container):
    job, _ = container.job_service.enqueue_job(
        owner_user_id="bob",
        job_type=JobType.REPOSITORY_ANALYSIS,
        repository_id="repo-fail",
        max_attempts=2,
    )

    async def failing_handler(_job):
        raise RuntimeError("Upstream failed with secret password=supersecret")

    worker = AsyncJobWorker(container.job_service, container.queue)
    worker.register_handler(JobType.REPOSITORY_ANALYSIS, failing_handler)

    # Attempt 1 -> RETRYING (secret redacted!)
    res1 = await worker.poll_once(max_messages=1)
    assert res1 == [JobStatus.RETRYING]
    mid = container.job_service.get_job(job.job_id)
    assert mid.status == JobStatus.RETRYING
    assert "supersecret" not in (mid.error or "")

    # Attempt 2 -> FAILED and routed to DLQ
    # Manually consume the delayed message by resetting visibility isn't needed in moto for DelaySeconds>=0
    # if we enqueue directly with 0 delay via retry path check:
    res2 = await worker.poll_once(max_messages=1)
    if res2 == []:
        # Message has SQS DelaySeconds > 0; enqueue immediate redelivery for deterministic test
        container.queue.enqueue({"job_id": job.job_id, "job_type": JobType.REPOSITORY_ANALYSIS.value})
        res2 = await worker.poll_once(max_messages=1)

    assert res2 == [JobStatus.FAILED]
    final = container.job_service.get_job(job.job_id)
    assert final.status == JobStatus.FAILED
    dlq_msgs = container.queue.peek_dlq()
    assert len(dlq_msgs) >= 1
    assert dlq_msgs[0]["body"]["job_id"] == job.job_id
