"""Local JSONL SFT dataset repository."""

from __future__ import annotations

import re
from pathlib import Path

from apps.modules.shared.kernel.exceptions import ResourceNotFoundError, ValidationError

from ..models.sftModel import SftDatasetSummary
from ..tools.sftConverters import loadNormalizedSftExamples

DATASET_SUFFIX = ".jsonl"
DATASET_NAME_PATTERN = re.compile(r"^[A-Za-z0-9._-]+$")


class SftDatasetRepository:
    """Resolve, validate and summarize JSONL chat datasets under one directory."""

    def __init__(self, baseDir: Path) -> None:
        self._baseDir = baseDir
        self._baseDir.mkdir(parents=True, exist_ok=True)

    @property
    def baseDir(self) -> Path:
        """Directory containing the SFT dataset files."""
        return self._baseDir

    def listDatasets(self) -> list[SftDatasetSummary]:
        """Return summaries of every valid dataset, sorted by name."""
        summaries: list[SftDatasetSummary] = []
        for path in sorted(self._baseDir.glob(f"*{DATASET_SUFFIX}")):
            if not path.is_file():
                continue
            try:
                summaries.append(self._summarize(path))
            except (OSError, ValueError):
                continue
        return summaries

    def getDataset(self, name: str) -> SftDatasetSummary:
        """Return the summary of one named dataset."""
        path = self.resolveDataset(name)
        try:
            return self._summarize(path)
        except ValueError as error:
            raise ValidationError(str(error), details={"dataset": name}) from error

    def resolveDataset(self, name: str) -> Path:
        """Resolve a dataset name inside the SFT directory."""
        if not name or "/" in name or "\\" in name or name in {".", ".."}:
            raise ValidationError("Nom de dataset SFT invalide", details={"dataset": name})
        candidateName = name if name.endswith(DATASET_SUFFIX) else f"{name}{DATASET_SUFFIX}"
        if not DATASET_NAME_PATTERN.fullmatch(candidateName):
            raise ValidationError("Nom de dataset SFT invalide", details={"dataset": name})
        candidate = (self._baseDir / candidateName).resolve()
        if not candidate.is_relative_to(self._baseDir.resolve()):
            raise ValidationError("Nom de dataset SFT invalide", details={"dataset": name})
        if not candidate.is_file():
            raise ResourceNotFoundError(
                "Dataset SFT introuvable",
                details={"dataset": name},
            )
        return candidate

    def convertedTarget(self, name: str) -> Path:
        """Resolve a slugified, non-colliding output path for a converted dataset."""
        source = self.resolveDataset(name)
        slug = re.sub(r"[^a-z0-9]+", "-", source.stem.lower()).strip("-") or "dataset"
        target = (self._baseDir / f"{slug}.converted{DATASET_SUFFIX}").resolve()
        baseDir = self._baseDir.resolve()
        if not target.is_relative_to(baseDir):
            raise ValidationError("Nom de dataset SFT invalide", details={"dataset": name})
        if target == source.resolve():
            raise ValidationError(
                "La conversion ne peut pas ecraser le dataset source",
                details={"dataset": name},
            )
        return target

    def _summarize(self, path: Path) -> SftDatasetSummary:
        formatName, examples = loadNormalizedSftExamples(path)
        messageCount = 0
        assistantMessageCount = 0
        characterCount = 0
        for messages in examples:
            messageCount += len(messages)
            for message in messages:
                characterCount += len(message["content"])
                if message["role"] == "assistant":
                    assistantMessageCount += 1
        return SftDatasetSummary(
            name=path.name,
            path=path.resolve(),
            sizeBytes=path.stat().st_size,
            exampleCount=len(examples),
            messageCount=messageCount,
            assistantMessageCount=assistantMessageCount,
            characterCount=characterCount,
            format=formatName,
        )


__all__ = ["SftDatasetRepository"]
