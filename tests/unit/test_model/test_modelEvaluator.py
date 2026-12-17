"""Tests for loss/perplexity evaluation, prompt suite and checkpoint ranking."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import torch
from torch import nn
from torch.nn import functional as F
from tinyModel import tinyGenerationOptions, tinyModelConfig

from apps.modules.model.ml.modelRunner import ModelRunner
from apps.modules.model.ml.loss import IGNORE_INDEX
from apps.modules.model.models.trainingModel import Checkpoint
from apps.modules.model.tools.modelEvaluator import (
    calcLoss,
    compareCheckpoints,
    runPromptSuite,
)
from fakes import FakeTokenizer


class FixedLogitsModel(nn.Module):
    """Return a fixed logits table so the expected loss is known exactly."""

    def __init__(self) -> None:
        super().__init__()
        self.bias = nn.Parameter(torch.tensor([0.0, 1.0, 2.0, 3.0]))
        self.seenBatches = 0

    def forward(self, inputIds: torch.Tensor) -> torch.Tensor:
        batchSize, seqLen = inputIds.shape
        return self.bias.view(1, 1, -1).expand(batchSize, seqLen, -1).clone()


def _batch(inputIds: list[list[int]], labels: list[list[int]]) -> dict[str, torch.Tensor]:
    return {
        "input_ids": torch.tensor(inputIds, dtype=torch.long),
        "labels": torch.tensor(labels, dtype=torch.long),
    }


class TestCalcLoss:
    """Token-weighted cross-entropy and perplexity."""

    def test_exact_token_loss_and_perplexity(self) -> None:
        model = FixedLogitsModel()
        batches = [
            _batch([[0, 1, 2]], [[0, IGNORE_INDEX, 2]]),
            _batch([[0, 1]], [[1, 3]]),
        ]
        expectedTokens = 4
        expectedLoss = (
            F.cross_entropy(torch.tensor([[0.0, 1.0, 2.0, 3.0]]), torch.tensor([0]))
            + F.cross_entropy(torch.tensor([[0.0, 1.0, 2.0, 3.0]]), torch.tensor([2]))
            + F.cross_entropy(torch.tensor([[0.0, 1.0, 2.0, 3.0]]), torch.tensor([1]))
            + F.cross_entropy(torch.tensor([[0.0, 1.0, 2.0, 3.0]]), torch.tensor([3]))
        ).item() / expectedTokens

        metrics = calcLoss(model, batches, torch.device("cpu"))

        assert math.isfinite(metrics.evalLoss)
        assert metrics.evalLoss == pytest.approx(expectedLoss, rel=1e-5)
        assert metrics.perplexity == pytest.approx(math.exp(expectedLoss), rel=1e-5)
        assert metrics.tokensEvaluated == expectedTokens
        assert metrics.batches == 2

    def test_max_batches_limits_evaluation(self) -> None:
        model = FixedLogitsModel()
        batches = [
            _batch([[0, 1]], [[0, 1]]),
            _batch([[0, 1]], [[0, 1]]),
        ]

        metrics = calcLoss(model, batches, torch.device("cpu"), maxBatches=1)

        assert metrics.tokensEvaluated == 2
        assert metrics.batches == 1

    def test_restores_training_mode_and_skips_ignored_batches(self) -> None:
        model = FixedLogitsModel()
        model.train()
        batches = [
            _batch([[0, 1]], [[IGNORE_INDEX, IGNORE_INDEX]]),
            _batch([[0, 1]], [[0, 1]]),
        ]

        metrics = calcLoss(model, batches, torch.device("cpu"))

        assert model.training is True
        assert metrics.tokensEvaluated == 2

    def test_empty_labels_raise(self) -> None:
        model = FixedLogitsModel()

        try:
            calcLoss(
                model,
                [_batch([[0]], [[IGNORE_INDEX]])],
                torch.device("cpu"),
            )
        except ValueError as error:
            assert "Aucun token evalue" in str(error)
        else:  # pragma: no cover - defensive
            raise AssertionError("calcLoss should reject empty labels")


class TestRunPromptSuite:
    """Prompt-suite generation and finish reasons."""

    def test_returns_one_result_per_prompt(self) -> None:
        config = tinyModelConfig(eosTokenId=63)
        runner = ModelRunner(config, device=torch.device("cpu"))
        for parameter in runner.model.parameters():
            parameter.data.zero_()
        tokenizer = FakeTokenizer()

        results = runPromptSuite(
            runner,
            tokenizer,
            ["Bonjour", "Salut"],
            tinyGenerationOptions(maxTokens=3),
        )

        assert [result.prompt for result in results] == ["Bonjour", "Salut"]
        assert all(result.finishReason == "maxTokens" for result in results)
        assert all(result.generatedTokens == 3 for result in results)

    def test_detects_eos_finish_reason(self) -> None:
        config = tinyModelConfig(eosTokenId=0)
        runner = ModelRunner(config, device=torch.device("cpu"))
        for parameter in runner.model.parameters():
            parameter.data.zero_()
        tokenizer = FakeTokenizer()
        tokenizer.eosTokenId = 0  # type: ignore[misc]
        runner.setTokenizer(tokenizer)

        results = runPromptSuite(
            runner,
            tokenizer,
            ["Bonjour"],
            tinyGenerationOptions(maxTokens=3),
        )

        assert results[0].finishReason == "eos"
        assert results[0].generatedTokens == 1

    def test_sft_prompts_use_shared_chat_template(self) -> None:
        config = tinyModelConfig(eosTokenId=63)
        runner = ModelRunner(config, device=torch.device("cpu"))
        for parameter in runner.model.parameters():
            parameter.data.zero_()
        tokenizer = FakeTokenizer()

        results = runPromptSuite(
            runner,
            tokenizer,
            ["Salut"],
            tinyGenerationOptions(maxTokens=1),
            trainingMode="sft",
        )

        assert results[0].prompt == "Salut"


class TestCompareCheckpoints:
    """Checkpoint ranking by validation loss."""

    def test_ranks_known_val_losses_and_handles_missing(self) -> None:
        def buildCheckpoint(checkpointId: str, valLoss: float | None) -> Checkpoint:
            return Checkpoint(
                id=checkpointId,
                path=Path("unused.pt"),
                step=1,
                epoch=0,
                loss=1.0,
                valLoss=valLoss,
                modelConfig=tinyModelConfig(),
                createdAt=datetime.now(UTC),
            )

        comparisons = compareCheckpoints(
            [
                buildCheckpoint("unknown", None),
                buildCheckpoint("high", 1.0),
                buildCheckpoint("low", 0.2),
            ]
        )

        assert [entry["checkpointId"] for entry in comparisons] == ["low", "high", "unknown"]
        assert comparisons[0]["rank"] == 1
        assert comparisons[0]["perplexity"] == pytest.approx(math.exp(0.2))
        assert comparisons[2]["perplexity"] is None

    def test_does_not_mutate_input_list(self) -> None:
        checkpoints = [
            Checkpoint(
                id=checkpointId,
                path=Path("unused.pt"),
                step=1,
                epoch=0,
                loss=1.0,
                valLoss=valLoss,
                modelConfig=tinyModelConfig(),
                createdAt=datetime.now(UTC),
            )
            for checkpointId, valLoss in [("a", 2.0), ("b", 1.0)]
        ]
        snapshot: list[Any] = list(checkpoints)

        compareCheckpoints(checkpoints)

        assert checkpoints == snapshot
