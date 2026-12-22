"""Deterministic document-level train/validation split of encoded shards."""

from __future__ import annotations

import hashlib
import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict

import numpy as np

SHARD_FILE_SUFFIX = ".bin"
INDEX_FILE_SUFFIX = ".idx"


class _ShardIndexEntry(TypedDict):
    """One document entry stored in a shard `.idx` JSONL file."""

    documentId: str
    offset: int
    length: int


@dataclass(frozen=True)
class ShardSplit:
    """Result of splitting source shards into disjoint train/validation shards."""

    trainShards: list[Path]
    valShards: list[Path]
    digest: str


class ShardSplitter:
    """Write derived train/val `.bin`/`.idx` shards without re-encoding tokens.

    Documents are assigned deterministically by hashing their identity together
    with the split seed. The split is cached under ``shardDir/splits/<digest>``
    so repeated launches over the same inputs reuse the derived files.
    """

    def __init__(self, valRatio: float = 0.1, seed: int = 42) -> None:
        if not 0.0 < valRatio < 1.0:
            raise ValueError("valRatio must be between 0 and 1")
        if seed < 0:
            raise ValueError("seed must be >= 0")
        self._valRatio = valRatio
        self._seed = seed

    def split(
        self,
        shards: list[Path],
        shardDir: Path,
    ) -> ShardSplit:
        """Split documents from the given shards into train and validation."""
        if not shards:
            raise ValueError("Aucun shard a decouper")

        resolvedShards = [self._resolveShard(Path(path)) for path in shards]
        digest = self._digest(resolvedShards)
        outputDir = Path(shardDir) / "splits" / digest
        trainPath = outputDir / "train.bin"
        trainIndexPath = outputDir / "train.idx"
        valPath = outputDir / "val.bin"
        valIndexPath = outputDir / "val.idx"

        if not self._isCached(trainPath, trainIndexPath, valPath, valIndexPath):
            self._writeSplit(resolvedShards, outputDir)

        trainCount = self._indexCount(trainIndexPath)
        valCount = self._indexCount(valIndexPath)
        return ShardSplit(
            trainShards=[trainPath.resolve()] if trainCount else [],
            valShards=[valPath.resolve()] if valCount else [],
            digest=digest,
        )

    def _digest(self, shards: list[Path]) -> str:
        """Stable hash identifying the source shards and split parameters."""
        hasher = hashlib.sha256()
        hasher.update(f"valRatio={self._valRatio};seed={self._seed}\n".encode())
        for shard in sorted(shards):
            stat = shard.stat()
            hasher.update(f"{shard.resolve()}|{stat.st_size}|{stat.st_mtime_ns}\n".encode())
        return hasher.hexdigest()[:16]

    @staticmethod
    def _resolveShard(path: Path) -> Path:
        if path.suffix == INDEX_FILE_SUFFIX:
            path = path.with_suffix(SHARD_FILE_SUFFIX)
        resolved = path.resolve()
        if not resolved.is_file():
            raise FileNotFoundError(f"Shard introuvable: {resolved}")
        index = resolved.with_suffix(INDEX_FILE_SUFFIX)
        if not index.is_file():
            raise FileNotFoundError(f"Index de shard introuvable: {index}")
        return resolved

    @staticmethod
    def _isCached(
        trainPath: Path,
        trainIndexPath: Path,
        valPath: Path,
        valIndexPath: Path,
    ) -> bool:
        return all(path.is_file() for path in (trainPath, trainIndexPath, valPath, valIndexPath))

    @staticmethod
    def _indexCount(indexPath: Path) -> int:
        with indexPath.open("r", encoding="utf-8") as handle:
            return sum(1 for line in handle if line.strip())

    def _assignSplit(self, documents: list[tuple[Path, _ShardIndexEntry]]) -> set[int]:
        """Return indexes of documents assigned to validation."""
        if len(documents) < 2:
            return set()
        valCount = max(1, round(len(documents) * self._valRatio))
        valCount = min(valCount, len(documents) - 1)
        keyed = [
            (
                hashlib.sha256(
                    f"{self._seed}:{shard.resolve()}:{entry['documentId']}:{entry['offset']}".encode()
                ).hexdigest(),
                index,
            )
            for index, (shard, entry) in enumerate(documents)
        ]
        keyed.sort()
        return {index for _, index in keyed[:valCount]}

    def _writeSplit(self, shards: list[Path], outputDir: Path) -> None:
        """Write disjoint train/val shards by copying document token slices."""
        documents: list[tuple[Path, _ShardIndexEntry]] = []
        for shard in shards:
            for entry in self._readIndex(shard):
                documents.append((shard, entry))
        valIndexes = self._assignSplit(documents)

        tempDir = outputDir.with_name(f"{outputDir.name}.tmp")
        if tempDir.exists():
            shutil.rmtree(tempDir)
        tempDir.mkdir(parents=True, exist_ok=True)
        try:
            self._writeSplitFiles(tempDir, documents, valIndexes, isVal=False)
            self._writeSplitFiles(tempDir, documents, valIndexes, isVal=True)
            if outputDir.exists():
                shutil.rmtree(outputDir)
            tempDir.rename(outputDir)
        except Exception:
            shutil.rmtree(tempDir, ignore_errors=True)
            raise

    def _writeSplitFiles(
        self,
        outputDir: Path,
        documents: list[tuple[Path, _ShardIndexEntry]],
        valIndexes: set[int],
        *,
        isVal: bool,
    ) -> None:
        name = "val" if isVal else "train"
        shardPath = outputDir / f"{name}{SHARD_FILE_SUFFIX}"
        indexPath = outputDir / f"{name}{INDEX_FILE_SUFFIX}"
        offsetsByShard: dict[Path, np.memmap] = {}
        try:
            with (
                shardPath.open("wb") as shardFile,
                indexPath.open("w", encoding="utf-8") as indexFile,
            ):
                tokenOffset = 0
                for index, (shard, entry) in enumerate(documents):
                    if (index in valIndexes) is not isVal:
                        continue
                    tokens = offsetsByShard.get(shard)
                    if tokens is None:
                        tokens = np.memmap(shard, dtype=np.uint16, mode="r")
                        offsetsByShard[shard] = tokens
                    start = int(entry["offset"])
                    length = int(entry["length"])
                    np.asarray(tokens[start : start + length], dtype=np.uint16).tofile(shardFile)
                    indexFile.write(
                        json.dumps(
                            {
                                "documentId": str(entry["documentId"]),
                                "offset": tokenOffset,
                                "length": length,
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )
                    tokenOffset += length
        finally:
            offsetsByShard.clear()

    @staticmethod
    def _readIndex(shard: Path) -> list[_ShardIndexEntry]:
        indexPath = shard.with_suffix(INDEX_FILE_SUFFIX)
        entries: list[_ShardIndexEntry] = []
        with indexPath.open("r", encoding="utf-8") as handle:
            for line in handle:
                stripped = line.strip()
                if not stripped:
                    continue
                payload = json.loads(stripped)
                entries.append(
                    {
                        "documentId": str(payload["documentId"]),
                        "offset": int(payload["offset"]),
                        "length": int(payload["length"]),
                    }
                )
        return entries


__all__ = ["ShardSplit", "ShardSplitter"]
