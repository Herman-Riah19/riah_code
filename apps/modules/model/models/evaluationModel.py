"""Evaluation and model-export request/report models."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from .generationModel import GenerationOptions

FinishReason = Literal["eos", "maxTokens", "stop"]


@dataclass(frozen=True)
class PromptResult:
    """Answer produced for one prompt of an evaluation suite."""

    prompt: str
    completion: str
    finishReason: FinishReason
    generatedTokens: int

    def toDict(self) -> dict[str, Any]:
        """Serialize to camelCase primitives."""
        return {
            "prompt": self.prompt,
            "completion": self.completion,
            "finishReason": self.finishReason,
            "generatedTokens": self.generatedTokens,
        }


@dataclass(frozen=True)
class EvaluationReport:
    """Quantitative (loss/perplexity) and qualitative evaluation result."""

    evaluationId: str
    checkpointId: str
    evalLoss: float | None
    perplexity: float | None
    tokensEvaluated: int
    durationSeconds: float
    evalSteps: int
    batchSize: int
    stride: int | None = None
    jobId: str | None = None
    modelName: str | None = None
    promptResults: list[PromptResult] = field(default_factory=list)
    createdAt: datetime = field(default_factory=lambda: datetime.now(UTC))

    def toDict(self) -> dict[str, Any]:
        """Serialize to camelCase primitives."""
        return {
            "evaluationId": self.evaluationId,
            "checkpointId": self.checkpointId,
            "jobId": self.jobId,
            "modelName": self.modelName,
            "evalLoss": self.evalLoss,
            "perplexity": self.perplexity,
            "tokensEvaluated": self.tokensEvaluated,
            "durationSeconds": self.durationSeconds,
            "evalSteps": self.evalSteps,
            "batchSize": self.batchSize,
            "stride": self.stride,
            "promptResults": [result.toDict() for result in self.promptResults],
            "createdAt": self.createdAt.isoformat(),
        }

    @classmethod
    def fromDict(cls, payload: dict[str, Any]) -> EvaluationReport:
        """Rebuild a persisted evaluation report."""
        createdAt = datetime.fromisoformat(str(payload["createdAt"]))
        if createdAt.tzinfo is None:
            createdAt = createdAt.replace(tzinfo=UTC)
        promptResults = [
            PromptResult(
                prompt=str(entry["prompt"]),
                completion=str(entry["completion"]),
                finishReason=entry.get("finishReason", "maxTokens"),
                generatedTokens=int(entry.get("generatedTokens", 0)),
            )
            for entry in payload.get("promptResults", [])
        ]
        rawPerplexity = payload.get("perplexity")
        return cls(
            evaluationId=str(payload["evaluationId"]),
            checkpointId=str(payload["checkpointId"]),
            jobId=payload.get("jobId"),
            modelName=payload.get("modelName"),
            evalLoss=(float(payload["evalLoss"]) if payload.get("evalLoss") is not None else None),
            perplexity=float(rawPerplexity) if rawPerplexity is not None else None,
            tokensEvaluated=int(payload.get("tokensEvaluated", 0)),
            durationSeconds=float(payload.get("durationSeconds", 0.0)),
            evalSteps=int(payload.get("evalSteps", 0)),
            batchSize=int(payload.get("batchSize", 1)),
            stride=int(payload["stride"]) if payload.get("stride") is not None else None,
            promptResults=promptResults,
            createdAt=createdAt,
        )


class EvaluationRequest(BaseModel):
    """HTTP payload to evaluate loss/perplexity of one checkpoint."""

    checkpointId: str | None = Field(default=None, max_length=200)
    evalSteps: int = Field(default=50, ge=1, le=100_000)
    batchSize: int = Field(default=8, ge=1, le=4096)
    stride: int | None = Field(default=None, ge=1, le=8192)


class EvaluateJobRequest(EvaluationRequest):
    """Payload for the job evaluation route.

    Supplying ``prompt`` keeps the historical qualitative generation behaviour;
    omitting it runs the quantitative loss/perplexity evaluation.
    """

    prompt: str | None = Field(default=None, min_length=1, max_length=100_000)
    maxTokens: int = Field(default=128, ge=1, le=4096)
    temperature: float = Field(default=0.7, ge=0.0, le=5.0)
    topK: int | None = Field(default=50, ge=0, le=100_000)
    topP: float = Field(default=0.9, gt=0.0, le=1.0)
    repetitionPenalty: float = Field(default=1.1, gt=0.0, le=10.0)
    stopSequences: list[str] = Field(default_factory=list, max_length=16)
    seed: int | None = None

    def toOptions(self) -> GenerationOptions:
        """Convert the generation fields into generation options."""
        return GenerationOptions(
            maxTokens=self.maxTokens,
            temperature=self.temperature,
            topK=self.topK,
            topP=self.topP,
            repetitionPenalty=self.repetitionPenalty,
            stopSequences=list(self.stopSequences),
            seed=self.seed,
        )


class PromptSuiteRequest(BaseModel):
    """HTTP payload to run a benchmark prompt suite on a checkpoint."""

    checkpointId: str | None = Field(default=None, max_length=200)
    prompts: list[str] = Field(min_length=1, max_length=50)
    maxTokens: int = Field(default=128, ge=1, le=4096)
    temperature: float = Field(default=0.7, ge=0.0, le=5.0)
    topK: int | None = Field(default=50, ge=0, le=100_000)
    topP: float = Field(default=0.9, gt=0.0, le=1.0)
    repetitionPenalty: float = Field(default=1.1, gt=0.0, le=10.0)
    stopSequences: list[str] = Field(default_factory=list, max_length=16)
    seed: int | None = None

    @field_validator("prompts")
    @classmethod
    def _validatePrompts(cls, value: list[str]) -> list[str]:
        """Reject empty prompts early."""
        cleaned: list[str] = []
        for prompt in value:
            if not prompt or not prompt.strip():
                raise ValueError("les prompts ne peuvent pas etre vides")
            cleaned.append(prompt)
        return cleaned

    def toOptions(self) -> GenerationOptions:
        """Convert the request into generation options."""
        return GenerationOptions(
            maxTokens=self.maxTokens,
            temperature=self.temperature,
            topK=self.topK,
            topP=self.topP,
            repetitionPenalty=self.repetitionPenalty,
            stopSequences=list(self.stopSequences),
            seed=self.seed,
        )


class ModelExportRequest(BaseModel):
    """HTTP payload to export a checkpoint to the Hugging Face format."""

    checkpointId: str = Field(min_length=1, max_length=200)
    outputName: str | None = Field(default=None, max_length=120)
    maxTokens: int = Field(default=256, ge=1, le=4096)
    temperature: float = Field(default=0.7, ge=0.0, le=5.0)
    topK: int | None = Field(default=50, ge=0, le=100_000)
    topP: float = Field(default=0.9, gt=0.0, le=1.0)
    repetitionPenalty: float = Field(default=1.1, gt=0.0, le=10.0)

    @field_validator("outputName")
    @classmethod
    def _validateOutputName(cls, value: str | None) -> str | None:
        """Restrict export folder names to a safe slug."""
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned or any(character in cleaned for character in '/\\:*?"<>|'):
            raise ValueError("outputName contient des caracteres interdits")
        return cleaned

    def toGenerationOptions(self) -> GenerationOptions:
        """Build the generation config written next to the export."""
        return GenerationOptions(
            maxTokens=self.maxTokens,
            temperature=self.temperature,
            topK=self.topK,
            topP=self.topP,
            repetitionPenalty=self.repetitionPenalty,
        )


class ModelImportRequest(BaseModel):
    """HTTP payload to import pretrained Hugging Face weights."""

    modelName: str = Field(default="gpt2", min_length=1, max_length=120)
    checkpointId: str | None = Field(
        default=None,
        min_length=1,
        max_length=120,
        pattern=r"^[A-Za-z0-9._-]+$",
    )

    @field_validator("modelName")
    @classmethod
    def _validateModelName(cls, value: str) -> str:
        """Allow local folder names or Hub ids, never traversal segments."""
        cleaned = value.strip()
        if not cleaned or ".." in cleaned or "\\" in cleaned:
            raise ValueError("modelName invalide")
        return cleaned


__all__ = [
    "EvaluateJobRequest",
    "EvaluationReport",
    "EvaluationRequest",
    "FinishReason",
    "ModelExportRequest",
    "ModelImportRequest",
    "PromptResult",
    "PromptSuiteRequest",
]
