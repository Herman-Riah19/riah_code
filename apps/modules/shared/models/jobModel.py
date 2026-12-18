# apps/modules/shared/models/jobModel.py
"""Shared job domain model and lifecycle enumerations."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


class JobStatus(StrEnum):
    """Lifecycle states of a background job."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class JobType(StrEnum):
    """Kinds of long-running jobs handled by the platform."""

    DATA_PIPELINE = "data_pipeline"
    TOKENIZER_TRAINING = "tokenizer_training"
    CORPUS_ENCODING = "corpus_encoding"
    TRAINING = "training"
    INFERENCE = "inference"


@dataclass
class Job:
    """Mutable job tracked while a worker executes a pipeline."""

    id: str
    jobType: JobType
    status: JobStatus
    config: dict[str, Any]
    userId: str | None
    createdAt: datetime
    startedAt: datetime | None = None
    finishedAt: datetime | None = None
    progress: dict[str, Any] = field(default_factory=dict)
    error: str | None = None
    resumeFrom: str | None = None
    result: dict[str, Any] | None = None

    @classmethod
    def create(
        cls,
        jobType: JobType,
        config: dict[str, Any],
        userId: str | None,
    ) -> Job:
        """Create a pending job with a generated identifier."""
        return cls(
            id=str(uuid.uuid4()),
            jobType=jobType,
            status=JobStatus.PENDING,
            config=config,
            userId=userId,
            createdAt=datetime.now(UTC),
        )

    def toDict(self) -> dict[str, Any]:
        """Serialize the job for API responses."""
        return {
            "id": self.id,
            "jobType": self.jobType.value,
            "status": self.status.value,
            "config": self.config,
            "userId": self.userId,
            "createdAt": self.createdAt.isoformat(),
            "startedAt": self.startedAt.isoformat() if self.startedAt else None,
            "finishedAt": self.finishedAt.isoformat() if self.finishedAt else None,
            "progress": self.progress,
            "error": self.error,
            "resumeFrom": self.resumeFrom,
            "result": self.result,
        }
