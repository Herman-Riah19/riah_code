# apps/modules/shared/repositories/jobRepository.py
"""Persistence repository for shared background jobs."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from threading import RLock
from typing import Any

from apps.modules.shared.models.jobModel import Job, JobStatus, JobType
from apps.modules.shared.storage.sqliteStorage import SQLiteStorage

JOBS_SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    jobType TEXT NOT NULL,
    status TEXT NOT NULL,
    config TEXT NOT NULL,
    userId TEXT,
    createdAt TEXT NOT NULL,
    startedAt TEXT,
    finishedAt TEXT,
    progress TEXT NOT NULL DEFAULT '{}',
    error TEXT,
    resumeFrom TEXT,
    result TEXT
);
CREATE INDEX IF NOT EXISTS idx_jobs_user_created ON jobs(userId, createdAt);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
"""

UPSERT_JOB_SQL = """
INSERT INTO jobs (
    id, jobType, status, config, userId, createdAt,
    startedAt, finishedAt, progress, error, resumeFrom, result
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(id) DO UPDATE SET
    jobType = excluded.jobType,
    status = excluded.status,
    config = excluded.config,
    userId = excluded.userId,
    createdAt = excluded.createdAt,
    startedAt = excluded.startedAt,
    finishedAt = excluded.finishedAt,
    progress = excluded.progress,
    error = excluded.error,
    resumeFrom = excluded.resumeFrom,
    result = excluded.result
"""

FAIL_ACTIVE_JOBS_SQL = """
UPDATE jobs
SET status = ?, finishedAt = ?, error = COALESCE(error, ?)
WHERE status IN (?, ?)
"""


class JobRepository:
    """Thread-safe job repository usable in-memory or backed by SQLite.

    The repository only translates domain jobs to storage rows and back. Job
    lifecycle rules such as interrupted-job recovery belong to `JobService`.
    """

    def __init__(self, dbPath: Path | None = None) -> None:
        self._jobs: dict[str, Job] = {}
        self._lock = RLock()
        self._db: SQLiteStorage | None = None
        self._dbPath: Path | None = None
        if dbPath is not None:
            self._dbPath = dbPath.resolve()
            self._db = SQLiteStorage(self._dbPath)
            self._db.executeScript(JOBS_SCHEMA)

    @property
    def isPersistent(self) -> bool:
        """Whether this repository stores jobs in SQLite."""
        return self._db is not None

    @property
    def dbPath(self) -> Path | None:
        """Resolved database path used by this repository, if persistent."""
        return self._dbPath

    def save(self, job: Job) -> None:
        """Insert or update a job."""
        with self._lock:
            self._jobs[job.id] = job
            if self._db is None:
                return
            self._db.execute(
                UPSERT_JOB_SQL,
                (
                    job.id,
                    job.jobType.value,
                    job.status.value,
                    json.dumps(job.config, ensure_ascii=False, default=str),
                    job.userId,
                    job.createdAt.isoformat(),
                    job.startedAt.isoformat() if job.startedAt else None,
                    job.finishedAt.isoformat() if job.finishedAt else None,
                    json.dumps(job.progress, ensure_ascii=False, default=str),
                    job.error,
                    job.resumeFrom,
                    (
                        json.dumps(job.result, ensure_ascii=False, default=str)
                        if job.result is not None
                        else None
                    ),
                ),
            )

    def findById(self, jobId: str) -> Job | None:
        """Return a job by identifier, or None when unknown."""
        with self._lock:
            cached = self._jobs.get(jobId)
            if cached is not None:
                return cached
            if self._db is None:
                return None
            row = self._db.fetchOne("SELECT * FROM jobs WHERE id = ?", (jobId,))
            if row is None:
                return None
            job = self._rowToJob(row)
            self._jobs[job.id] = job
            return job

    def listAll(
        self,
        userId: str | None = None,
        limit: int = 50,
        jobType: JobType | None = None,
    ) -> list[Job]:
        """Return the most recent jobs, optionally scoped to one user/type."""
        if limit <= 0:
            return []
        with self._lock:
            if self._db is None:
                jobs = [
                    job
                    for job in self._jobs.values()
                    if (userId is None or job.userId == userId)
                    and (jobType is None or job.jobType is jobType)
                ]
                jobs.sort(key=lambda job: job.createdAt, reverse=True)
                return jobs[:limit]
            clauses: list[str] = []
            params: list[Any] = []
            if userId is not None:
                clauses.append("userId = ?")
                params.append(userId)
            if jobType is not None:
                clauses.append("jobType = ?")
                params.append(jobType.value)
            where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
            rows = self._db.fetchAll(
                f"SELECT * FROM jobs{where} ORDER BY createdAt DESC LIMIT ?",
                (*params, limit),
            )
            jobs = []
            for row in rows:
                cached = self._jobs.get(row["id"])
                if cached is None:
                    cached = self._rowToJob(row)
                    self._jobs[cached.id] = cached
                jobs.append(cached)
            return jobs

    def failActiveJobs(self, finishedAt: datetime, errorMessage: str) -> int:
        """Mark persisted pending/running jobs as failed and return the count."""
        if self._db is None:
            return 0
        cursor = self._db.execute(
            FAIL_ACTIVE_JOBS_SQL,
            (
                JobStatus.FAILED.value,
                finishedAt.isoformat(),
                errorMessage,
                JobStatus.PENDING.value,
                JobStatus.RUNNING.value,
            ),
        )
        return max(cursor.rowcount, 0)

    @staticmethod
    def _parseDatetime(value: str | None) -> datetime | None:
        if not value:
            return None
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=UTC)
        return parsed

    @classmethod
    def _rowToJob(cls, row: Any) -> Job:
        createdAt = cls._parseDatetime(row["createdAt"]) or datetime.now(UTC)
        resultRaw = row["result"]
        return Job(
            id=row["id"],
            jobType=JobType(row["jobType"]),
            status=JobStatus(row["status"]),
            config=json.loads(row["config"]) if row["config"] else {},
            userId=row["userId"],
            createdAt=createdAt,
            startedAt=cls._parseDatetime(row["startedAt"]),
            finishedAt=cls._parseDatetime(row["finishedAt"]),
            progress=json.loads(row["progress"]) if row["progress"] else {},
            error=row["error"],
            resumeFrom=row["resumeFrom"],
            result=json.loads(resultRaw) if resultRaw else None,
        )
