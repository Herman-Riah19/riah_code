# apps/modules/shared/kernel/job.py
"""Compatibility façade for historical shared job imports.

New code imports the model from `models.jobModel`, persistence from
`repositories.jobRepository` and lifecycle rules from `services.jobService`.
"""

from __future__ import annotations

from ..models.jobModel import Job, JobStatus, JobType
from ..repositories.jobRepository import JobRepository
from ..services.jobService import ORPHAN_ERROR_MESSAGE, JobService

__all__ = [
    "Job",
    "JobService",
    "JobStatus",
    "JobType",
    "JobRepository",
    "ORPHAN_ERROR_MESSAGE",
]
