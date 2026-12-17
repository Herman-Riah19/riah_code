"""SFT dataset HTTP controller and lazy composition root."""

from __future__ import annotations

from typing import Any

from flask import Blueprint, jsonify, request

from apps.modules.shared.config import settings
from apps.modules.shared.decorators.auth import requireAuth
from apps.modules.shared.kernel.exceptions import ValidationError
from apps.modules.tokenizer.repositories.tokenizerRepository import TokenizerRepository

from ..repositories.sftDatasetRepository import SftDatasetRepository
from ..services.sftDatasetService import DEFAULT_PREVIEW_LIMIT, SftDatasetService

sftBlueprint = Blueprint("sft", __name__, url_prefix="/api/training/sft")


class SftContainer:
    """Lazily build and reuse the SFT dataset dependencies."""

    _repository: SftDatasetRepository | None = None
    _tokenizerRepository: TokenizerRepository | None = None
    _service: SftDatasetService | None = None

    @classmethod
    def getRepository(cls) -> SftDatasetRepository:
        if cls._repository is None:
            cls._repository = SftDatasetRepository(settings.sftDir)
        return cls._repository

    @classmethod
    def getTokenizerRepository(cls) -> TokenizerRepository:
        if cls._tokenizerRepository is None:
            cls._tokenizerRepository = TokenizerRepository(settings.tokenizerDir)
        return cls._tokenizerRepository

    @classmethod
    def getService(cls) -> SftDatasetService:
        if cls._service is None:
            cls._service = SftDatasetService(
                cls.getRepository(),
                tokenizerRepo=cls.getTokenizerRepository(),
            )
        return cls._service


@sftBlueprint.route("/datasets", methods=["GET"])
@requireAuth
def listDatasets(user: Any) -> Any:
    """List local SFT chat datasets and their statistics."""
    del user
    summaries = SftContainer.getService().listDatasets()
    return jsonify([summary.toDict() for summary in summaries])


@sftBlueprint.route("/datasets/<name>", methods=["GET"])
@requireAuth
def getDataset(user: Any, name: str) -> Any:
    """Return the statistics of one SFT dataset."""
    del user
    return jsonify(SftContainer.getService().getDataset(name).toDict())


@sftBlueprint.route("/datasets/<name>/converted", methods=["GET"])
@requireAuth
def previewConvertedDataset(user: Any, name: str) -> Any:
    """Return the normalized preview of a chat or Alpaca SFT dataset."""
    del user
    previewLimit = _previewLimit()
    systemPrompt = request.args.get("systemPrompt") or None
    converted = SftContainer.getService().convertDataset(
        name,
        systemPrompt=systemPrompt,
        previewLimit=previewLimit,
    )
    return jsonify(converted.toDict())


def _previewLimit() -> int:
    """Parse the optional preview limit query parameter."""
    rawValue = request.args.get("limit")
    if rawValue is None or rawValue == "":
        return DEFAULT_PREVIEW_LIMIT
    try:
        value = int(rawValue)
    except ValueError:
        raise ValidationError(
            "Parametre limit invalide",
            details={"value": rawValue},
        ) from None
    if value < 1 or value > 100:
        raise ValidationError(
            "Parametre limit hors bornes",
            details={"value": value, "minimum": 1, "maximum": 100},
        )
    return value


__all__ = ["SftContainer", "sftBlueprint"]
