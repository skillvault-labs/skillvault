"""CLI entrypoint for running the SkillVault SQS async job worker."""

import asyncio
import contextlib
import signal

from backend.api.deps import build_container
from backend.core.config import get_settings
from backend.core.logging import configure_logging
from backend.jobs.handlers import build_repository_analysis_handler
from backend.jobs.worker import AsyncJobWorker
from backend.schemas.common import JobType
from backend.schemas.intelligence import JobRecord


async def _default_portfolio_export_handler(job: JobRecord) -> dict:
    return {"status": "exported", "job_id": job.job_id}


async def main() -> None:
    settings = get_settings()
    configure_logging(level=settings.log_level, service_name="skillvault-worker")
    container = build_container(settings)
    worker = AsyncJobWorker(
        job_service=container.job_service,
        queue=container.queue,
        max_concurrency=settings.worker_max_concurrency,
    )
    worker.register_handler(
        JobType.REPOSITORY_ANALYSIS,
        build_repository_analysis_handler(container),
    )
    worker.register_handler(JobType.PORTFOLIO_EXPORT, _default_portfolio_export_handler)

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        # Windows event loops do not implement add_signal_handler.
        with contextlib.suppress(NotImplementedError):
            loop.add_signal_handler(sig, worker.stop)

    await worker.run_forever(batch_size=min(settings.worker_max_concurrency, 5), poll_wait_seconds=20)


if __name__ == "__main__":
    asyncio.run(main())
