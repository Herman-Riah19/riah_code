# apps/modules/model/services/trainingService.py
"""Training service - job lifecycle for training and resume runs."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from threading import RLock
from typing import TYPE_CHECKING, Any

from apps.modules.corpus.repositories.corpusRepository import CorpusRepository
from apps.modules.shared.kernel.exceptions import (
    CheckpointNotFoundError,
    InvalidJobStateError,
    ResourceNotFoundError,
    TokenizerNotFoundError,
    ValidationError,
)
from apps.modules.shared.models.jobModel import Job, JobStatus, JobType
from apps.modules.shared.repositories.jobRepository import JobRepository
from apps.modules.shared.services.jobService import JobService
from apps.modules.shared.kernel.workerPool import WorkerPool
from apps.modules.tokenizer.repositories.tokenizerRepository import TokenizerRepository

from ..ml.modelRunner import ModelRunner
from ..models.modelConfig import MODEL_PRESETS, ModelConfig
from ..models.trainingModel import Checkpoint, TrainingConfig, TrainingResult
from ..pipelines.trainingPipeline import TrainingLoop
from ..repositories.checkpointRepository import CheckpointRepository, TRAINING_LOG_FILE_NAME
from ..tools.shardSplitter import ShardSplitter
from .gpuExecutionCoordinator import GPUExecutionCoordinator

if TYPE_CHECKING:  # pragma: no cover - typing only
    from apps.modules.tokenizer.models.tokenizerModel import BPETokenizer

ModelFactory = Callable[[ModelConfig], ModelRunner]
ProgressHandler = Callable[[dict[str, Any]], None]

LEGACY_USER_ID = "dev-user"


class TrainingService:
    """Expose training use cases to the HTTP layer and to the CLI."""

    def __init__(
        self,
        modelFactory: ModelFactory,
        tokenizerRepo: TokenizerRepository,
        checkpointRepo: CheckpointRepository,
        corpusRepo: CorpusRepository,
        jobRepo: JobRepository,
        workerPool: WorkerPool,
        gpuCoordinator: GPUExecutionCoordinator,
        defaultCheckpointDir: Path | None = None,
    ) -> None:
        self._modelFactory = modelFactory
        self._tokenizerRepo = tokenizerRepo
        self._checkpointRepo = checkpointRepo
        self._corpusRepo = corpusRepo
        self._jobService = JobService(jobRepo)
        self._workerPool = workerPool
        self._gpuCoordinator = gpuCoordinator
        self._defaultCheckpointDir = defaultCheckpointDir
        self._loops: dict[str, TrainingLoop] = {}
        self._lock = RLock()

    # ----------------------------------------------------------------- public

    def startTraining(self, config: TrainingConfig, userId: str) -> Job:
        """Create, queue and return a new training job."""
        resolvedConfig = self._prepareTrainingConfig(config)
        job = Job.create(jobType=JobType.TRAINING, config={}, userId=userId)
        runConfig = replace(
            resolvedConfig,
            checkpointDir=self._runDirectory(resolvedConfig, job.id),
        )
        job.config = self._serializeJobConfig(runConfig, job.id)
        self._jobService.save(job)
        self._workerPool.submit(self._runTraining, job.id, runConfig, None)
        return job

    def resumeTraining(
        self,
        checkpointId: str | None,
        config: TrainingConfig | None,
        userId: str,
        sourceJobId: str | None = None,
        fallbackCheckpointId: str | None = None,
    ) -> Job:
        """Create a job that resumes training from a checkpoint."""
        checkpoint = self._resolveCheckpoint(
            checkpointId,
            config,
            sourceJobId,
            fallbackCheckpointId,
        )
        resolvedConfig = config or checkpoint.trainingConfig
        if resolvedConfig is None:
            raise ValidationError(
                "Configuration d'entrainement absente du checkpoint",
                details={"checkpointId": checkpoint.id},
            )
        if resolvedConfig.seqLen > checkpoint.modelConfig.maxSeqLen:
            raise ValidationError(
                "seqLen depasse la fenetre de contexte du checkpoint",
                details={
                    "seqLen": resolvedConfig.seqLen,
                    "maxSeqLen": checkpoint.modelConfig.maxSeqLen,
                    "checkpointId": checkpoint.id,
                },
            )
        resolvedConfig = self._prepareTrainingConfig(resolvedConfig)

        # The checkpoint weights define the architecture: the model must be
        # rebuilt with the saved model config, not the current tokenizer config.
        runConfig = replace(
            resolvedConfig,
            modelConfig=checkpoint.modelConfig,
            checkpointDir=checkpoint.path.parent,
        )
        job = Job.create(jobType=JobType.TRAINING, config={}, userId=userId)
        job.resumeFrom = checkpoint.id
        job.config = self._serializeJobConfig(runConfig, job.id)
        job.config["resumeFrom"] = checkpoint.id
        self._jobService.save(job)
        self._workerPool.submit(self._runTraining, job.id, runConfig, checkpoint.id)
        return job

    def cancelTraining(self, jobId: str, userId: str) -> Job:
        """Request cancellation of a pending or running training job."""
        job = self.getJob(jobId, userId)
        with self._lock:
            loop = self._loops.get(jobId)

        if loop is not None:
            loop.cancel()
            job.progress = {**job.progress, "cancelRequested": True}
        elif job.status is JobStatus.PENDING:
            job.status = JobStatus.CANCELLED
            job.progress = {**job.progress, "cancelRequested": True}
            job.finishedAt = datetime.now(UTC)
        else:
            raise InvalidJobStateError(
                "Ce job ne peut plus etre annule",
                details={"jobId": jobId, "status": job.status.value},
            )

        self._jobService.save(job)
        return job

    def getJob(self, jobId: str, userId: str) -> Job:
        """Return one job owned by the user, or raise when unknown."""
        job = self._jobService.findById(jobId)
        if job is None or job.userId != userId or job.jobType is not JobType.TRAINING:
            raise ResourceNotFoundError("Job introuvable", details={"jobId": jobId})
        return job

    def listJobs(self, userId: str, limit: int = 50) -> list[Job]:
        """Return the most recent training jobs of one user."""
        return self._jobService.listAll(userId=userId, limit=limit, jobType=JobType.TRAINING)

    def listCheckpoints(
        self,
        limit: int = 50,
        offset: int = 0,
        modelName: str | None = None,
    ) -> list[Checkpoint]:
        """Return indexed checkpoints, newest first."""
        return self._checkpointRepo.listAll(
            limit=limit,
            offset=offset,
            modelName=modelName,
        )

    def listJobCheckpoints(self, jobId: str, userId: str) -> list[Checkpoint]:
        """Return all indexed checkpoints belonging to one owned training job."""
        job = self.getJob(jobId, userId)
        config = job.config.get("trainingConfig")
        modelName = config.get("modelName") if isinstance(config, dict) else None
        count = self._checkpointRepo.count(modelName=modelName)
        checkpoints = self._checkpointRepo.listAll(
            limit=count,
            modelName=modelName,
        )
        return [
            checkpoint for checkpoint in checkpoints if checkpoint.metadata.get("runId") == jobId
        ]

    def getTrainingHistory(self, jobId: str, userId: str) -> list[dict[str, Any]]:
        """Read the JSONL training history for an owned training job."""
        job = self.getJob(jobId, userId)
        config = job.config.get("trainingConfig")
        primaryDir: Path | None = None
        if isinstance(config, dict):
            checkpointDir = config.get("checkpointDir")
            if isinstance(checkpointDir, str) and checkpointDir:
                primaryDir = Path(checkpointDir)
                history = self._checkpointRepo.readTrainingHistory(primaryDir, jobId)
                if history:
                    return history
        fallbackDir = self._resolveRunDirectory(jobId)
        if fallbackDir is None:
            return []
        if primaryDir is not None and primaryDir.resolve() == fallbackDir.resolve():
            return []
        return self._checkpointRepo.readTrainingHistory(fallbackDir, jobId)

    def backfillHistoricalJobs(self, userId: str = LEGACY_USER_ID) -> int:
        """Register completed jobs for runs recorded on disk without a job row.

        Jobs used to live in memory only, so runs from before the persistent
        registry are invisible in the dashboard even though their JSONL logs
        and checkpoints are still present. This scans the checkpoint directory
        once at startup and reconstructs a completed job per historical run.
        Returns the number of restored jobs.
        """
        baseDir = Path(self._defaultCheckpointDir or self._checkpointRepo.baseDir)
        if not baseDir.is_dir():
            return 0
        checkpointsByRun = self._checkpointsByRun()
        restored = 0
        for runDir in sorted(baseDir.iterdir()):
            if not runDir.is_dir():
                continue
            runId = runDir.name
            if self._jobService.findById(runId) is not None:
                continue
            logFile = runDir / TRAINING_LOG_FILE_NAME
            checkpoints = checkpointsByRun.get(runId, [])
            if not logFile.is_file() and not checkpoints:
                continue
            history = (
                self._checkpointRepo.readTrainingHistory(runDir, runId) if logFile.is_file() else []
            )
            if not history and not checkpoints:
                continue
            self._jobService.save(
                self._buildHistoricalJob(runDir, runId, userId, history, checkpoints)
            )
            restored += 1
        return restored

    def getCheckpoint(self, checkpointId: str) -> Checkpoint:
        """Return one checkpoint or raise `CheckpointNotFoundError`."""
        checkpoint = self._checkpointRepo.findById(checkpointId)
        if checkpoint is None:
            raise CheckpointNotFoundError(
                "Checkpoint introuvable",
                details={"checkpointId": checkpointId},
            )
        return checkpoint

    @staticmethod
    def listPresets() -> dict[str, ModelConfig]:
        """Return the built-in architecture presets."""
        return dict(MODEL_PRESETS)

    # --------------------------------------------------------------- internals

    def _checkpointsByRun(self) -> dict[str, list[Checkpoint]]:
        """Group indexed checkpoints by the run id stored in their metadata."""
        total = self._checkpointRepo.count()
        if total <= 0:
            return {}
        grouped: dict[str, list[Checkpoint]] = {}
        for checkpoint in self._checkpointRepo.listAll(limit=total):
            runId = checkpoint.metadata.get("runId")
            if isinstance(runId, str) and runId:
                grouped.setdefault(runId, []).append(checkpoint)
        return grouped

    def _resolveRunDirectory(self, jobId: str) -> Path | None:
        """Return the on-disk run directory for a job id, when it exists."""
        if not jobId or Path(jobId).name != jobId:
            return None
        baseDir = self._defaultCheckpointDir or self._checkpointRepo.baseDir
        candidate = Path(baseDir) / jobId
        return candidate if candidate.is_dir() else None

    @staticmethod
    def _buildHistoricalJob(
        runDir: Path,
        runId: str,
        userId: str,
        history: list[dict[str, Any]],
        checkpoints: list[Checkpoint],
    ) -> Job:
        """Reconstruct a completed job from a run's log and checkpoints."""
        ordered = sorted(checkpoints, key=lambda checkpoint: checkpoint.step)
        latest = ordered[-1] if ordered else None
        latestConfig = next(
            (ckpt.trainingConfig for ckpt in reversed(ordered) if ckpt.trainingConfig is not None),
            None,
        )
        storedModelName = next(
            (ckpt.modelName for ckpt in reversed(ordered) if ckpt.modelName),
            None,
        )
        modelName = storedModelName or (
            latestConfig.modelName if latestConfig is not None else "default"
        )

        lastTrain = next(
            (entry for entry in reversed(history) if "step" in entry or "train/loss" in entry),
            history[-1] if history else {},
        )
        valEntry = next(
            (entry for entry in reversed(history) if entry.get("val/valLoss") is not None),
            None,
        )

        rawStep = lastTrain.get("step")
        if isinstance(rawStep, (int, float)):
            step = int(rawStep)
        else:
            step = latest.step if latest is not None else 0
        rawEpoch = lastTrain.get("epoch")
        epoch = int(rawEpoch) if isinstance(rawEpoch, (int, float)) else 0

        rawLoss = next(
            (
                entry["train/loss"]
                for entry in reversed(history)
                if isinstance(entry.get("train/loss"), (int, float))
            ),
            None,
        )
        loss: float | None
        if isinstance(rawLoss, (int, float)):
            loss = float(rawLoss)
        elif latest is not None:
            loss = float(latest.loss)
        else:
            loss = None

        valCandidates = [float(ckpt.valLoss) for ckpt in ordered if ckpt.valLoss is not None]
        rawValLoss = valEntry.get("val/valLoss") if valEntry is not None else None
        if isinstance(rawValLoss, (int, float)):
            valCandidates.append(float(rawValLoss))
        bestValLoss = next(
            (float(ckpt.valLoss) for ckpt in ordered if ckpt.isBest and ckpt.valLoss is not None),
            None,
        ) or (min(valCandidates) if valCandidates else 0.0)

        rawTokens = lastTrain.get("tokensSeen")
        tokensSeen = int(rawTokens) if isinstance(rawTokens, (int, float)) else 0
        rawLearningRate = lastTrain.get("learningRate")
        learningRate = float(rawLearningRate) if isinstance(rawLearningRate, (int, float)) else 0.0
        rawTokensPerSecond = lastTrain.get("tokensPerSecond")
        tokensPerSecond = (
            float(rawTokensPerSecond) if isinstance(rawTokensPerSecond, (int, float)) else 0.0
        )

        if ordered:
            timestamps = [checkpoint.createdAt for checkpoint in ordered]
            createdAt = min(timestamps)
            finishedAt = max(timestamps)
        else:
            logFile = runDir / TRAINING_LOG_FILE_NAME
            createdAt = datetime.fromtimestamp(logFile.stat().st_mtime, tz=UTC)
            finishedAt = createdAt

        if latestConfig is not None:
            trainingConfigDict: dict[str, Any] = latestConfig.toDict()
            maxSteps = max(int(latestConfig.maxSteps), 1)
        else:
            trainingConfigDict = {
                "modelName": modelName,
                "checkpointDir": str(runDir),
            }
            if latest is not None:
                trainingConfigDict["modelConfig"] = latest.modelConfig.toDict()
            maxSteps = max(step, 1)
        trainingConfigDict["checkpointDir"] = str(runDir)

        progress: dict[str, Any] = {
            "step": step,
            "epoch": epoch,
            "maxSteps": maxSteps,
            "progress": min(1.0, step / maxSteps),
            "loss": loss,
            "perplexity": None,
            "bestValLoss": bestValLoss or None,
            "tokensSeen": tokensSeen,
            "tokensPerSecond": tokensPerSecond,
            "elapsedSeconds": 0.0,
            "etaSeconds": None,
            "learningRate": learningRate,
            "cancelled": False,
        }
        finalCheckpoint = str(latest.path) if latest is not None else ""
        result: dict[str, Any] = {
            "steps": step,
            "bestValLoss": bestValLoss,
            "tokensSeen": tokensSeen,
            "elapsedSeconds": 0.0,
            "finalLoss": loss,
            "checkpointDir": str(runDir),
            "finalCheckpoint": finalCheckpoint,
            "cancelled": False,
        }
        return Job(
            id=runId,
            jobType=JobType.TRAINING,
            status=JobStatus.COMPLETED,
            config={
                "trainingConfig": trainingConfigDict,
                "modelName": modelName,
                "runId": runId,
                "archived": True,
            },
            userId=userId,
            createdAt=createdAt,
            startedAt=createdAt,
            finishedAt=finishedAt,
            progress=progress,
            error=None,
            resumeFrom=None,
            result=result,
        )

    def _buildRunner(self, config: TrainingConfig) -> ModelRunner:
        """Build the runner, honouring `compileModel` on the model config."""
        modelConfig = config.modelConfig
        if config.compileModel and modelConfig.compileMode is None:
            modelConfig = replace(modelConfig, compileMode="default")
        return self._modelFactory(modelConfig)

    def _runTraining(
        self,
        jobId: str,
        config: TrainingConfig,
        resumeFrom: str | None,
    ) -> None:
        """Worker entry point: train, resume and record the outcome."""
        with self._gpuCoordinator.training():
            job = self._startJob(jobId)
            if job is None:
                return

            loop: TrainingLoop | None = None
            try:
                tokenizer = self._loadTokenizer()
                if resumeFrom is None:
                    config = self._matchTokenizerConfig(config, tokenizer)
                job.config.update(self._serializeJobConfig(config, jobId))
                self._jobService.save(job)

                runner = self._buildRunner(config)
                loop = TrainingLoop(
                    config=config,
                    modelRunner=runner,
                    tokenizer=tokenizer,
                    checkpointRepo=self._checkpointRepo,
                    runId=jobId,
                    progressCallback=self._buildProgressHandler(jobId),
                )
                if resumeFrom is not None:
                    loop.loadCheckpoint(self._checkpointRepo.requireById(resumeFrom))

                with self._lock:
                    self._loops[jobId] = loop

                result = loop.train()
                job.progress = loop.snapshot()
                job.status = JobStatus.CANCELLED if loop.cancelled else JobStatus.COMPLETED
                job.result = self._buildResult(result, config, loop.cancelled)
            except Exception as error:  # noqa: BLE001 - surface any failure to the job
                job.status = JobStatus.FAILED
                job.error = str(error)
            finally:
                with self._lock:
                    self._loops.pop(jobId, None)
                job.finishedAt = datetime.now(UTC)
                self._jobService.save(job)

    @staticmethod
    def _matchTokenizerConfig(
        config: TrainingConfig,
        tokenizer: BPETokenizer | None,
    ) -> TrainingConfig:
        """Ensure model embeddings cover the tokenizer and share its special IDs."""
        if tokenizer is None:
            return config

        modelConfig = replace(
            config.modelConfig,
            vocabSize=max(config.modelConfig.vocabSize, tokenizer.vocabSize),
            eosTokenId=tokenizer.eosTokenId,
            padTokenId=tokenizer.padTokenId,
        )
        return replace(config, modelConfig=modelConfig)

    @staticmethod
    def _buildResult(
        result: TrainingResult,
        config: TrainingConfig,
        cancelled: bool,
    ) -> dict[str, Any]:
        """Shape the final job result payload."""
        tag = "cancelled" if cancelled else "final"
        finalPath = Path(config.checkpointDir) / f"checkpoint_{tag}.pt"
        return {
            **result.toDict(),
            "checkpointDir": str(config.checkpointDir),
            "finalCheckpoint": str(finalPath),
            "cancelled": cancelled,
        }

    def _resolveCheckpoint(
        self,
        checkpointId: str | None,
        config: TrainingConfig | None,
        sourceJobId: str | None = None,
        fallbackCheckpointId: str | None = None,
    ) -> Checkpoint:
        """Resolve an explicit checkpoint, a job's own checkpoint, or a model latest."""
        if checkpointId:
            checkpoint = self._checkpointRepo.findById(checkpointId)
            if checkpoint is None:
                raise CheckpointNotFoundError(
                    "Checkpoint introuvable",
                    details={"checkpointId": checkpointId},
                )
            return checkpoint

        if sourceJobId is not None:
            runCheckpoint = self._checkpointRepo.findLatestByRun(sourceJobId)
            if runCheckpoint is not None:
                return runCheckpoint

        if fallbackCheckpointId:
            checkpoint = self._checkpointRepo.findById(fallbackCheckpointId)
            if checkpoint is None:
                raise CheckpointNotFoundError(
                    "Checkpoint introuvable",
                    details={"checkpointId": fallbackCheckpointId},
                )
            return checkpoint

        if sourceJobId is not None:
            raise CheckpointNotFoundError(
                "Aucun checkpoint disponible pour ce job",
                details={"jobId": sourceJobId},
            )

        modelName = config.modelName if config is not None else None
        checkpoint = self._checkpointRepo.findLatest(modelName=modelName)
        if checkpoint is None:
            raise CheckpointNotFoundError(
                "Aucun checkpoint disponible pour la reprise",
                details={"modelName": modelName},
            )
        return checkpoint

    def _buildProgressHandler(self, jobId: str) -> ProgressHandler:
        """Return a callback that mirrors loop snapshots into the job."""

        def handler(snapshot: dict[str, Any]) -> None:
            job = self._jobService.findById(jobId)
            if job is None:
                return
            job.progress = snapshot
            self._jobService.save(job)

        return handler

    def _prepareTrainingConfig(self, config: TrainingConfig) -> TrainingConfig:
        """Validate the data sources and derive a leak-free validation split."""
        if config.trainingMode == "sft":
            return self._prepareSftConfig(config)
        return self._preparePretrainConfig(config)

    def _prepareSftConfig(self, config: TrainingConfig) -> TrainingConfig:
        """Ensure SFT runs have a tokenizer and an existing chat dataset."""
        if not self._tokenizerRepo.exists():
            raise ValidationError(
                "Tokenizer requis pour l'entrainement SFT",
                details={"trainingMode": "sft"},
            )
        if config.sftDatasetPath is None:
            raise ValidationError(
                "Dataset SFT requis pour l'entrainement en mode sft",
                details={"trainingMode": "sft"},
            )
        datasetPath = Path(config.sftDatasetPath)
        if not datasetPath.is_file():
            raise ValidationError(
                "Dataset SFT introuvable",
                details={"path": str(datasetPath)},
            )
        return config

    def _preparePretrainConfig(self, config: TrainingConfig) -> TrainingConfig:
        """Fall back to corpus shards and derive train/val shards when needed."""
        resolved = self._ensureTrainShards(config)
        if resolved.valShards:
            self._ensureDisjointShards(resolved.trainShards, resolved.valShards)
            return resolved

        shardDir = self._corpusRepo.getShardDir()
        splitter = ShardSplitter(valRatio=resolved.valRatio, seed=resolved.seed)
        try:
            split = splitter.split(resolved.trainShards, shardDir)
        except FileNotFoundError as error:
            raise ValidationError(
                "Shard d'entrainement introuvable",
                details={"reason": str(error)},
            ) from error
        return replace(
            resolved,
            trainShards=split.trainShards or resolved.trainShards,
            valShards=split.valShards,
        )

    @staticmethod
    def _ensureDisjointShards(
        trainShards: list[Path],
        valShards: list[Path],
    ) -> None:
        """Reject train/validation shard lists that share a file."""
        trainSet = {path.resolve() for path in trainShards}
        overlap = sorted(str(path.resolve()) for path in valShards if path.resolve() in trainSet)
        if overlap:
            raise ValidationError(
                "Les shards train et validation se chevauchent",
                details={"overlap": overlap},
            )

    def _ensureTrainShards(self, config: TrainingConfig) -> TrainingConfig:
        """Fall back to the corpus shard directory when no shard is given."""
        if config.trainShards:
            return config

        shardDir = self._corpusRepo.getShardDir()
        shards = sorted(shardDir.glob("shard_*.bin"))
        if not shards:
            raise ValidationError(
                "Aucun shard d'entrainement disponible",
                details={"shardDir": str(shardDir)},
            )
        return replace(config, trainShards=shards)

    def _runDirectory(self, config: TrainingConfig, jobId: str) -> Path:
        """Give every run its own checkpoint directory."""
        baseDir = self._defaultCheckpointDir or config.checkpointDir
        return Path(baseDir) / jobId

    def _loadTokenizer(self) -> BPETokenizer | None:
        """Load the tokenizer when available; training does not require it."""
        try:
            tokenizer, _ = self._tokenizerRepo.load()
        except TokenizerNotFoundError:
            return None
        return tokenizer

    @staticmethod
    def _serializeJobConfig(config: TrainingConfig, runId: str) -> dict[str, Any]:
        """Store the resolved config in the job for later resume/UI calls."""
        return {
            "trainingConfig": config.toDict(),
            "modelName": config.modelName,
            "runId": runId,
        }

    def _startJob(self, jobId: str) -> Job | None:
        """Mark a job as running and persist the transition."""
        job = self._jobService.findById(jobId)
        if job is None or job.status is not JobStatus.PENDING:
            return None
        job.status = JobStatus.RUNNING
        job.startedAt = datetime.now(UTC)
        job.error = None
        self._jobService.save(job)
        return job


__all__ = ["ModelFactory", "TrainingService"]
