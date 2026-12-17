"""Pure evaluation helpers: validation loss, perplexity and prompt suites."""

from __future__ import annotations

import math
import time
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import torch
from torch.nn import functional as F

from apps.modules.shared.chatTemplate import formatEvaluationPrompt

from ..ml.loss import IGNORE_INDEX
from ..models.evaluationModel import FinishReason, PromptResult
from ..models.generationModel import GenerationOptions
from ..models.trainingModel import Checkpoint

if TYPE_CHECKING:  # pragma: no cover - typing only
    from apps.modules.tokenizer.models.tokenizerModel import BPETokenizer

    from ..ml.modelRunner import ModelRunner

MAX_PERPLEXITY_EXPONENT = 700.0


@dataclass(frozen=True)
class LossMetrics:
    """Aggregated validation metrics over a token dataset."""

    evalLoss: float
    perplexity: float
    tokensEvaluated: int
    durationSeconds: float
    batches: int = 0

    def toDict(self) -> dict[str, Any]:
        """Serialize to camelCase primitives."""
        return {
            "evalLoss": self.evalLoss,
            "perplexity": self.perplexity,
            "tokensEvaluated": self.tokensEvaluated,
            "durationSeconds": self.durationSeconds,
            "evalSteps": self.batches,
        }


def calcLoss(
    model: torch.nn.Module,
    dataLoader: Iterable[dict[str, torch.Tensor]],
    device: torch.device,
    maxBatches: int | None = None,
    autocastDtype: torch.dtype | None = None,
) -> LossMetrics:
    """Average token cross-entropy in eval mode without gradient tracking."""
    startedAt = time.perf_counter()
    wasTraining = model.training
    model.eval()
    totalLoss = 0.0
    totalTokens = 0
    batches = 0
    useAutocast = device.type == "cuda" and autocastDtype is not None

    try:
        with torch.no_grad():
            for batch in dataLoader:
                if maxBatches is not None and batches >= maxBatches:
                    break
                batches += 1
                inputIds = batch["input_ids"].to(device, non_blocking=True)
                labels = batch["labels"].to(device, non_blocking=True)
                targets = labels.reshape(-1)
                validTokens = int((targets != IGNORE_INDEX).sum().item())
                if validTokens == 0:
                    continue
                if useAutocast:
                    assert autocastDtype is not None
                    with torch.autocast(device_type="cuda", dtype=autocastDtype):
                        logits = _forwardLogits(model, inputIds)
                else:
                    logits = _forwardLogits(model, inputIds)
                tokenLoss = F.cross_entropy(
                    logits.float().reshape(-1, logits.size(-1)),
                    targets,
                    ignore_index=IGNORE_INDEX,
                    reduction="sum",
                )
                totalLoss += float(tokenLoss.item())
                totalTokens += validTokens
    finally:
        model.train(wasTraining)

    if totalTokens == 0:
        raise ValueError("Aucun token evalue: dataset de validation vide ou sans label")

    evalLoss = totalLoss / totalTokens
    perplexity = math.exp(min(evalLoss, MAX_PERPLEXITY_EXPONENT))
    return LossMetrics(
        evalLoss=evalLoss,
        perplexity=perplexity,
        tokensEvaluated=totalTokens,
        durationSeconds=time.perf_counter() - startedAt,
        batches=batches,
    )


def _forwardLogits(model: torch.nn.Module, inputIds: torch.Tensor) -> torch.Tensor:
    """Run the model forward pass and return logits, handling compiled models."""
    output = model(inputIds)
    logits = output[0] if isinstance(output, tuple) else output
    return logits  # type: ignore[no-any-return]


def runPromptSuite(
    modelRunner: ModelRunner,
    tokenizer: BPETokenizer | Any,
    prompts: Sequence[str],
    options: GenerationOptions,
    trainingMode: str | None = None,
) -> list[PromptResult]:
    """Generate one deterministic answer per prompt of an evaluation suite."""
    modelRunner.setTokenizer(tokenizer)
    stopTokenIds = _stopTokenIds(tokenizer, options.stopSequences)
    eosTokenId = int(modelRunner.config.eosTokenId)
    results: list[PromptResult] = []
    for rawPrompt in prompts:
        formattedPrompt = formatEvaluationPrompt(rawPrompt, trainingMode)
        promptIds = _encodePrompt(
            tokenizer,
            formattedPrompt,
            modelRunner.config.maxSeqLen,
            options.maxTokens,
        )
        inputIds = torch.tensor([promptIds], dtype=torch.long)
        generated = list(modelRunner.streamGenerate(inputIds, options))
        completion = tokenizer.decode(generated)
        if generated and generated[-1] == eosTokenId:
            finishReason: FinishReason = "eos"
        elif any(tokenId in stopTokenIds for tokenId in generated):
            finishReason = "stop"
        else:
            finishReason = "maxTokens"
        results.append(
            PromptResult(
                prompt=rawPrompt,
                completion=completion,
                finishReason=finishReason,
                generatedTokens=len(generated),
            )
        )
    return results


def compareCheckpoints(checkpoints: Sequence[Checkpoint]) -> list[dict[str, Any]]:
    """Rank checkpoints by validation loss, then known perplexity."""
    ranked = sorted(
        checkpoints,
        key=lambda checkpoint: (
            checkpoint.valLoss is None,
            checkpoint.valLoss if checkpoint.valLoss is not None else math.inf,
        ),
    )
    comparisons: list[dict[str, Any]] = []
    for rank, checkpoint in enumerate(ranked, start=1):
        valLoss = checkpoint.valLoss
        perplexity = (
            math.exp(min(valLoss, MAX_PERPLEXITY_EXPONENT))
            if valLoss is not None and valLoss >= 0
            else None
        )
        comparisons.append(
            {
                "rank": rank,
                "checkpointId": checkpoint.id,
                "modelName": checkpoint.modelName,
                "step": checkpoint.step,
                "valLoss": valLoss,
                "perplexity": perplexity,
                "isBest": checkpoint.isBest,
            }
        )
    return comparisons


def _stopTokenIds(
    tokenizer: Any,
    stopSequences: Sequence[str],
) -> set[int]:
    """Resolve every stop sequence to the token ids the sampler watches."""
    stopIds: set[int] = set()
    for sequence in stopSequences:
        ids = tokenizer.encode(sequence, addSpecialTokens=False)
        stopIds.update(int(tokenId) for tokenId in ids)
    return stopIds


def _encodePrompt(
    tokenizer: Any,
    prompt: str,
    maxSeqLen: int,
    maxNewTokens: int,
) -> list[int]:
    """Encode a prompt, keeping room for the generated answer."""
    tokenIds = list(tokenizer.encode(prompt, addSpecialTokens=False))
    if not tokenIds:
        raise ValueError("Le prompt ne contient aucun token")
    reserved = max(0, min(maxNewTokens, maxSeqLen // 2))
    budget = max(1, maxSeqLen - reserved)
    return tokenIds[-budget:]


__all__ = [
    "LossMetrics",
    "calcLoss",
    "compareCheckpoints",
    "runPromptSuite",
]
