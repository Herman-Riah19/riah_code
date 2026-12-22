"""Shared chat transcript helpers used by chat, SFT and evaluation.

The project tokenizer has no dedicated chat tokens, so the convention is a
plain role-prefixed transcript where turns are separated by ``<|endoftext|>``
and generation starts right after the trailing ``assistant:`` marker.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

EOS_TOKEN = "<|endoftext|>"
DEFAULT_SYSTEM_PROMPT = "Tu es un assistant IA utile et inoffensif."
VALID_ROLES: tuple[str, ...] = ("system", "user", "assistant")
ASSISTANT_MARKER = "assistant:"


def formatTurn(role: str, content: str) -> str:
    """Format one complete chat turn, including its EOS terminator."""
    return f"{role}: {content}{EOS_TOKEN}"


def buildChatPrompt(
    messages: Sequence[Mapping[str, object]],
    systemPrompt: str | None = None,
) -> str:
    """Build the transcript used to condition the model for generation.

    The returned prompt ends with ``assistant:`` (without trailing space) so
    the model generates the assistant answer and its EOS terminator. When no
    system turn is provided, the same default system prompt as SFT is added so
    chat, evaluation and training share one transcript format.
    """
    parts: list[str] = []
    firstRole = str(messages[0].get("role", "")) if messages else ""
    if systemPrompt is not None and systemPrompt.strip():
        parts.append(formatTurn("system", systemPrompt.strip()))
    elif firstRole != "system":
        parts.append(formatTurn("system", DEFAULT_SYSTEM_PROMPT))
    for message in messages:
        role = str(message.get("role", "user"))
        content = str(message.get("content", ""))
        parts.append(formatTurn(role, content))
    parts.append(ASSISTANT_MARKER)
    return "\n".join(parts)


def encodeChatExample(
    tokenizer: Any,
    messages: Sequence[Mapping[str, object]],
    eosTokenId: int | None = None,
) -> tuple[list[int], list[bool]]:
    """Encode one chat example and mark which tokens are assistant targets.

    The token ids match the transcript that the chat UI produces: prompt turns
    and the ``assistant:`` marker are masked (``False``), while the assistant
    answer and its terminating EOS token are trainable (``True``).
    """
    if not messages:
        raise ValueError("Un exemple SFT doit contenir au moins un message")
    resolvedEos = eosTokenId if eosTokenId is not None else int(tokenizer.eosTokenId)
    normalized: list[Mapping[str, object]] = list(messages)
    firstRole = str(normalized[0].get("role", ""))
    if firstRole != "system":
        normalized.insert(0, {"role": "system", "content": DEFAULT_SYSTEM_PROMPT})

    tokens: list[int] = []
    trainable: list[bool] = []

    def appendMasked(text: str) -> None:
        ids = list(tokenizer.encode(text, addSpecialTokens=False))
        tokens.extend(ids)
        trainable.extend([False] * len(ids))

    def appendMaskedEos() -> None:
        tokens.append(resolvedEos)
        trainable.append(False)

    def appendTrainable(text: str) -> None:
        ids = list(tokenizer.encode(text, addSpecialTokens=False))
        tokens.extend(ids)
        trainable.extend([True] * len(ids))

    for index, message in enumerate(normalized):
        role = str(message.get("role", ""))
        content = str(message.get("content", ""))
        separator = "" if index == 0 else "\n"
        if role == "assistant":
            appendMasked(f"{separator}{ASSISTANT_MARKER}")
            appendTrainable(f" {content}")
            tokens.append(resolvedEos)
            trainable.append(True)
        else:
            appendMasked(f"{separator}{role}: {content}")
            appendMaskedEos()
    return tokens, trainable


def formatEvaluationPrompt(prompt: str, trainingMode: str | None) -> str:
    """Wrap a plain evaluation question with the chat template for SFT models."""
    if trainingMode != "sft":
        return prompt
    stripped = prompt.lstrip()
    if EOS_TOKEN in prompt or stripped.startswith(("system:", "user:", "assistant:")):
        return prompt
    return buildChatPrompt([{"role": "user", "content": prompt}], DEFAULT_SYSTEM_PROMPT)


__all__ = [
    "ASSISTANT_MARKER",
    "DEFAULT_SYSTEM_PROMPT",
    "EOS_TOKEN",
    "VALID_ROLES",
    "buildChatPrompt",
    "encodeChatExample",
    "formatEvaluationPrompt",
    "formatTurn",
]
