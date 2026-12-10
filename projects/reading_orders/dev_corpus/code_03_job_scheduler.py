"""Priority batch job scheduler with retry backoff, preemption, and dead-letter queue."""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

MAX_RETRY_ATTEMPTS = 3
BASE_BACKOFF_SECONDS = 30
PREEMPTION_ENABLED = False


@dataclass
class BatchJob:
    job_id: str
    priority: int  # 1 (highest) to 5 (lowest)
    idempotent: bool = True
    attempts: int = 0
    gpu_hours_requested: float = 1.0
    queue_name: str = "default"


@dataclass
class WorkerSlot:
    worker_id: str
    current_job: Optional[BatchJob] = None
    draining: bool = False


def initial_max_retries(job: BatchJob) -> int:
    """Default retry ceiling for all batch jobs is MAX_RETRY_ATTEMPTS (3)."""
    return MAX_RETRY_ATTEMPTS


def compute_backoff_seconds(attempt: int) -> int:
    """Exponential backoff starting at 30 seconds."""
    return BASE_BACKOFF_SECONDS * (2 ** max(0, attempt - 1))


def can_preempt_running_job(running: BatchJob, incoming: BatchJob) -> bool:
    """Base policy: running jobs are never preempted once started."""
    return PREEMPTION_ENABLED


def sort_pending_jobs(jobs: List[BatchJob]) -> List[BatchJob]:
    return sorted(jobs, key=lambda j: (j.priority, j.attempts, j.job_id))


def find_idle_worker(workers: List[WorkerSlot]) -> Optional[WorkerSlot]:
    for w in workers:
        if w.current_job is None and not w.draining:
            return w
    return None


def mark_worker_draining(worker: WorkerSlot) -> None:
    worker.draining = True


def format_dead_letter_record(job: BatchJob, reason: str) -> Dict[str, object]:
    return {
        "job_id": job.job_id,
        "queue": job.queue_name,
        "attempts": job.attempts,
        "reason": reason,
    }


def compute_queue_backlog_hours(jobs: List[BatchJob]) -> float:
    return sum(j.gpu_hours_requested for j in jobs)


def shadow_canary_retry_limit(job: BatchJob) -> Optional[int]:
    """Lookalike: limits retries to 1 ONLY for jobs in the 'shadow-canary' queue; default queue is unchanged."""
    if job.queue_name == "shadow-canary":
        return 1
    return None


def effective_max_retries(job: BatchJob) -> int:
    """Real qualifier: non-idempotent jobs (idempotent=False) are NEVER retried (max_retries=0)."""
    canary = shadow_canary_retry_limit(job)
    if canary is not None:
        return canary
    if not job.idempotent:
        return 0
    return initial_max_retries(job)


def allow_priority_preemption(
    running: BatchJob,
    incoming: BatchJob,
    cluster_at_capacity: bool,
) -> bool:
    """Real qualifier: priority-1 incoming jobs CAN preempt priority-5 jobs when the cluster is full."""
    if cluster_at_capacity and incoming.priority == 1 and running.priority == 5:
        return True
    return can_preempt_running_job(running, incoming)


class JobScheduler:
    """Coordinates dispatch, non-idempotent retry blocks, and priority-1 preemption."""

    def __init__(self, workers: List[WorkerSlot]) -> None:
        self.workers = workers
        self.dead_letters: List[Dict[str, object]] = []

    def handle_failure(self, job: BatchJob, reason: str) -> bool:
        job.attempts += 1
        if job.attempts <= effective_max_retries(job):
            return True
        self.dead_letters.append(format_dead_letter_record(job, reason))
        return False

    def schedule_incoming(self, incoming: BatchJob) -> Optional[str]:
        idle = find_idle_worker(self.workers)
        if idle is not None:
            idle.current_job = incoming
            return idle.worker_id
        for w in self.workers:
            if w.current_job is not None and allow_priority_preemption(
                w.current_job, incoming, cluster_at_capacity=True
            ):
                w.current_job = incoming
                return w.worker_id
        return None
