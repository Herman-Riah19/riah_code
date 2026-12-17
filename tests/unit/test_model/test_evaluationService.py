"""End-to-end tests for the evaluation service on tiny CPU checkpoints."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import torch
from fakes import FakeTokenizerRepository, cpuModelFactory
from tinyModel import tinyModelConfig
from tinyShards import writeTinyShard

from apps.modules.model.ml.modelRunner import ModelRunner
from apps.modules.model.models.evaluationModel import (
    EvaluationRequest,
    PromptSuiteRequest,
)
from apps.modules.model.models.modelConfig import ModelConfig
from apps.modules.model.models.trainingModel import Checkpoint, TrainingConfig
from apps.modules.model.repositories.checkpointRepository import CheckpointRepository
from apps.modules.model.services.evaluationService import EvaluationService
from apps.modules.shared.kernel.exceptions import (
    ResourceNotFoundError,
    ValidationError,
)
from apps.modules.shared.kernel.job import Job, JobRepository, JobStatus, JobType


def createCheckpoint(
    tmp_path: Path,
    repository: CheckpointRepository,
    *,
    config: ModelConfig | None = None,
    valShards: list[Path] | None = None,
    metadata: dict[str, Any] | None = None,
    zeroWeights: bool = False,
    trainingMode: str = "pretrain",
    withTrainingConfig: bool = True,
) -> Checkpoint:
    """Persist a tiny checkpoint with a training config."""
    resolvedConfig = config or tinyModelConfig()
    runner = ModelRunner(resolvedConfig, device=torch.device("cpu"))
    if zeroWeights:
        for parameter in runner.model.parameters():
            parameter.data.zero_()
    path = tmp_path / "runs" / "ckpt-1.pt"
    runner.saveCheckpoint(path, step=2)
    trainingConfig = (
        TrainingConfig(
            modelConfig=resolvedConfig,
            trainShards=valShards or [],
            valShards=valShards or [],
            trainingMode=trainingMode,  # type: ignore[arg-type]
            seqLen=8,
            batchSize=2,
        )
        if withTrainingConfig
        else None
    )
    checkpoint = Checkpoint(
        id="ckpt-1",
        path=path,
        step=2,
        epoch=0,
        loss=1.0,
        valLoss=0.9,
        modelConfig=resolvedConfig,
        trainingConfig=trainingConfig,
        createdAt=datetime.now(UTC),
        isBest=True,
        modelName="tiny",
        metadata=metadata or {},
    )
    return repository.save(checkpoint)


@pytest.fixture
def serviceEnv(tmp_path: Path) -> tuple[CheckpointRepository, EvaluationService, Path]:
    """Repository, evaluation service and a validation shard."""
    repository = CheckpointRepository(tmp_path / "checkpoints")
    shard = writeTinyShard(tmp_path / "shards", vocabSize=64)
    service = EvaluationService(
        checkpointRepo=repository,
        tokenizerRepo=FakeTokenizerRepository(),  # type: ignore[arg-type]
        evaluationsDir=tmp_path / "evaluations",
        modelFactory=cpuModelFactory,
        device=torch.device("cpu"),
    )
    return repository, service, shard


class TestEvaluateCheckpointService:
    """Quantitative validation evaluation and persistence."""

    def test_evaluates_loss_perplexity_and_persists_report(
        self,
        serviceEnv: tuple[CheckpointRepository, EvaluationService, Path],
        tmp_path: Path,
    ) -> None:
        repository, service, shard = serviceEnv
        createCheckpoint(tmp_path, repository, valShards=[shard])

        report = service.evaluateCheckpoint(
            EvaluationRequest(evalSteps=50, batchSize=4),
        )

        assert report.checkpointId == "ckpt-1"
        assert report.evalLoss is not None and math.isfinite(report.evalLoss)
        assert report.perplexity == pytest.approx(math.exp(report.evalLoss))
        assert report.tokensEvaluated > 0
        assert report.evalSteps > 0
        assert report.batchSize == 4
        assert report.promptResults == []
        stored = service.getEvaluation(report.evaluationId)
        assert stored.evalLoss == pytest.approx(report.evalLoss)
        assert stored.perplexity == pytest.approx(report.perplexity)

    def test_stride_controls_evaluated_token_count(
        self,
        serviceEnv: tuple[CheckpointRepository, EvaluationService, Path],
        tmp_path: Path,
    ) -> None:
        repository, service, shard = serviceEnv
        createCheckpoint(tmp_path, repository, valShards=[shard])

        noOverlap = service.evaluateCheckpoint(
            EvaluationRequest(evalSteps=50, batchSize=4, stride=8)
        )
        overlap = service.evaluateCheckpoint(EvaluationRequest(evalSteps=50, batchSize=4, stride=4))

        assert overlap.tokensEvaluated == 2 * noOverlap.tokensEvaluated
        assert overlap.evalSteps == 2 * noOverlap.evalSteps
        assert noOverlap.tokensEvaluated == 24 * 8

    def test_rejects_stride_above_seq_len(
        self,
        serviceEnv: tuple[CheckpointRepository, EvaluationService, Path],
        tmp_path: Path,
    ) -> None:
        repository, service, shard = serviceEnv
        createCheckpoint(tmp_path, repository, valShards=[shard])

        with pytest.raises(ValidationError) as error:
            service.evaluateCheckpoint(EvaluationRequest(stride=9))

        assert "stride" in error.value.message

    def test_rejects_checkpoint_without_training_config(
        self,
        serviceEnv: tuple[CheckpointRepository, EvaluationService, Path],
        tmp_path: Path,
    ) -> None:
        repository, service, _ = serviceEnv
        createCheckpoint(tmp_path, repository, withTrainingConfig=False)

        with pytest.raises(ValidationError) as error:
            service.evaluateCheckpoint(EvaluationRequest())

        assert "Configuration" in error.value.message

    def test_rejects_checkpoint_without_val_shards(
        self,
        serviceEnv: tuple[CheckpointRepository, EvaluationService, Path],
        tmp_path: Path,
    ) -> None:
        repository, service, _ = serviceEnv
        createCheckpoint(tmp_path, repository, valShards=[])

        with pytest.raises(ValidationError) as error:
            service.evaluateCheckpoint(EvaluationRequest())

        assert "validation" in error.value.message.lower()

    def test_unknown_checkpoint_raises_not_found(
        self,
        serviceEnv: tuple[CheckpointRepository, EvaluationService, Path],
    ) -> None:
        _, service, _ = serviceEnv

        with pytest.raises(Exception) as error:
            service.evaluateCheckpoint(EvaluationRequest(checkpointId="missing"))

        assert "introuvable" in str(error.value).lower()


class TestPromptSuiteService:
    """Qualitative prompt suite with shared chat template and persistence."""

    def test_runs_prompt_suite_and_persists_report(
        self,
        serviceEnv: tuple[CheckpointRepository, EvaluationService, Path],
        tmp_path: Path,
    ) -> None:
        repository, service, _ = serviceEnv
        config = tinyModelConfig(eosTokenId=63)
        createCheckpoint(tmp_path, repository, config=config, zeroWeights=True)

        report = service.runPromptSuite(
            PromptSuiteRequest(
                checkpointId="ckpt-1",
                prompts=["Bonjour", "Salut"],
                maxTokens=3,
                temperature=0.0,
                topK=None,
                topP=1.0,
                repetitionPenalty=1.0,
            )
        )

        assert report.evalLoss is None
        assert report.perplexity is None
        assert report.tokensEvaluated == 0
        assert [result.prompt for result in report.promptResults] == ["Bonjour", "Salut"]
        assert all(result.generatedTokens == 3 for result in report.promptResults)
        assert all(result.finishReason == "maxTokens" for result in report.promptResults)
        stored = service.getEvaluation(report.evaluationId)
        assert [result.prompt for result in stored.promptResults] == ["Bonjour", "Salut"]

    def test_sft_prompt_suite_uses_chat_template(
        self,
        serviceEnv: tuple[CheckpointRepository, EvaluationService, Path],
        tmp_path: Path,
    ) -> None:
        repository, service, _ = serviceEnv
        config = tinyModelConfig(eosTokenId=63)
        createCheckpoint(
            tmp_path,
            repository,
            config=config,
            zeroWeights=True,
            trainingMode="sft",
        )

        report = service.runPromptSuite(
            PromptSuiteRequest(
                checkpointId="ckpt-1",
                prompts=["Salut"],
                maxTokens=2,
                temperature=0.0,
                topK=None,
                topP=1.0,
                repetitionPenalty=1.0,
            )
        )

        assert report.promptResults[0].prompt == "Salut"
        assert report.promptResults[0].generatedTokens == 2


class TestEvaluationHistoryAndOwnership:
    """Job history listing and ownership enforcement."""

    def test_job_evaluation_enforces_ownership_and_lists_history(
        self,
        tmp_path: Path,
    ) -> None:
        repository = CheckpointRepository(tmp_path / "checkpoints")
        shard = writeTinyShard(tmp_path / "shards", vocabSize=64)
        jobRepo = JobRepository()
        job = Job(
            id="job-1",
            jobType=JobType.TRAINING,
            status=JobStatus.COMPLETED,
            config={"trainingConfig": {"modelName": "tiny"}},
            userId="user-1",
            createdAt=datetime.now(UTC),
        )
        jobRepo.save(job)
        createCheckpoint(tmp_path, repository, valShards=[shard], metadata={"runId": "job-1"})
        service = EvaluationService(
            checkpointRepo=repository,
            tokenizerRepo=FakeTokenizerRepository(),  # type: ignore[arg-type]
            evaluationsDir=tmp_path / "evaluations",
            jobRepo=jobRepo,
            modelFactory=cpuModelFactory,
            device=torch.device("cpu"),
        )

        report = service.evaluateCheckpoint(
            EvaluationRequest(evalSteps=2, batchSize=2),
            jobId="job-1",
            userId="user-1",
        )

        assert report.jobId == "job-1"
        assert report.checkpointId == "ckpt-1"
        history = service.listJobEvaluations("job-1", "user-1")
        assert [entry.evaluationId for entry in history] == [report.evaluationId]

        with pytest.raises(ResourceNotFoundError):
            service.evaluateCheckpoint(
                EvaluationRequest(),
                jobId="job-1",
                userId="other-user",
            )

        with pytest.raises(ResourceNotFoundError):
            service.listJobEvaluations("job-1", "other-user")

    def test_get_rejects_traversal_evaluation_id(
        self,
        serviceEnv: tuple[CheckpointRepository, EvaluationService, Path],
    ) -> None:
        _, service, _ = serviceEnv

        with pytest.raises(ValidationError):
            service.getEvaluation("../escape")

    def test_get_unknown_evaluation_returns_not_found(
        self,
        serviceEnv: tuple[CheckpointRepository, EvaluationService, Path],
    ) -> None:
        _, service, _ = serviceEnv

        with pytest.raises(ResourceNotFoundError):
            service.getEvaluation("eval-missing")
