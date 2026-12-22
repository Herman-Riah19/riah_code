"""SFT dataset HTTP controller and lazy composition root."""

from __future__ import annotations

from typing import Any

from flask import Blueprint, jsonify

from apps.modules.shared.config import settings
from apps.modules.shared.decorators.auth import requireAuth

from ..repositories.sftDatasetRepository import SftDatasetRepository
from ..services.sftDatasetService import SftDatasetService

sftBlueprint = Blueprint("sft", __name__, url_prefix="/api/training/sft")


class SftContainer:
    """Lazily build and reuse the SFT dataset dependencies."""

    _repository: SftDatasetRepository | None = None
    _service: SftDatasetService | None = None

    @classmethod
    def getRepository(cls) -> SftDatasetRepository:
        if cls._repository is None:
            cls._repository = SftDatasetRepository(settings.sftDir)
        return cls._repository

    @classmethod
    def getService(cls) -> SftDatasetService:
        if cls._service is None:
            cls._service = SftDatasetService(cls.getRepository())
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


__all__ = ["SftContainer", "sftBlueprint"]
