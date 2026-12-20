"""Asynchronous job worker with bounded concurrency, retries, and DLQ routing."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from backend.core.exceptions import AuthorizationError, NotFoundError, ValidationError
from backend.core.logging import set_correlation_context
from backend.jobs.queue import JobQueue, QueueMessage
from backend.jobs.service import JobService
from backend.schemas.common import JobStatus, JobType
from backend.schemas.intelligence import JobRecord

logger = logging.getLogger("skillvault.worker")

JobHandler = Callable[[JobRecord], Awaitable[dict[str, Any]]]


class AsyncJobWorker:
    """Consumes SQS messages, invokes registered async handlers, and handles retries/DLQ."""

    def __init__(
        self,
        job_service: JobService,
        queue: JobQueue,
        *,
        max_concurrency: int = 4,
    ) -> None:
        self.job_service = job_service
        self.queue = queue
        self._semaphore = asyncio.Semaphore(max(1, max_concurrency))
        self._handlers: dict[JobType, JobHandler] = {}
        self._stop_event = asyncio.Event()

    def register_handler(self, job_type: JobType, handler: JobHandler) -> None:
        """Register an async execution handler for a specific JobType."""
        self._handlers[job_type] = handler

    def stop(self) -> None:
        """Signal the worker loop to exit gracefully after in-flight tasks finish."""
        self._stop_event.set()

    async def process_message(self, message: QueueMessage) -> JobStatus | None:
        """Process a single SQS job message safely with bounded concurrency."""
        async with self._semaphore:
            job_id = message.body.get("job_id")
            if not job_id:
                logger.warning("Dropping malformed queue message without job_id: %s", message.message_id)
                self.queue.ack(message.receipt_handle)
                return None

            set_correlation_context(
                request_id=message.body.get("correlation_id") or message.message_id,
                user_id=message.body.get("owner_user_id"),
            )

            job = self.job_service.get_job(job_id)
            if job.status in (JobStatus.SUCCEEDED, JobStatus.CANCELLED):
                self.queue.ack(message.receipt_handle)
                return job.status

            handler = self._handlers.get(job.job_type)
            if handler is None:
                failed, _ = self.job_service.mark_failed_or_retry(
                    job.job_id,
                    error=f"No handler registered for job type '{job.job_type.value}'",
                    error_code="UNSUPPORTED_JOB_TYPE",
                    retryable=False,
                )
                self.queue.send_to_dlq(message.body, reason="unsupported_job_type")
                self.queue.ack(message.receipt_handle)
                return failed.status

            running_job = self.job_service.mark_running(job.job_id)
            try:
                result = await handler(running_job)
                succeeded = self.job_service.mark_succeeded(
                    job.job_id,
                    result=result,
                    completed_competencies=result.get("completed_competencies"),
                    overall_score=result.get("overall_score"),
                )
                self.queue.ack(message.receipt_handle)
                return succeeded.status
            except Exception as exc:
                retryable = not isinstance(exc, (AuthorizationError, NotFoundError, ValidationError))
                updated, retry_delay = self.job_service.mark_failed_or_retry(
                    job.job_id,
                    error=str(exc),
                    error_code=type(exc).__name__.upper(),
                    retryable=retryable,
                )
                if retry_delay is not None:
                    # Re-enqueue with calculated backoff delay and ack original delivery.
                    self.queue.enqueue(
                        message.body,
                        delay_seconds=retry_delay,
                        correlation_id=job.correlation_id,
                        job_type=job.job_type.value,
                    )
                else:
                    self.queue.send_to_dlq(message.body, reason=updated.error or "max_attempts_exceeded")
                self.queue.ack(message.receipt_handle)
                return updated.status

    async def poll_once(self, *, max_messages: int = 5, wait_time_seconds: int = 0) -> list[JobStatus | None]:
        """Receive one batch of messages and process them concurrently."""
        messages = self.queue.receive(max_messages=max_messages, wait_time_seconds=wait_time_seconds)
        if not messages:
            return []
        return list(await asyncio.gather(*(self.process_message(m) for m in messages)))

    async def run_forever(self, *, poll_wait_seconds: int = 10, batch_size: int = 5) -> None:
        """Continuously poll SQS until stop() is called."""
        logger.info("Starting SkillVault async job worker")
        while not self._stop_event.is_set():
            try:
                processed = await self.poll_once(
                    max_messages=batch_size,
                    wait_time_seconds=poll_wait_seconds,
                )
                if not processed:
                    await asyncio.sleep(0.1)
            except Exception as exc:
                logger.exception("Worker poll iteration failed: %s", exc)
                await asyncio.sleep(1.0)
        logger.info("SkillVault async job worker stopped cleanly")
