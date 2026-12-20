"""Coordinator service for durable, idempotent asynchronous jobs."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from backend.aws.events import EventPublisher
from backend.core.exceptions import ConflictError, NotFoundError
from backend.core.logging import get_request_id, redact_sensitive_text
from backend.db.repositories import JobRepository
from backend.jobs.queue import JobQueue
from backend.jobs.state_machine import compute_backoff_seconds, validate_transition
from backend.schemas.common import JobStatus, JobType, utc_now_iso
from backend.schemas.intelligence import JobRecord


class JobService:
    """Manages job creation, deduplication, state transitions, and event publishing."""

    def __init__(
        self,
        job_repo: JobRepository,
        queue: JobQueue | None = None,
        events: EventPublisher | None = None,
        *,
        default_max_attempts: int = 3,
    ) -> None:
        self.job_repo = job_repo
        self.queue = queue
        self.events = events
        self.default_max_attempts = default_max_attempts

    def enqueue_job(
        self,
        *,
        owner_user_id: str,
        job_type: JobType,
        repository_id: str | None = None,
        repository_url: str | None = None,
        payload: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        correlation_id: str | None = None,
        max_attempts: int | None = None,
        job_id: str | None = None,
    ) -> tuple[JobRecord, bool]:
        """Create and enqueue a job with optional atomic idempotency.

        Returns:
            ``(job_record, is_replayed)``
        """
        scope = f"{owner_user_id}:{job_type.value}"
        resolved_job_id = job_id or str(uuid.uuid4())

        if idempotency_key:
            reserved = self.job_repo.reserve_idempotency_key(scope, idempotency_key, resolved_job_id)
            if not reserved:
                existing_id = self.job_repo.lookup_idempotency_key(scope, idempotency_key)
                if existing_id:
                    existing = self.job_repo.get(existing_id)
                    if existing is not None:
                        return existing, True
                raise ConflictError("Duplicate idempotency key is currently being processed")

        corr = correlation_id or get_request_id()
        job = JobRecord(
            job_id=resolved_job_id,
            owner_user_id=owner_user_id,
            job_type=job_type,
            status=JobStatus.QUEUED,
            repository_id=repository_id,
            repository_url=repository_url,
            payload=payload or {},
            idempotency_key=idempotency_key,
            correlation_id=corr,
            max_attempts=max_attempts or self.default_max_attempts,
        )
        self.job_repo.create(job)

        if self.queue is not None and self.queue.is_configured:
            self.queue.enqueue(
                {
                    "job_id": job.job_id,
                    "job_type": job.job_type.value,
                    "owner_user_id": job.owner_user_id,
                    "repository_id": job.repository_id,
                    "correlation_id": corr,
                },
                correlation_id=corr,
                job_type=job.job_type.value,
            )

        if self.events is not None:
            self.events.publish(
                "job.queued",
                owner_user_id=job.owner_user_id,
                resource_id=job.job_id,
                payload={"job_type": job.job_type.value, "repository_id": job.repository_id},
                correlation_id=corr,
            )

        return job, False

    def get_job(self, job_id: str) -> JobRecord:
        job = self.job_repo.get(job_id)
        if job is None:
            raise NotFoundError(f"Job '{job_id}' not found")
        return job

    def mark_running(self, job_id: str) -> JobRecord:
        job = self.get_job(job_id)
        validate_transition(job.status, JobStatus.RUNNING)
        expected_version = job.version
        job.status = JobStatus.RUNNING
        job.attempt += 1
        job.started_at = job.started_at or utc_now_iso()
        job.error = None
        job.error_code = None
        job.next_retry_at = None
        return self.job_repo.save(job, expected_version=expected_version)

    def mark_succeeded(
        self,
        job_id: str,
        *,
        result: dict[str, Any] | None = None,
        completed_competencies: int | None = None,
        overall_score: float | None = None,
    ) -> JobRecord:
        job = self.get_job(job_id)
        validate_transition(job.status, JobStatus.SUCCEEDED)
        expected_version = job.version
        job.status = JobStatus.SUCCEEDED
        job.completed_at = utc_now_iso()
        job.result = result
        if completed_competencies is not None:
            job.completed_competencies = completed_competencies
        if overall_score is not None:
            job.overall_score = round(max(0.0, min(100.0, overall_score)), 2)
        updated = self.job_repo.save(job, expected_version=expected_version)
        if self.events is not None:
            self.events.publish(
                "job.succeeded",
                owner_user_id=updated.owner_user_id,
                resource_id=updated.job_id,
                payload={
                    "job_type": updated.job_type.value,
                    "repository_id": updated.repository_id,
                    "overall_score": updated.overall_score,
                },
                correlation_id=updated.correlation_id,
            )
        return updated

    def mark_failed_or_retry(
        self,
        job_id: str,
        *,
        error: str,
        error_code: str = "JOB_EXECUTION_ERROR",
        retryable: bool = True,
    ) -> tuple[JobRecord, int | None]:
        """Transition job to RETRYING (with backoff) or terminal FAILED.

        Returns:
            ``(updated_job, retry_delay_seconds_or_None)``
        """
        job = self.get_job(job_id)
        expected_version = job.version
        safe_error = redact_sensitive_text(str(error))[:1000]
        job.error = safe_error
        job.error_code = error_code

        if retryable and job.attempt < job.max_attempts:
            validate_transition(job.status, JobStatus.RETRYING)
            delay = int(max(1, compute_backoff_seconds(job.attempt)))
            job.status = JobStatus.RETRYING
            job.next_retry_at = (
                (datetime.now(UTC) + timedelta(seconds=delay)).isoformat().replace("+00:00", "Z")
            )
            updated = self.job_repo.save(job, expected_version=expected_version)
            return updated, delay

        validate_transition(job.status, JobStatus.FAILED)
        job.status = JobStatus.FAILED
        job.completed_at = utc_now_iso()
        updated = self.job_repo.save(job, expected_version=expected_version)
        if self.events is not None:
            self.events.publish(
                "job.failed",
                owner_user_id=updated.owner_user_id,
                resource_id=updated.job_id,
                payload={
                    "job_type": updated.job_type.value,
                    "error_code": error_code,
                    "attempts": updated.attempt,
                },
                correlation_id=updated.correlation_id,
            )
        return updated, None

    def recover_stale_jobs(self, *, stale_after_seconds: int = 600, limit: int = 50) -> list[JobRecord]:
        """Recover jobs interrupted by a worker crash/restart.

        Jobs stuck in RUNNING longer than ``stale_after_seconds`` are re-queued if attempts
        remain, otherwise failed. Optimistic locking makes concurrent sweeps safe.
        """
        cutoff = datetime.now(UTC) - timedelta(seconds=stale_after_seconds)
        recovered: list[JobRecord] = []
        stuck, _ = self.job_repo.list_by_status(JobStatus.RUNNING, limit=limit)
        for job in stuck:
            try:
                touched = datetime.fromisoformat(job.updated_at.replace("Z", "+00:00"))
            except ValueError:
                continue
            if touched > cutoff:
                continue
            try:
                updated, delay = self.mark_failed_or_retry(
                    job.job_id,
                    error="Worker interrupted; job recovered by stale-job sweep",
                    error_code="WORKER_INTERRUPTED",
                    retryable=True,
                )
            except Exception:
                continue  # another sweeper/worker won the race
            if delay is not None and self.queue is not None and self.queue.is_configured:
                self.queue.enqueue(
                    {
                        "job_id": updated.job_id,
                        "job_type": updated.job_type.value,
                        "owner_user_id": updated.owner_user_id,
                        "repository_id": updated.repository_id,
                        "correlation_id": updated.correlation_id,
                    },
                    delay_seconds=delay,
                    correlation_id=updated.correlation_id,
                    job_type=updated.job_type.value,
                )
            recovered.append(updated)
        return recovered

    def cancel_job(self, job_id: str) -> JobRecord:
        job = self.get_job(job_id)
        validate_transition(job.status, JobStatus.CANCELLED)
        expected_version = job.version
        job.status = JobStatus.CANCELLED
        job.completed_at = utc_now_iso()
        return self.job_repo.save(job, expected_version=expected_version)

    def retry_failed_job(self, job_id: str) -> JobRecord:
        job = self.get_job(job_id)
        validate_transition(job.status, JobStatus.QUEUED)
        expected_version = job.version
        job.status = JobStatus.QUEUED
        job.attempt = 0
        job.error = None
        job.error_code = None
        job.completed_at = None
        job.next_retry_at = None
        updated = self.job_repo.save(job, expected_version=expected_version)

        if self.queue is not None and self.queue.is_configured:
            self.queue.enqueue(
                {
                    "job_id": updated.job_id,
                    "job_type": updated.job_type.value,
                    "owner_user_id": updated.owner_user_id,
                    "repository_id": updated.repository_id,
                    "correlation_id": updated.correlation_id,
                },
                correlation_id=updated.correlation_id,
                job_type=updated.job_type.value,
            )
        return updated
