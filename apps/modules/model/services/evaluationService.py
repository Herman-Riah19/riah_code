"""Evaluation service - loss/perplexity, prompt suites and history."""

from __future__ import annotations

import json
import re
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

import torch
from torch.utils.data import DataLoader

from apps.modules.shared.kernel.exceptions import (
    CheckpointNotFoundError,
    NoModelAvailableError,
    ResourceNotFoundError,
    TokenizerNotFoundError,
    ValidationError,
)
from apps.modules.shared.kernel.job import JobRepository, JobType
from apps.modules.tokenizer.models.tokenizerModel import BPETokenizer
from apps.modules.tokenizer.repositories.tokenizerRepository import TokenizerRepository

from ..ml.modelRunner import ModelRunner
from ..models.evaluationModel import (
    EvaluationReport,
    EvaluationRequest,
    PromptSuiteRequest,
)
from ..models.modelConfig import ModelConfig
from ..models.trainingModel import Checkpoint
from ..repositories.checkpointRepository import CheckpointRepository
from ..tools.modelEvaluator import calcLoss, runPromptSuite
from ..tools.shardedDataset import ShardedTokenDataset
from ..tools.sftChatDataset import SftChatDataset
from .gpuExecutionCoordinator import GPUExecutionCoordinator

ModelFactory = Callable[[ModelConfig], ModelRunner]
EVALUATION_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]+$")


