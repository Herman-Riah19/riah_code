# apps/modules/corpus/services/corpusService.py
"""Corpus service - job lifecycle around the pipeline orchestrator."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ...shared.kernel.exceptions import ResourceNotFoundError, ValidationError
from ...shared.kernel.workerPool import WorkerPool
from ...shared.models.jobModel import Job, JobStatus, JobType
from ...shared.repositories.jobRepository import JobRepository
from ...shared.services.jobService import JobService
from ..models.corpusModel import (
    CorpusStats,
    PipelineConfig,
    PipelineResult,
    WebsiteSourceConfig,
)
from ..pipelines.orchestratorPipeline import PipelineOrchestrator
from ..repositories.corpusRepository import CorpusRepository


class CorpusService:
    """Expose corpus use cases to the HTTP layer."""

    def __init__(
        self,
        orchestrator: PipelineOrchestrator,
        corpusRepo: CorpusRepository,
        jobRepo: JobRepository,
        workerPool: WorkerPool,
        orchestratorFactory: Callable[[PipelineConfig], PipelineOrchestrator] | None = None,
        corpusDir: Path | None = None,
        tokenizerDir: Path | None = None,
    ) -> None:
        self._orchestrator = orchestrator
        self._corpusRepo = corpusRepo
        self._jobService = JobService(jobRepo)
        self._workerPool = workerPool
        self._orchestratorFactory = orchestratorFactory
        self._corpusDir = corpusDir
        self._tokenizerDir = tokenizerDir

    def startPipeline(self, config: PipelineConfig, userId: str) -> str:
        """Create a pending job, queue it and return its identifier."""
        config = self._normalizePaths(config)
        job = self._jobService.createJob(
            jobType=JobType.DATA_PIPELINE,
            config=self._serializeConfig(config),
            userId=userId,
        )
        self._workerPool.submit(self._runPipeline, job.id)
        return job.id

    def resumePipeline(self, jobId: str) -> Job:
        """Requeue an existing job from its last checkpoint."""
        job = self._jobService.findById(jobId)
        if job is None or job.jobType is not JobType.DATA_PIPELINE:
            raise ResourceNotFoundError("Job introuvable", details={"jobId": jobId})
        job.status = JobStatus.PENDING
        job.error = None
        self._jobService.save(job)
        self._workerPool.submit(self._runPipeline, job.id)
        return job

    def getStats(self) -> CorpusStats:
        """Return aggregated corpus statistics."""
        return self._corpusRepo.getGlobalStats()

    def _runPipeline(self, jobId: str) -> None:
        job = self._jobService.findById(jobId)
        if job is None:
            return

        job.status = JobStatus.RUNNING
        job.startedAt = datetime.now(UTC)
        self._jobService.save(job)
        try:
            config = self._normalizePaths(self._configFromJob(job))
            orchestrator = (
                self._orchestratorFactory(config)
                if self._orchestratorFactory is not None
                else self._orchestrator
            )
            result = orchestrator.runFullPipeline(config)
            job.progress = self._resultToDict(result)
            job.status = JobStatus.COMPLETED
        except Exception as error:  # noqa: BLE001 - surface any failure to the job
            job.status = JobStatus.FAILED
            job.error = str(error)
        finally:
            job.finishedAt = datetime.now(UTC)
            self._jobService.save(job)

    @staticmethod
    def _serializeConfig(config: PipelineConfig) -> dict[str, Any]:
        return {
            "outputDir": str(config.outputDir),
            "shardSizeTokens": config.shardSizeTokens,
            "tokenizerPath": str(config.tokenizerPath),
            "numWorkers": config.numWorkers,
            "batchSize": config.batchSize,
            "resumeFromStep": config.resumeFromStep,
            "sources": list(config.sources),
            "languages": list(config.languages),
            "maxArticlesPerLang": config.maxArticlesPerLang,
            "websiteSources": [
                websiteSource.model_dump() for websiteSource in config.websiteSources
            ],
        }

    def _configFromJob(self, job: Job) -> PipelineConfig:
        config = job.config
        return PipelineConfig(
            outputDir=Path(config["outputDir"]),
            shardSizeTokens=int(config["shardSizeTokens"]),
            tokenizerPath=Path(config["tokenizerPath"]),
            numWorkers=int(config["numWorkers"]),
            batchSize=int(config["batchSize"]),
            resumeFromStep=config.get("resumeFromStep"),
            sources=list(config.get("sources", ["wikipedia"])),
            languages=list(config.get("languages") or ["fr"]),
            maxArticlesPerLang=int(config.get("maxArticlesPerLang") or 1000),
            websiteSources=[
                WebsiteSourceConfig.model_validate(websiteSource)
                for websiteSource in config.get("websiteSources", [])
            ],
        )

    def _normalizePaths(self, config: PipelineConfig) -> PipelineConfig:
        if self._corpusDir is None or self._tokenizerDir is None:
            return config
        return replace(
            config,
            outputDir=self._resolvePathWithin(
                config.outputDir,
                self._corpusDir,
                Path("data/corpus"),
                self._corpusDir,
                "outputDir",
            ),
            tokenizerPath=self._resolvePathWithin(
                config.tokenizerPath,
                self._tokenizerDir,
                Path("data/tokenizer/tokenizer.json"),
                self._tokenizerDir / "tokenizer.json",
                "tokenizerPath",
            ),
        )

    @staticmethod
    def _resolvePathWithin(
        candidate: Path,
        root: Path,
        defaultValue: Path,
        defaultTarget: Path,
        fieldName: str,
    ) -> Path:
        resolvedRoot = root.resolve()
        if candidate == defaultValue:
            resolvedPath = defaultTarget.resolve()
        elif candidate.is_absolute():
            resolvedPath = candidate.resolve()
        else:
            resolvedPath = (resolvedRoot / candidate).resolve()
        if not resolvedPath.is_relative_to(resolvedRoot):
            raise ValidationError(
                f"Le chemin {fieldName} doit rester dans son repertoire autorise",
                details={"path": str(candidate), "root": str(resolvedRoot)},
            )
        return resolvedPath

    @staticmethod
    def _resultToDict(result: PipelineResult) -> dict[str, Any]:
        return {
            "documentsScraped": result.documentsScraped,
            "documentsCleaned": result.documentsCleaned,
            "documentsFiltered": result.documentsFiltered,
            "documentsDeduplicated": result.documentsDeduplicated,
            "documentsExported": result.documentsExported,
            "shardsWritten": result.shardsWritten,
            "totalTokens": result.totalTokens,
            "scrapeErrors": result.scrapeErrors,
        }
