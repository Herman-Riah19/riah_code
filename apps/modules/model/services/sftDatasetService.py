"""SFT dataset use cases exposed to the HTTP layer."""

from __future__ import annotations

from ..models.sftModel import SftDatasetSummary
from ..repositories.sftDatasetRepository import SftDatasetRepository


class SftDatasetService:
    """List and inspect local SFT datasets."""

    def __init__(self, repository: SftDatasetRepository) -> None:
        self._repository = repository

    def listDatasets(self) -> list[SftDatasetSummary]:
        """Return every valid SFT dataset summary."""
        return self._repository.listDatasets()

    def getDataset(self, name: str) -> SftDatasetSummary:
        """Return one SFT dataset summary or raise a domain error."""
        return self._repository.getDataset(name)


__all__ = ["SftDatasetService"]
