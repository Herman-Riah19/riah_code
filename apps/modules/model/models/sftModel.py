"""SFT dataset domain validation and summaries."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from apps.modules.shared.chatTemplate import VALID_ROLES


@dataclass(frozen=True)
class SftDatasetSummary:
    """Metadata describing one local JSONL chat dataset."""

    name: str
    path: Path
    sizeBytes: int
    exampleCount: int
    messageCount: int
    assistantMessageCount: int
    characterCount: int
    format: str = "chat"
    trainableTokenEstimate: int | None = None
    tokenizerCompatible: bool | None = None

    def toDict(self) -> dict[str, Any]:
        """Serialize to camelCase primitives."""
        return {
            "name": self.name,
            "path": str(self.path),
            "sizeBytes": self.sizeBytes,
            "exampleCount": self.exampleCount,
            "messageCount": self.messageCount,
            "assistantMessageCount": self.assistantMessageCount,
            "characterCount": self.characterCount,
            "format": self.format,
            "trainableTokenEstimate": self.trainableTokenEstimate,
            "tokenizerCompatible": self.tokenizerCompatible,
        }


@dataclass(frozen=True)
class ConvertedSftDataset:
    """Normalized preview and optional converted file of one SFT dataset."""

    name: str
    format: str
    exampleCount: int
    convertedName: str | None
    convertedPath: Path | None
    wroteFile: bool
    preview: list[dict[str, Any]]

    def toDict(self) -> dict[str, Any]:
        """Serialize to camelCase primitives."""
        return {
            "name": self.name,
            "format": self.format,
            "exampleCount": self.exampleCount,
            "convertedName": self.convertedName,
            "convertedPath": str(self.convertedPath) if self.convertedPath else None,
            "wroteFile": self.wroteFile,
            "preview": [dict(entry) for entry in self.preview],
        }


def validateSftMessages(payload: Any, lineNumber: int | None = None) -> list[dict[str, str]]:
    """Validate one ``{"messages": [...]}`` example and normalize whitespace."""
    location = f" (ligne {lineNumber})" if lineNumber is not None else ""
    if not isinstance(payload, dict):
        raise ValueError(f"Exemple SFT invalide{location}: objet JSON attendu")
    rawMessages = payload.get("messages")
    if not isinstance(rawMessages, list) or not rawMessages:
        raise ValueError(f"Exemple SFT invalide{location}: 'messages' doit etre une liste non vide")

    messages: list[dict[str, str]] = []
    for messageIndex, rawMessage in enumerate(rawMessages):
        if not isinstance(rawMessage, dict):
            raise ValueError(
                f"Exemple SFT invalide{location}: message {messageIndex} doit etre un objet"
            )
        role = rawMessage.get("role")
        content = rawMessage.get("content")
        if role not in VALID_ROLES:
            raise ValueError(
                f"Exemple SFT invalide{location}: role inconnu {role!r} "
                f"(attendu: {', '.join(VALID_ROLES)})"
            )
        if not isinstance(content, str) or not content.strip():
            raise ValueError(f"Exemple SFT invalide{location}: contenu vide pour le role {role}")
        messages.append({"role": str(role), "content": content.strip()})

    startIndex = 0
    if messages[0]["role"] == "system":
        if len(messages) == 1:
            raise ValueError(f"Exemple SFT invalide{location}: system sans question utilisateur")
        startIndex = 1
    expectedRole = "user"
    for message in messages[startIndex:]:
        if message["role"] == "system":
            raise ValueError(
                f"Exemple SFT invalide{location}: le message system doit etre le premier"
            )
        if message["role"] != expectedRole:
            raise ValueError(
                f"Exemple SFT invalide{location}: role {message['role']} inattendu "
                f"({expectedRole} attendu)"
            )
        expectedRole = "assistant" if expectedRole == "user" else "user"
    if messages[-1]["role"] != "assistant":
        raise ValueError(f"Exemple SFT invalide{location}: le dernier message doit etre assistant")
    return messages


def parseSftLine(line: str, lineNumber: int = 1) -> list[dict[str, str]]:
    """Parse and validate one JSONL line of an SFT dataset."""
    try:
        payload = json.loads(line)
    except json.JSONDecodeError as error:
        raise ValueError(f"JSON invalide ligne {lineNumber}: {error.msg}") from error
    return validateSftMessages(payload, lineNumber=lineNumber)


def loadSftExamples(path: Path) -> list[list[dict[str, str]]]:
    """Load and validate every example of a JSONL chat dataset."""
    if not path.is_file():
        raise FileNotFoundError(f"Dataset SFT introuvable: {path}")
    examples: list[list[dict[str, str]]] = []
    with path.open("r", encoding="utf-8") as handle:
        for lineNumber, line in enumerate(handle, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            examples.append(parseSftLine(stripped, lineNumber=lineNumber))
    if not examples:
        raise ValueError(f"Dataset SFT vide: {path}")
    return examples


__all__ = [
    "ConvertedSftDataset",
    "SftDatasetSummary",
    "loadSftExamples",
    "parseSftLine",
    "validateSftMessages",
]
