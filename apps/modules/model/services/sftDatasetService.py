"""SFT dataset use cases exposed to the HTTP layer."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from apps.modules.shared.chatTemplate import encodeChatExample
from apps.modules.shared.kernel.exceptions import TokenizerNotFoundError
from apps.modules.tokenizer.models.tokenizerModel import BPETokenizer
from apps.modules.tokenizer.repositories.tokenizerRepository import TokenizerRepository

from ..models.sftModel import ConvertedSftDataset, SftDatasetSummary
from ..repositories.sftDatasetRepository import SftDatasetRepository
from ..tools.sftConverters import (
    loadNormalizedSftExamples,
    loadRawSftRecords,
    normalizeSftRecords,
    serializeMessages,
)

DEFAULT_PREVIEW_LIMIT = 5


class SftDatasetService:
    """List, inspect and normalize local SFT datasets."""

    def __init__(
        self,
        repository: SftDatasetRepository,
        tokenizerRepo: TokenizerRepository | None = None,
    ) -> None:
        self._repository = repository
        self._tokenizerRepo = tokenizerRepo

    def listDatasets(self) -> list[SftDatasetSummary]:
        """Return every valid SFT dataset summary, enriched with tokenizer stats."""
        return [self._enrich(summary) for summary in self._repository.listDatasets()]

    def getDataset(self, name: str) -> SftDatasetSummary:
        """Return one SFT dataset summary or raise a domain error."""
        return self._enrich(self._repository.getDataset(name))

    def convertDataset(
        self,
        name: str,
        systemPrompt: str | None = None,
        previewLimit: int = DEFAULT_PREVIEW_LIMIT,
    ) -> ConvertedSftDataset:
        """Normalize a chat or Alpaca dataset and preview the resulting messages.

        Non-chat datasets are written to a separate slugified file so the source
        file is never modified or overwritten.
        """
        sourcePath = self._repository.resolveDataset(name)
        records = loadRawSftRecords(sourcePath)
        formatName, examples = normalizeSftRecords(records, systemPrompt=systemPrompt)

        convertedPath = None
        convertedName: str | None = sourcePath.name
        wroteFile = False
        if formatName != "chat":
            convertedPath = self._repository.convertedTarget(name)
            self._writeNormalizedFile(convertedPath, examples)
            convertedName = convertedPath.name
            wroteFile = True

        limit = max(1, previewLimit)
        preview = [{"messages": list(messages)} for messages in examples[:limit]]
        return ConvertedSftDataset(
            name=sourcePath.name,
            format=formatName,
            exampleCount=len(examples),
            convertedName=convertedName,
            convertedPath=convertedPath,
            wroteFile=wroteFile,
            preview=preview,
        )

    @staticmethod
    def _writeNormalizedFile(
        targetPath: Path,
        examples: list[list[dict[str, str]]],
    ) -> None:
        """Atomically write normalized message examples to a JSONL file."""
        targetPath.parent.mkdir(parents=True, exist_ok=True)
        temporaryPath = targetPath.with_suffix(".jsonl.tmp")
        content = "".join(f"{serializeMessages(messages)}\n" for messages in examples)
        temporaryPath.write_text(content, encoding="utf-8")
        temporaryPath.replace(targetPath)

    def _enrich(self, summary: SftDatasetSummary) -> SftDatasetSummary:
        """Attach tokenizer-dependent estimates when a tokenizer is available."""
        tokenizer = self._loadTokenizer()
        if tokenizer is None:
            return summary

        _, examples = loadNormalizedSftExamples(summary.path)
        trainableTokens = 0
        compatible = True
        for messages in examples:
            try:
                tokens, trainable = encodeChatExample(
                    tokenizer,
                    messages,
                    eosTokenId=tokenizer.eosTokenId,
                )
            except Exception:  # noqa: BLE001 - report incompatibility instead of failing
                compatible = False
                continue
            if not tokens or max(tokens) >= tokenizer.vocabSize:
                compatible = False
                continue
            trainableTokens += sum(1 for flag in trainable if flag)
        return replace(
            summary,
            trainableTokenEstimate=trainableTokens,
            tokenizerCompatible=compatible,
        )

    def _loadTokenizer(self) -> BPETokenizer | None:
        """Load the project tokenizer when a repository is configured."""
        if self._tokenizerRepo is None:
            return None
        try:
            tokenizer, _ = self._tokenizerRepo.load()
        except TokenizerNotFoundError:
            return None
        return tokenizer


__all__ = ["SftDatasetService"]
