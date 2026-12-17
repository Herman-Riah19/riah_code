"""Evaluation HTTP controller and lazy composition root."""

from __future__ import annotations

from typing import Any

from flask import Blueprint, jsonify

from apps.modules.shared.config import settings
from apps.modules.shared.decorators.auth import requireAuth
from apps.modules.shared.decorators.validation import validateInput
from apps.modules.shared.repositories.jobRepository import JobRepository
from apps.modules.tokenizer.repositories.tokenizerRepository import TokenizerRepository

from ..models.evaluationModel import PromptSuiteRequest
from ..repositories.checkpointRepository import CheckpointRepository
from ..services.evaluationService import EvaluationService
from ..services.gpuExecutionCoordinator import gpuExecutionCoordinator

evaluationBlueprint = Blueprint("evaluation", __name__, url_prefix="/api/training")


class EvaluationContainer:
    """Lazily build and reuse the evaluation dependencies."""

    _checkpointRepository: CheckpointRepository | None = None
    _tokenizerRepository: TokenizerRepository | None = None
    _jobRepository: JobRepository | None = None
    _service: EvaluationService | None = None

    @classmethod
    def getCheckpointRepository(cls) -> CheckpointRepository:
        if cls._checkpointRepository is None:
            cls._checkpointRepository = CheckpointRepository(settings.checkpointDir)
        return cls._checkpointRepository

    @classmethod
    def getTokenizerRepository(cls) -> TokenizerRepository:
        if cls._tokenizerRepository is None:
            cls._tokenizerRepository = TokenizerRepository(settings.tokenizerDir)
        return cls._tokenizerRepository

    @classmethod
    def getJobRepository(cls) -> JobRepository:
        if cls._jobRepository is None:
            cls._jobRepository = JobRepository(settings.dataDir / "jobs.sqlite")
        return cls._jobRepository

    @classmethod
    def getService(cls) -> EvaluationService:
        if cls._service is None:
            cls._service = EvaluationService(
                checkpointRepo=cls.getCheckpointRepository(),
                tokenizerRepo=cls.getTokenizerRepository(),
                evaluationsDir=settings.dataDir / "evaluations",
                jobRepo=cls.getJobRepository(),
                gpuCoordinator=gpuExecutionCoordinator,
            )
        return cls._service


@evaluationBlueprint.route("/evaluations/prompts", methods=["POST"])
@requireAuth
@validateInput(PromptSuiteRequest)
def runPromptSuiteEndpoint(validated: PromptSuiteRequest, user: Any) -> Any:
    """Run a benchmark prompt suite on one checkpoint."""
    del user
    report = EvaluationContainer.getService().runPromptSuite(validated)
    return jsonify(report.toDict())


@evaluationBlueprint.route("/jobs/<jobId>/evaluations", methods=["GET"])
@requireAuth
def listJobEvaluations(user: Any, jobId: str) -> Any:
    """Return the persisted evaluation history of a training job."""
    reports = EvaluationContainer.getService().listJobEvaluations(jobId, user.id)
    return jsonify({"evaluations": [report.toDict() for report in reports]})


@evaluationBlueprint.route("/evaluations/<evaluationId>", methods=["GET"])
@requireAuth
def getEvaluation(user: Any, evaluationId: str) -> Any:
    """Return one persisted evaluation report."""
    del user
    report = EvaluationContainer.getService().getEvaluation(evaluationId)
    return jsonify(report.toDict())


__all__ = ["EvaluationContainer", "evaluationBlueprint"]
