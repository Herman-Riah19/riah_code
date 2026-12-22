"""Small reader for the local Malagasy JSONL/JSON corpus file.

The file can be either JSON Lines (one article per line, as in
``data/corpus/data.jsonl``) or a JSON array. Articles usually carry
``title``/``content`` fields, but ``text``, ``data`` and ``messages`` shapes are
also accepted so the same class can tokenize local Malagasy datasets.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ..models.corpusModel import CleanDocument

MALAGASY_LANGUAGE = "mg"
MALAGASY_SOURCE_NAME = "malagasy"


class MalagasyCorpusSource:
    """Stream texts and clean documents from one local Malagasy corpus file."""

    def __init__(self, path: Path | str, *, includeTitle: bool = True) -> None:
        self._path = Path(path).resolve()
        self._includeTitle = includeTitle
        if not self._path.is_file():
            raise FileNotFoundError(f"Corpus malagasy introuvable: {self._path}")

    @property
    def path(self) -> Path:
        """Resolved corpus file path."""
        return self._path

    def iterTexts(self, limit: int | None = None) -> Iterator[str]:
        """Yield normalized article texts, optionally capped at ``limit``."""
        count = 0
        for record in self.iterRecords():
            if limit is not None and count >= limit:
                return
            text = self._extractText(record)
            if text is not None:
                count += 1
                yield text

    def iterDocuments(self, limit: int | None = None) -> Iterator[CleanDocument]:
        """Yield clean documents tagged with the ``mg`` language code."""
        emitted = 0
        for index, record in enumerate(self.iterRecords()):
            if limit is not None and emitted >= limit:
                return
            text = self._extractText(record)
            if text is None:
                continue
            sourceUrl = record.get("url")
            url = sourceUrl if isinstance(sourceUrl, str) else ""
            identifier = hashlib.sha256(f"{index}:{url}:{text}".encode("utf-8")).hexdigest()[:16]
            metadata = {
                key: record[key]
                for key in ("title", "author", "date", "url")
                if isinstance(record.get(key), str)
            }
            emitted += 1
            yield CleanDocument(
                id=f"malagasy-{identifier}",
                source=MALAGASY_SOURCE_NAME,
                language=MALAGASY_LANGUAGE,
                text=text,
                qualityScore=1.0,
                tokenCount=len(text.split()),
                cleanedAt=datetime.now(UTC),
                sourceId=url or identifier,
                sourceUrl=url,
                metadata=metadata,
            )

    def iterRecords(self, limit: int | None = None) -> Iterator[dict[str, Any]]:
        """Stream raw JSON objects from a JSONL or JSON file."""
        if self._path.suffix.lower() == ".jsonl":
            yield from self._iterJsonl(limit)
        else:
            yield from self._iterJson(limit)

    def _iterJsonl(self, limit: int | None) -> Iterator[dict[str, Any]]:
        count = 0
        with self._path.open("r", encoding="utf-8") as handle:
            for lineNumber, line in enumerate(handle, start=1):
                stripped = line.strip()
                if not stripped:
                    continue
                try:
                    payload = json.loads(stripped)
                except json.JSONDecodeError as error:
                    raise ValueError(
                        f"JSON invalide ligne {lineNumber} dans {self._path.name}: {error.msg}"
                    ) from error
                if not isinstance(payload, dict):
                    raise ValueError(
                        f"Objet JSON attendu ligne {lineNumber} dans {self._path.name}"
                    )
                yield payload
                count += 1
                if limit is not None and count >= limit:
                    return

    def _iterJson(self, limit: int | None) -> Iterator[dict[str, Any]]:
        with self._path.open("r", encoding="utf-8") as handle:
            try:
                payload = json.load(handle)
            except json.JSONDecodeError as error:
                raise ValueError(f"JSON invalide dans {self._path.name}: {error.msg}") from error
        records: list[Any]
        if isinstance(payload, list):
            records = payload
        elif isinstance(payload, dict):
            data = payload.get("data")
            records = data if isinstance(data, list) else [payload]
        else:
            raise ValueError(f"Format JSON non supporte dans {self._path.name}")
        count = 0
        for index, record in enumerate(records):
            if not isinstance(record, dict):
                raise ValueError(f"Objet JSON attendu a l'index {index} dans {self._path.name}")
            yield record
            count += 1
            if limit is not None and count >= limit:
                return

    def _extractText(self, record: dict[str, Any]) -> str | None:
        content = record.get("content")
        if not isinstance(content, str):
            content = record.get("text")
        if not isinstance(content, str):
            data = record.get("data")
            content = data if isinstance(data, str) else None
        if not isinstance(content, str):
            messages = record.get("messages")
            if isinstance(messages, list):
                parts = [
                    str(message.get("content", ""))
                    for message in messages
                    if isinstance(message, dict) and message.get("content")
                ]
                content = "\n".join(parts) if parts else None
        if not isinstance(content, str) or not content.strip():
            return None
        strippedContent = content.strip()
        if self._includeTitle:
            title = record.get("title")
            if isinstance(title, str) and title.strip():
                strippedTitle = title.strip()
                if not strippedContent.startswith(strippedTitle):
                    return f"{strippedTitle}\n\n{strippedContent}"
        return strippedContent


__all__ = ["MALAGASY_LANGUAGE", "MALAGASY_SOURCE_NAME", "MalagasyCorpusSource"]
