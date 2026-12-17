"""Model export/import HTTP controller and lazy composition root."""

from __future__ import annotations

from typing import Any

from flask import Blueprint, jsonify

from apps.modules.shared.config import settings
from apps.modules.shared.decorators.auth import requireAuth
from apps.modules.shared.decorators.validation import validateInput
from apps.modules.tokenizer.repositories.tokenizerRepository import TokenizerRepository

from ..models.evaluationModel import ModelExportRequest, ModelImportRequest
from ..repositories.checkpointRepository import CheckpointRepository
from ..services.modelExportService import ModelExportService

exportBlueprint = Blueprint("modelExport", __name__, url_prefix="/api/models")


class ExportContainer:
    """Lazily build and reuse the model export dependencies."""

    _checkpointRepository: CheckpointRepository | None = None
    _tokenizerRepository: TokenizerRepository | None = None
    _service: ModelExportService | None = None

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
    def getService(cls) -> ModelExportService:
        if cls._service is None:
            cls._service = ModelExportService(
                checkpointRepo=cls.getCheckpointRepository(),
                tokenizerRepo=cls.getTokenizerRepository(),
                exportsDir=settings.dataDir / "exports",
            )
        return cls._service


@exportBlueprint.route("/export", methods=["POST"])
@requireAuth
@validateInput(ModelExportRequest)
def exportCheckpointEndpoint(validated: ModelExportRequest, user: Any) -> Any:
    """Export a checkpoint to a Hugging Face folder."""
    del user
    record = ExportContainer.getService().exportCheckpoint(validated)
    return jsonify(record.toDict()), 201


@exportBlueprint.route("/exports", methods=["GET"])
@requireAuth
def listExports(user: Any) -> Any:
    """List every existing Hugging Face export."""
    del user
    records = ExportContainer.getService().listExports()
    return jsonify([record.toDict() for record in records])


@exportBlueprint.route("/import", methods=["POST"])
@requireAuth
@validateInput(ModelImportRequest)
def importPretrainedEndpoint(validated: ModelImportRequest, user: Any) -> Any:
    """Import pretrained GPT-2 weights as a Riah checkpoint."""
    del user
    checkpoint = ExportContainer.getService().importPretrainedWeights(validated)
    return jsonify(checkpoint.toDict()), 201


__all__ = ["ExportContainer", "exportBlueprint"]