class EvaluationService:
    """Orchestrate validation-loss evaluation, prompt suites and report storage."""

    def __init__(
        self,
        checkpointRepo: CheckpointRepository,
        tokenizerRepo: TokenizerRepository,
        evaluationsDir: Path,
        jobRepo: JobRepository | None = None,
        modelFactory: ModelFactory | None = None,
        device: torch.device | None = None,
        gpuCoordinator: GPUExecutionCoordinator | None = None,
    ) -> None:
        self._checkpointRepo = checkpointRepo
        self._tokenizerRepo = tokenizerRepo
        self._evaluationsDir = evaluationsDir
        self._evaluationsDir.mkdir(parents=True, exist_ok=True)
        self._jobRepo = jobRepo
        self._device = device
        self._modelFactory = modelFactory or self._defaultFactory
        self._gpuCoordinator = gpuCoordinator

    # ------------------------------------------------------------ public API

    def evaluateCheckpoint(
        self,
        request: EvaluationRequest,
        jobId: str | None = None,
        userId: str | None = None,
    ) -> EvaluationReport:
        """Compute validation loss/perplexity of a checkpoint and persist it."""
        checkpoint = self._resolveTargetCheckpoint(
            request.checkpointId,
            jobId=jobId,
            userId=userId,
        )
        trainingConfig = checkpoint.trainingConfig
        if trainingConfig is None:
            raise ValidationError(
                "Configuration d'entrainement introuvable pour ce checkpoint",
                details={"checkpointId": checkpoint.id},
            )

        tokenizer = self._loadTokenizer()
        seqLen = min(trainingConfig.seqLen, checkpoint.modelConfig.maxSeqLen)
        if trainingConfig.trainingMode == "sft":
            if trainingConfig.sftDatasetPath is None or not trainingConfig.sftDatasetPath.is_file():
                raise ValidationError(
                    "Dataset SFT de validation introuvable pour ce checkpoint",
                    details={"checkpointId": checkpoint.id},
                )
            dataset: Any = SftChatDataset(
                trainingConfig.sftDatasetPath,
                tokenizer,
                seqLen=seqLen,
                split="val",
                valRatio=trainingConfig.valRatio,
                shuffle=False,
                seed=trainingConfig.seed,
                vocabSize=checkpoint.modelConfig.vocabSize,
            )
            if len(dataset) == 0:
                raise ValidationError(
                    "Aucun exemple SFT de validation disponible",
                    details={"checkpointId": checkpoint.id},
                )
        else:
            valShards = trainingConfig.valShards
            if not valShards:
                raise ValidationError(
                    "Aucun shard de validation disponible pour ce checkpoint",
                    details={"checkpointId": checkpoint.id},
                )
            stride = request.stride if request.stride is not None else seqLen
            if stride > seqLen:
                raise ValidationError(
                    "stride doit etre inferieur ou egal a seqLen",
                    details={"stride": stride, "seqLen": seqLen},
                )
            dataset = ShardedTokenDataset(
                valShards,
                seqLen=seqLen,
                stride=stride,
                shuffle=False,
                vocabSize=checkpoint.modelConfig.vocabSize,
            )
            if len(dataset) == 0:
                raise ValidationError(
                    "Aucune fenetre de validation disponible",
                    details={"checkpointId": checkpoint.id},
                )

        loader = DataLoader(
            dataset,
            batch_size=request.batchSize,
            num_workers=0,
            pin_memory=False,
        )
        runner = self._loadRunner(checkpoint)
        autocastDtype = (
            runner.dtype
            if runner.device.type == "cuda" and runner.dtype is not torch.float32
            else None
        )
        try:
            metrics = calcLoss(
                runner.model,
                loader,
                runner.device,
                maxBatches=request.evalSteps,
                autocastDtype=autocastDtype,
            )
        except ValueError as error:
            raise ValidationError(str(error), details={"checkpointId": checkpoint.id}) from error

        report = EvaluationReport(
            evaluationId=self._newEvaluationId(),
            checkpointId=checkpoint.id,
            evalLoss=metrics.evalLoss,
            perplexity=metrics.perplexity,
            tokensEvaluated=metrics.tokensEvaluated,
            durationSeconds=metrics.durationSeconds,
            evalSteps=metrics.batches,
            batchSize=request.batchSize,
            stride=request.stride,
            jobId=jobId,
            modelName=checkpoint.modelName,
            promptResults=[],
        )
        self._persist(report)
        return report

    def runPromptSuite(
        self,
        request: PromptSuiteRequest,
        jobId: str | None = None,
        userId: str | None = None,
    ) -> EvaluationReport:
        """Generate an answer for every prompt of a benchmark suite."""
        checkpoint = self._resolveTargetCheckpoint(
            request.checkpointId,
            jobId=jobId,
            userId=userId,
        )
        tokenizer = self._loadTokenizer()
        options = request.toOptions()
        trainingMode = (
            checkpoint.trainingConfig.trainingMode
            if checkpoint.trainingConfig is not None
            else None
        )
        if self._gpuCoordinator is not None:
            with self._gpuCoordinator.inference():
                runner = self._loadRunner(checkpoint)
                results = runPromptSuite(
                    runner,
                    tokenizer,
                    request.prompts,
                    options,
                    trainingMode=trainingMode,
                )
        else:
            runner = self._loadRunner(checkpoint)
            results = runPromptSuite(
                runner,
                tokenizer,
                request.prompts,
                options,
                trainingMode=trainingMode,
            )

        report = EvaluationReport(
            evaluationId=self._newEvaluationId(),
            checkpointId=checkpoint.id,
            evalLoss=None,
            perplexity=None,
            tokensEvaluated=0,
            durationSeconds=0.0,
            evalSteps=0,
            batchSize=1,
            jobId=jobId,
            modelName=checkpoint.modelName,
            promptResults=results,
        )
        self._persist(report)
        return report

    def listJobEvaluations(
        self,
        jobId: str,
        userId: str | None = None,
    ) -> list[EvaluationReport]:
        """Return persisted evaluations for a job, newest first."""
        if userId is not None:
            self._requireJobOwnership(jobId, userId)
        reports: list[EvaluationReport] = []
        for path in sorted(self._evaluationsDir.glob("*.json")):
            try:
                report = self._readReport(path)
            except (OSError, ValueError, KeyError):
                continue
            if report.jobId == jobId:
                reports.append(report)
        reports.sort(key=lambda report: report.createdAt, reverse=True)
        return reports

    def getEvaluation(self, evaluationId: str) -> EvaluationReport:
        """Return one persisted evaluation report by id."""
        path = self._reportPath(evaluationId)
        if not path.is_file():
            raise ResourceNotFoundError(
                "Evaluation introuvable",
                details={"evaluationId": evaluationId},
            )
        try:
            return self._readReport(path)
        except (OSError, ValueError, KeyError) as error:
            raise ValidationError(
                "Rapport d'evaluation invalide",
                details={"evaluationId": evaluationId},
            ) from error

    # ------------------------------------------------------------- internals

    def _defaultFactory(self, config: ModelConfig) -> ModelRunner:
        """Build a runner on the configured device (CPU when unspecified)."""
        return ModelRunner(config, device=self._device)

    def _resolveTargetCheckpoint(
        self,
        checkpointId: str | None,
        *,
        jobId: str | None,
        userId: str | None,
    ) -> Checkpoint:
        """Resolve the checkpoint to evaluate, enforcing job ownership."""
        if jobId is not None:
            job = self._requireJobOwnership(jobId, userId)
            config = job.config.get("trainingConfig")
            modelName = config.get("modelName") if isinstance(config, dict) else None
            if isinstance(modelName, str) and modelName:
                total = self._checkpointRepo.count(modelName=modelName)
                candidates = self._checkpointRepo.listAll(limit=total, modelName=modelName)
            else:
                total = self._checkpointRepo.count()
                candidates = self._checkpointRepo.listAll(limit=total)
            jobCheckpoints = [
                checkpoint for checkpoint in candidates if checkpoint.metadata.get("runId") == jobId
            ]
            if not jobCheckpoints:
                raise ValidationError("Aucun checkpoint trouve pour ce job")
            if checkpointId:
                matched = next(
                    (checkpoint for checkpoint in jobCheckpoints if checkpoint.id == checkpointId),
                    None,
                )
                if matched is None:
                    raise CheckpointNotFoundError(
                        "Checkpoint introuvable pour ce job",
                        details={"checkpointId": checkpointId, "jobId": jobId},
                    )
                return matched
            return next(
                (checkpoint for checkpoint in jobCheckpoints if checkpoint.isBest),
                jobCheckpoints[0],
            )

        if checkpointId:
            checkpoint = self._checkpointRepo.findById(checkpointId)
            if checkpoint is None:
                raise CheckpointNotFoundError(
                    "Checkpoint introuvable",
                    details={"checkpointId": checkpointId},
                )
            return checkpoint

        checkpoint = self._checkpointRepo.findBest() or self._checkpointRepo.findLatest()
        if checkpoint is None:
            raise NoModelAvailableError("Aucun checkpoint disponible")
        return checkpoint

    def _requireJobOwnership(self, jobId: str, userId: str | None) -> Any:
        """Return the training job when it belongs to the user."""
        if self._jobRepo is None or userId is None:
            raise ResourceNotFoundError("Job introuvable", details={"jobId": jobId})
        job = self._jobRepo.findById(jobId)
        if job is None or job.userId != userId or job.jobType is not JobType.TRAINING:
            raise ResourceNotFoundError("Job introuvable", details={"jobId": jobId})
        return job

    def _loadTokenizer(self) -> BPETokenizer:
        """Load the project tokenizer or raise an explicit domain error."""
        try:
            tokenizer, _ = self._tokenizerRepo.load()
        except TokenizerNotFoundError:
            raise TokenizerNotFoundError(
                "Tokenizer introuvable: entrainez d'abord un tokenizer",
                details={"path": str(self._tokenizerRepo.tokenizerPath)},
            ) from None
        return tokenizer

    def _loadRunner(self, checkpoint: Checkpoint) -> ModelRunner:
        """Instantiate the model runner and load the checkpoint weights."""
        runner = self._modelFactory(checkpoint.modelConfig)
        runner.loadCheckpoint(checkpoint)
        return runner

    @staticmethod
    def _newEvaluationId() -> str:
        """Generate a filesystem-safe evaluation identifier."""
        return f"eval-{uuid.uuid4().hex[:16]}"

    def _reportPath(self, evaluationId: str) -> Path:
        """Validate an evaluation id and resolve its JSON file safely."""
        if not evaluationId or not EVALUATION_ID_PATTERN.match(evaluationId):
            raise ValidationError(
                "Identifiant d'evaluation invalide",
                details={"evaluationId": evaluationId},
            )
        baseDir = self._evaluationsDir.resolve()
        candidate = (baseDir / f"{evaluationId}.json").resolve()
        if not candidate.is_relative_to(baseDir):
            raise ValidationError(
                "Identifiant d'evaluation invalide",
                details={"evaluationId": evaluationId},
            )
        return candidate

    def _persist(self, report: EvaluationReport) -> None:
        """Atomically write a report as indented JSON."""
        path = self._reportPath(report.evaluationId)
        temporaryPath = path.with_suffix(".json.tmp")
        payload = report.toDict()
        temporaryPath.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        temporaryPath.replace(path)

    @staticmethod
    def _readReport(path: Path) -> EvaluationReport:
        """Parse a persisted report file."""
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("Evaluation report must be a JSON object")
        return EvaluationReport.fromDict(payload)


__all__ = ["EvaluationService", "ModelFactory"]
