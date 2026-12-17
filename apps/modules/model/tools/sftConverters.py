"""Normalize chat and Alpaca SFT records into validated message transcripts."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Literal

from ..models.sftModel import validateSftMessages

SftInputFormat = Literal["chat", "alpaca", "unknown"]


def detectRecordFormat(record: Any) -> SftInputFormat:
    """Return the SFT format of one JSONL record, or ``unknown``."""
    if not isinstance(record, Mapping):
        return "unknown"
    if "messages" in record:
        return "chat"
    if "instruction" in record and "output" in record:
        return "alpaca"
    return "unknown"


def convertAlpacaRecord(
    record: Mapping[str, Any],
    systemPrompt: str | None = None,
    lineNumber: int | None = None,
) -> dict[str, Any]:
    """Convert one Alpaca ``instruction/input/output`` record into messages.

    An optional ``system`` field on the record is used when no shared system
    prompt is provided. The resulting messages are validated with the same
    rules as native chat examples.
    """
    location = f" (ligne {lineNumber})" if lineNumber is not None else ""
    rawInstruction = record.get("instruction")
    rawInput = record.get("input", "")
    rawOutput = record.get("output")
    if not isinstance(rawInstruction, str) or not rawInstruction.strip():
        raise ValueError(f"Exemple Alpaca invalide{location}: 'instruction' doit etre non vide")
    if rawInput is None:
        rawInput = ""
    if not isinstance(rawInput, str):
        raise ValueError(f"Exemple Alpaca invalide{location}: 'input' doit etre une chaine")
    if not isinstance(rawOutput, str) or not rawOutput.strip():
        raise ValueError(f"Exemple Alpaca invalide{location}: 'output' doit etre non vide")

    instruction = rawInstruction.strip()
    inputText = rawInput.strip()
    output = rawOutput.strip()
    userContent = f"{instruction}\n\n{inputText}" if inputText else instruction

    resolvedSystem = systemPrompt
    if resolvedSystem is None:
        rawSystem = record.get("system")
        if isinstance(rawSystem, str) and rawSystem.strip():
            resolvedSystem = rawSystem.strip()

    messages: list[dict[str, str]] = []
    if resolvedSystem:
        messages.append({"role": "system", "content": resolvedSystem})
    messages.append({"role": "user", "content": userContent})
    messages.append({"role": "assistant", "content": output})
    return {"messages": validateSftMessages({"messages": messages}, lineNumber=lineNumber)}


def normalizeSftRecord(
    record: Any,
    systemPrompt: str | None = None,
    lineNumber: int | None = None,
) -> list[dict[str, str]]:
    """Validate one chat record or convert one Alpaca record to messages."""
    formatName = detectRecordFormat(record)
    if formatName == "chat":
        return validateSftMessages(record, lineNumber=lineNumber)
    if formatName == "alpaca":
        converted = convertAlpacaRecord(
            record,
            systemPrompt=systemPrompt,
            lineNumber=lineNumber,
        )
        messages: list[dict[str, str]] = converted["messages"]
        return messages
    location = f" (ligne {lineNumber})" if lineNumber is not None else ""
    raise ValueError(
        f"Exemple SFT invalide{location}: format inconnu "
        "(attendu: 'messages' ou 'instruction/input/output')"
    )


def loadRawSftRecords(path: Path) -> list[dict[str, Any]]:
    """Parse every non-empty JSONL line of a dataset file."""
    if not path.is_file():
        raise FileNotFoundError(f"Dataset SFT introuvable: {path}")
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for lineNumber, line in enumerate(handle, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                payload = json.loads(stripped)
            except json.JSONDecodeError as error:
                raise ValueError(f"JSON invalide ligne {lineNumber}: {error.msg}") from error
            if not isinstance(payload, dict):
                raise ValueError(f"Exemple SFT invalide (ligne {lineNumber}): objet JSON attendu")
            records.append(payload)
    if not records:
        raise ValueError(f"Dataset SFT vide: {path}")
    return records


def normalizeSftRecords(
    records: list[dict[str, Any]],
    systemPrompt: str | None = None,
) -> tuple[str, list[list[dict[str, str]]]]:
    """Normalize records and report whether the source was chat, alpaca or mixed."""
    formats: set[str] = set()
    examples: list[list[dict[str, str]]] = []
    for lineNumber, record in enumerate(records, start=1):
        formats.add(detectRecordFormat(record))
        examples.append(
            normalizeSftRecord(
                record,
                systemPrompt=systemPrompt,
                lineNumber=lineNumber,
            )
        )
    if formats == {"chat"}:
        formatName = "chat"
    elif formats == {"alpaca"}:
        formatName = "alpaca"
    else:
        formatName = "mixed"
    return formatName, examples


def loadNormalizedSftExamples(
    path: Path,
    systemPrompt: str | None = None,
) -> tuple[str, list[list[dict[str, str]]]]:
    """Load a JSONL dataset accepting both chat and Alpaca record shapes."""
    return normalizeSftRecords(loadRawSftRecords(path), systemPrompt=systemPrompt)


def serializeMessages(messages: list[dict[str, str]]) -> str:
    """Serialize one normalized example as a compact JSONL line."""
    return json.dumps({"messages": messages}, ensure_ascii=False, separators=(",", ":"))


__all__ = [
    "SftInputFormat",
    "convertAlpacaRecord",
    "detectRecordFormat",
    "loadNormalizedSftExamples",
    "loadRawSftRecords",
    "normalizeSftRecord",
    "normalizeSftRecords",
    "serializeMessages",
]
