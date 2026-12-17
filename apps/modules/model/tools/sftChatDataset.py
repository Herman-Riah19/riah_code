"""Iterable dataset over validated JSONL SFT chat examples."""

from __future__ import annotations

import hashlib
import json
import math
import random
from array import array
from collections.abc import Iterator
from pathlib import Path
from typing import Any, Literal

import torch
from torch.utils.data import IterableDataset

from apps.modules.shared.chatTemplate import encodeChatExample

from ..ml.loss import IGNORE_INDEX
from .sftConverters import loadNormalizedSftExamples

SFT_SPLIT = Literal["train", "val"]


class SftChatDataset(IterableDataset[dict[str, torch.Tensor]]):
    """Yield fixed-length shifted windows with masked prompt labels.

    Every example is encoded with the shared chat template. Prompt tokens get a
    label of ``-100`` because the model forward does not shift targets itself:
    inputs are tokens ``[0..seqLen-1]`` and labels are the trainable tokens at
    positions ``[1..seqLen]``.
    """

    def __init__(
        self,
        datasetPath: Path | str,
        tokenizer: Any,
        seqLen: int,
        split: SFT_SPLIT = "train",
        valRatio: float = 0.1,
        shuffle: bool = False,
        seed: int = 42,
        epoch: int = 0,
        vocabSize: int | None = None,
    ) -> None:
        super().__init__()
        if seqLen < 1:
            raise ValueError("seqLen must be >= 1")
        if seed < 0:
            raise ValueError("seed must be >= 0")
        if split not in ("train", "val"):
            raise ValueError("split must be 'train' or 'val'")
        if not 0.0 < valRatio < 1.0:
            raise ValueError("valRatio must be between 0 and 1")
        if vocabSize is not None and vocabSize < 1:
            raise ValueError("vocabSize must be >= 1")

        self._datasetPath = Path(datasetPath).resolve()
        self._tokenizer = tokenizer
        self._seqLen = seqLen
        self._split = split
        self._valRatio = valRatio
        self._shuffle = shuffle
        self._seed = seed
        self._epoch = epoch
        self._vocabSize = vocabSize
        self._padTokenId = int(getattr(tokenizer, "padTokenId", 0))
        self._eosTokenId = int(tokenizer.eosTokenId)

        _, examples = loadNormalizedSftExamples(self._datasetPath)
        selected = self._selectSplit(examples)
        self._encoded: list[tuple[array, bytearray]] = [
            self._encodeExample(messages) for messages in selected
        ]
        self._exampleCount = len(self._encoded)

    @property
    def datasetPath(self) -> Path:
        """Resolved JSONL file backing this dataset."""
        return self._datasetPath

    @property
    def split(self) -> SFT_SPLIT:
        """Split exposed by this dataset instance."""
        return self._split

    @property
    def exampleCount(self) -> int:
        """Number of examples assigned to this split."""
        return self._exampleCount

    @property
    def epoch(self) -> int:
        """Epoch used to derive deterministic shuffling."""
        return self._epoch

    def setEpoch(self, epoch: int) -> None:
        """Select the epoch, which changes the deterministic shuffle order."""
        self._epoch = epoch

    def __len__(self) -> int:
        """Number of valid windows with at least one trainable target."""
        return sum(self._countWindows(tokens, mask) for tokens, mask in self._encoded)

    def __iter__(self) -> Iterator[dict[str, torch.Tensor]]:
        order = list(range(len(self._encoded)))
        if self._shuffle:
            random.Random(self._seed + self._epoch).shuffle(order)
        for index in order:
            tokens, mask = self._encoded[index]
            yield from self._windowsForTokens(tokens, mask)

    def _selectSplit(self, examples: list[list[dict[str, str]]]) -> list[list[dict[str, str]]]:
        """Deterministic example-level split without train/val leakage."""
        if len(examples) < 2:
            return examples if self._split == "train" else []
        valCount = max(1, round(len(examples) * self._valRatio))
        valCount = min(valCount, len(examples) - 1)
        keyed = [
            (
                hashlib.sha256(f"{self._seed}:{index}:{_jsonDumps(messages)}".encode()).hexdigest(),
                index,
            )
            for index, messages in enumerate(examples)
        ]
        keyed.sort()
        valIndexes = {index for _, index in keyed[:valCount]}
        return [
            messages
            for index, messages in enumerate(examples)
            if (index in valIndexes) is (self._split == "val")
        ]

    def _encodeExample(self, messages: list[dict[str, str]]) -> tuple[array, bytearray]:
        try:
            tokenIds, trainable = encodeChatExample(
                self._tokenizer,
                messages,
                eosTokenId=self._eosTokenId,
            )
        except Exception as error:
            raise ValueError(
                f"Exemple SFT non encodable dans {self._datasetPath.name}: {error}"
            ) from error
        if not tokenIds:
            raise ValueError(f"Exemple SFT vide apres tokenisation: {self._datasetPath.name}")
        if self._vocabSize is not None and max(tokenIds) >= self._vocabSize:
            raise ValueError(
                f"Token ID {max(tokenIds)} in {self._datasetPath.name} exceeds "
                f"model vocabulary size {self._vocabSize}. Re-encode or adjust the model."
            )
        return array("I", tokenIds), bytearray(1 if flag else 0 for flag in trainable)

    def _countWindows(self, tokens: array, mask: bytearray) -> int:
        """Count windows with at least one trainable target without tensors."""
        total = len(tokens)
        if total < 2:
            return 0
        windowCount = math.ceil((total - 1) / self._seqLen)
        count = 0
        for windowIndex in range(windowCount):
            start = windowIndex * self._seqLen
            end = min(start + self._seqLen, total - 1)
            if any(mask[position] for position in range(start + 1, end + 1)):
                count += 1
        return count

    def _windowsForTokens(
        self,
        tokens: array,
        mask: bytearray,
    ) -> Iterator[dict[str, torch.Tensor]]:
        """Yield fixed-length shifted windows whose labels keep only answers."""
        total = len(tokens)
        if total < 2:
            return
        windowCount = math.ceil((total - 1) / self._seqLen)
        for windowIndex in range(windowCount):
            start = windowIndex * self._seqLen
            chunk = tokens[start : start + self._seqLen]
            inputIds = [int(token) for token in chunk]
            if len(inputIds) < self._seqLen:
                inputIds.extend([self._padTokenId] * (self._seqLen - len(inputIds)))

            labels: list[int] = []
            hasTrainableTarget = False
            for offset in range(self._seqLen):
                targetPosition = start + offset + 1
                if targetPosition >= total:
                    labels.append(IGNORE_INDEX)
                    continue
                if mask[targetPosition]:
                    labels.append(int(tokens[targetPosition]))
                    hasTrainableTarget = True
                else:
                    labels.append(IGNORE_INDEX)
            if not hasTrainableTarget:
                continue
            yield {
                "input_ids": torch.tensor(inputIds, dtype=torch.long),
                "labels": torch.tensor(labels, dtype=torch.long),
            }


def _jsonDumps(messages: list[dict[str, str]]) -> str:
    """Stable serialization used to hash examples for the split."""
    return json.dumps(messages, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


__all__ = ["SftChatDataset"]
