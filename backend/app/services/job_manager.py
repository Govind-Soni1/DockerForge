"""
DockerForge — Async Job Manager
In-memory job store with thread-safe operations.
Tracks pipeline state, logs, retries for each forge job.
"""

import asyncio
import uuid
from datetime import datetime, timedelta
from typing import Optional

from app.models.schemas import JobStatus, LogEntry, RetryAttempt, JobStage, LogLevel


class JobManager:
    """In-memory async job store."""

    JOB_TTL_HOURS = 1  # Auto-cleanup jobs older than this

    def __init__(self):
        self._jobs: dict[str, JobStatus] = {}
        self._lock = asyncio.Lock()

    async def create_job(self, github_url: str) -> str:
        """Create a new job and return its ID."""
        job_id = uuid.uuid4().hex[:12]
        job = JobStatus(
            job_id=job_id,
            status=JobStage.QUEUED,
            stage=JobStage.QUEUED,
            github_url=github_url,
        )
        async with self._lock:
            self._jobs[job_id] = job
        return job_id

    async def get_job(self, job_id: str) -> Optional[JobStatus]:
        """Get job by ID."""
        async with self._lock:
            return self._jobs.get(job_id)

    async def update_stage(self, job_id: str, stage: str):
        """Update the current pipeline stage."""
        async with self._lock:
            job = self._jobs.get(job_id)
            if job:
                job.stage = stage
                job.status = stage

    async def append_log(
        self,
        job_id: str,
        message: str,
        level: str = LogLevel.INFO,
        stage: str = "",
        retry_num: int = 0,
    ):
        """Append a structured log entry to the job."""
        entry = LogEntry(
            timestamp=datetime.utcnow().isoformat(),
            stage=stage,
            retry_num=retry_num,
            level=level,
            message=message,
        )
        async with self._lock:
            job = self._jobs.get(job_id)
            if job:
                job.logs.append(entry)

    async def add_retry(self, job_id: str, retry: RetryAttempt):
        """Add a retry attempt record."""
        async with self._lock:
            job = self._jobs.get(job_id)
            if job:
                job.retries.append(retry)

    async def set_result(
        self,
        job_id: str,
        *,
        status: str,
        dockerfile: Optional[str] = None,
        analysis=None,
        build_success: bool = False,
        run_success: bool = False,
        healthy: bool = False,
        error: str = "",
    ):
        """Set the final result of the job."""
        async with self._lock:
            job = self._jobs.get(job_id)
            if job:
                job.status = status
                job.stage = status
                job.completed_at = datetime.utcnow().isoformat()
                if dockerfile is not None:
                    job.dockerfile = dockerfile
                if analysis is not None:
                    job.analysis = analysis
                job.build_success = build_success
                job.run_success = run_success
                job.healthy = healthy
                job.error = error

    async def cleanup_old_jobs(self):
        """Remove jobs older than TTL."""
        cutoff = datetime.utcnow() - timedelta(hours=self.JOB_TTL_HOURS)
        async with self._lock:
            expired = [
                jid
                for jid, job in self._jobs.items()
                if datetime.fromisoformat(job.created_at) < cutoff
            ]
            for jid in expired:
                del self._jobs[jid]

    def get_log_count(self, job_id: str) -> int:
        """Synchronous log count for SSE polling (no lock needed for read)."""
        job = self._jobs.get(job_id)
        return len(job.logs) if job else 0


# Global singleton
job_manager = JobManager()
