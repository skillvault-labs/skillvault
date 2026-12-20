"""Strict asynchronous job state machine and retry backoff calculation."""

import random

from backend.core.exceptions import InvalidStateTransitionError
from backend.schemas.common import TERMINAL_JOB_STATUSES, JobStatus

ALLOWED_JOB_TRANSITIONS: dict[JobStatus, frozenset[JobStatus]] = {
    JobStatus.QUEUED: frozenset({JobStatus.RUNNING, JobStatus.FAILED, JobStatus.CANCELLED}),
    JobStatus.RUNNING: frozenset(
        {JobStatus.SUCCEEDED, JobStatus.FAILED, JobStatus.RETRYING, JobStatus.CANCELLED}
    ),
    JobStatus.RETRYING: frozenset({JobStatus.RUNNING, JobStatus.FAILED, JobStatus.CANCELLED}),
    JobStatus.SUCCEEDED: frozenset(),
    JobStatus.FAILED: frozenset({JobStatus.QUEUED}),  # manual retry only
    JobStatus.CANCELLED: frozenset(),
}


def validate_transition(current: JobStatus, target: JobStatus) -> None:
    """Raise InvalidStateTransitionError if ``current -> target`` is disallowed."""
    if current == target:
        return
    allowed = ALLOWED_JOB_TRANSITIONS.get(current, frozenset())
    if target not in allowed:
        raise InvalidStateTransitionError(
            f"Cannot transition job from '{current.value}' to '{target.value}'"
        )


def is_terminal(status: JobStatus) -> bool:
    return status in TERMINAL_JOB_STATUSES


def compute_backoff_seconds(
    attempt: int,
    *,
    base_seconds: float = 2.0,
    max_seconds: float = 300.0,
    jitter: bool = True,
) -> float:
    """Compute bounded exponential backoff delay for retry attempts."""
    exp = min(max_seconds, base_seconds * (2 ** max(0, attempt - 1)))
    if not jitter:
        return round(exp, 2)
    return round(random.uniform(exp * 0.5, exp), 2)
