# apps/modules/shared/services/jobService.py
"""Application service coordinating the shared job lifecycle."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from threading import RLock
from typing import Any

from apps.modules.shared.models.jobModel import Job, JobType
from apps.modules.shared.repositories.jobRepository import JobRepository

ORPHAN_ERROR_MESSAGE = "Interrompu par un redémarrage du serveur"

# Startup recovery runs once per persistent database in this process. The guard
# avoids a second container marking jobs as failed while their worker thread is
# still alive in the same process.
_ORPHAN_CHECK_DONE: set[Path] = set()
_ORPHAN_CHECK_LOCK = RLock()


class JobService:
    """Expose shared job use cases on top of the storage repository."""

    def __init__(self, jobRepo: JobRepository) -> None:
        self._jobRepo = jobRepo

    @property
    def isPersistent(self) -> bool:
        """Whether the underlying repository persists jobs to disk."""
        return self._jobRepo.isPersistent

    def createJob(
        self,
        jobType: JobType,
        config: dict[str, Any],
        userId: str | None,
    ) -> Job:
        """Create and persist a new pending job."""
        job = Job.create(jobType=jobType, config=config, userId=userId)
        self._jobRepo.save(job)
        return job

    def save(self, job: Job) -> None:
        """Persist the current state of a job."""
        self._jobRepo.save(job)

    def findById(self, jobId: str) -> Job | None:
        """Return one job by identifier, or None when unknown."""
        return self._jobRepo.findById(jobId)

    def listAll(
        self,
        userId: str | None = None,
        limit: int = 50,
        jobType: JobType | None = None,
    ) -> list[Job]:
        """Return the most recent jobs, optionally scoped to one user/type."""
        return self._jobRepo.listAll(userId=userId, limit=limit, jobType=jobType)

    def recoverInterruptedJobs(self) -> int:
        """Fail jobs left pending/running by a previous process, once per database."""
        dbPath = self._jobRepo.dbPath
        if dbPath is None:
            return 0
        with _ORPHAN_CHECK_LOCK:
            if dbPath in _ORPHAN_CHECK_DONE:
                return 0
            recovered = self._jobRepo.failActiveJobs(
                finishedAt=datetime.now(UTC),
                errorMessage=ORPHAN_ERROR_MESSAGE,
            )
            _ORPHAN_CHECK_DONE.add(dbPath)
            return recovered
