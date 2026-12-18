# tests/unit/test_shared/test_job.py
"""Tests for the shared job model, repository and lifecycle service."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from apps.modules.shared.models.jobModel import Job, JobStatus, JobType
from apps.modules.shared.repositories.jobRepository import JobRepository
from apps.modules.shared.services import jobService as jobServiceModule
from apps.modules.shared.services.jobService import ORPHAN_ERROR_MESSAGE, JobService


class TestInMemoryJobRepository:
    """Default behaviour is unchanged for ephemeral repositories."""

    def test_keeps_object_identity(self) -> None:
        repository = JobRepository()
        job = Job.create(JobType.TRAINING, {"modelName": "demo"}, "user-1")

        repository.save(job)

        assert repository.findById(job.id) is job
        assert repository.listAll("user-1") == [job]
        assert repository.listAll("user-2") == []
        assert repository.listAll(jobType=JobType.DATA_PIPELINE) == []

    def test_filters_by_job_type(self) -> None:
        repository = JobRepository()
        training = Job.create(JobType.TRAINING, {}, "user-1")
        pipeline = Job.create(JobType.DATA_PIPELINE, {}, "user-1")
        repository.save(training)
        repository.save(pipeline)

        assert repository.listAll(jobType=JobType.TRAINING) == [training]
        assert repository.listAll(jobType=JobType.DATA_PIPELINE) == [pipeline]


class TestPersistentJobRepository:
    """SQLite persistence keeps jobs across repository instances."""

    def test_round_trips_jobs_across_instances(self, tmp_path: Path) -> None:
        dbPath = tmp_path / "jobs.sqlite"
        repository = JobRepository(dbPath)
        startedAt = datetime(2026, 1, 2, tzinfo=UTC)
        finishedAt = datetime(2026, 1, 2, 1, tzinfo=UTC)
        job = Job.create(
            JobType.TRAINING, {"modelName": "demo", "nested": {"lr": 1e-4}}, "dev-user"
        )
        job.status = JobStatus.COMPLETED
        job.startedAt = startedAt
        job.finishedAt = finishedAt
        job.progress = {"step": 4, "maxSteps": 4, "loss": 1.25}
        job.result = {"steps": 4, "checkpointDir": str(tmp_path / "run")}

        repository.save(job)
        reopened = JobRepository(dbPath)
        restored = reopened.findById(job.id)

        assert restored is not None
        assert restored.toDict() == job.toDict()
        assert reopened.listAll("dev-user") == [restored]
        assert reopened.listAll("other-user") == []

    def test_save_updates_an_existing_job(self, tmp_path: Path) -> None:
        dbPath = tmp_path / "jobs.sqlite"
        repository = JobRepository(dbPath)
        job = Job.create(JobType.TRAINING, {}, "dev-user")
        repository.save(job)

        job.status = JobStatus.RUNNING
        job.progress = {"step": 1}
        repository.save(job)

        restored = JobRepository(dbPath).findById(job.id)
        assert restored is not None
        assert restored.status is JobStatus.RUNNING
        assert restored.progress == {"step": 1}

    def test_list_all_orders_newest_first_and_limits(self, tmp_path: Path) -> None:
        repository = JobRepository(tmp_path / "jobs.sqlite")
        first = Job.create(JobType.TRAINING, {}, "dev-user")
        first.createdAt = datetime(2026, 1, 1, tzinfo=UTC)
        second = Job.create(JobType.TRAINING, {}, "dev-user")
        second.createdAt = datetime(2026, 1, 2, tzinfo=UTC)
        repository.save(first)
        repository.save(second)

        assert [job.id for job in repository.listAll(limit=1)] == [second.id]
        assert repository.listAll(limit=0) == []

    def test_restart_marks_pending_and_running_jobs_failed(self, tmp_path: Path) -> None:
        dbPath = tmp_path / "jobs.sqlite"
        repository = JobRepository(dbPath)
        pending = Job.create(JobType.TRAINING, {}, "dev-user")
        running = Job.create(JobType.TRAINING, {}, "dev-user")
        running.status = JobStatus.RUNNING
        completed = Job.create(JobType.TRAINING, {}, "dev-user")
        completed.status = JobStatus.COMPLETED
        for job in (pending, running, completed):
            repository.save(job)

        resolved = dbPath.resolve()
        jobServiceModule._ORPHAN_CHECK_DONE.discard(resolved)
        try:
            restarted = JobRepository(dbPath)
            recovered = JobService(restarted).recoverInterruptedJobs()
        finally:
            jobServiceModule._ORPHAN_CHECK_DONE.discard(resolved)

        assert recovered == 2
        restoredPending = restarted.findById(pending.id)
        restoredRunning = restarted.findById(running.id)
        restoredCompleted = restarted.findById(completed.id)
        assert restoredPending is not None
        assert restoredPending.status is JobStatus.FAILED
        assert restoredPending.error == ORPHAN_ERROR_MESSAGE
        assert restoredPending.finishedAt is not None
        assert restoredRunning is not None
        assert restoredRunning.status is JobStatus.FAILED
        assert restoredCompleted is not None
        assert restoredCompleted.status is JobStatus.COMPLETED

    def test_same_process_service_does_not_fail_live_jobs(self, tmp_path: Path) -> None:
        dbPath = tmp_path / "jobs.sqlite"
        resolved = dbPath.resolve()
        jobServiceModule._ORPHAN_CHECK_DONE.discard(resolved)
        try:
            repository = JobRepository(dbPath)
            assert JobService(repository).recoverInterruptedJobs() == 0
            running = Job.create(JobType.TRAINING, {}, "dev-user")
            running.status = JobStatus.RUNNING
            repository.save(running)

            sameProcess = JobService(JobRepository(dbPath))
            assert sameProcess.recoverInterruptedJobs() == 0

            restored = sameProcess.findById(running.id)
            assert restored is not None
            assert restored.status is JobStatus.RUNNING
        finally:
            jobServiceModule._ORPHAN_CHECK_DONE.discard(resolved)


class TestJobService:
    """The service owns creation and lifecycle rules above the repository."""

    def test_create_job_persists_a_pending_job(self, tmp_path: Path) -> None:
        repository = JobRepository(tmp_path / "jobs.sqlite")
        service = JobService(repository)

        job = service.createJob(JobType.TRAINING, {"modelName": "demo"}, "user-1")

        assert job.status is JobStatus.PENDING
        assert service.findById(job.id) is job
        assert repository.findById(job.id) is job

    def test_memory_service_has_nothing_to_recover(self) -> None:
        service = JobService(JobRepository())

        assert service.isPersistent is False
        assert service.recoverInterruptedJobs() == 0
