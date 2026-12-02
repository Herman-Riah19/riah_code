"""Chat domain models and API schemas."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field


@dataclass(frozen=True)
class GenerationOptions:
    maxTokens: int = 512
    temperature: float = 0.7
    topK: int | None = 50
    topP: float = 0.9
    repetitionPenalty: float = 1.1
    stopSequences: list[str] = field(default_factory=list)
    seed: int | None = None
    stream: bool = True

    def toDict(self) -> dict[str, object]:
        return {
            "maxTokens": self.maxTokens,
            "temperature": self.temperature,
            "topK": self.topK,
            "topP": self.topP,
            "repetitionPenalty": self.repetitionPenalty,
            "stopSequences": list(self.stopSequences),
            "seed": self.seed,
            "stream": self.stream,
        }


@dataclass(frozen=True)
class ChatMessage:
    id: str = field(default_factory=lambda: str(uuid4()))
    role: Literal["system", "user", "assistant"] = "user"
    content: str = ""
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    tokens: int | None = None
    generationOptions: GenerationOptions | None = None
    checkpointId: str | None = None
    parentId: str | None = None
    metadata: dict[str, object] = field(default_factory=dict)

    def toDict(self) -> dict[str, object]:
        timestamp = self.timestamp.isoformat()
        return {
            "id": self.id,
            "role": self.role,
            "content": self.content,
            "timestamp": timestamp,
            "tokens": self.tokens,
            "generationOptions": (
                self.generationOptions.toDict() if self.generationOptions else None
            ),
            "checkpointId": self.checkpointId,
            "parentId": self.parentId,
            "metadata": dict(self.metadata),
        }


@dataclass(frozen=True)
class ChatSession:
    id: str = field(default_factory=lambda: str(uuid4()))
    userId: str = ""
    title: str = ""
    systemPrompt: str = "Tu es un assistant IA utile et inoffensif."
    messages: list[ChatMessage] = field(default_factory=list)
    currentBranch: str = "main"
    branches: dict[str, list[ChatMessage]] = field(default_factory=lambda: {"main": []})
    createdAt: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updatedAt: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: dict[str, object] = field(default_factory=dict)

    def addMessage(
        self,
        message: ChatMessage,
        branch: str | None = None,
    ) -> "ChatSession":
        branchName = branch or self.currentBranch
        newBranches = {name: list(messages) for name, messages in self.branches.items()}
        newBranches.setdefault(branchName, [])
        newBranches[branchName].append(message)
        return ChatSession(
            id=self.id,
            userId=self.userId,
            title=self.title,
            systemPrompt=self.systemPrompt,
            messages=list(newBranches[branchName]),
            currentBranch=branchName,
            branches=newBranches,
            createdAt=self.createdAt,
            updatedAt=datetime.now(timezone.utc),
            metadata=dict(self.metadata),
        )

    def getContext(
        self,
        branch: str | None = None,
        maxTokens: int = 4096,
    ) -> list[ChatMessage]:
        del maxTokens
        branchName = branch or self.currentBranch
        return list(self.branches.get(branchName, []))[-20:]

    def toDict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "userId": self.userId,
            "title": self.title,
            "systemPrompt": self.systemPrompt,
            "messages": [message.toDict() for message in self.messages],
            "currentBranch": self.currentBranch,
            "branches": {
                name: [message.toDict() for message in messages]
                for name, messages in self.branches.items()
            },
            "createdAt": self.createdAt.isoformat(),
            "updatedAt": self.updatedAt.isoformat(),
            "metadata": dict(self.metadata),
        }


class ChatCompletionRequest(BaseModel):
    model: str = "latest"
    messages: list[dict[str, object]]
    temperature: float = Field(default=0.7, ge=0.0, le=5.0)
    top_p: float = Field(default=1.0, gt=0.0, le=1.0)
    max_tokens: int | None = Field(default=512, ge=1, le=4096)
    stream: bool = False
    stop: list[str] | None = None
    user: str | None = None


class CreateSessionRequest(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    systemPrompt: str | None = Field(default=None, max_length=100_000)


class RenameSessionRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)


class ForkSessionRequest(BaseModel):
    messageId: str = Field(min_length=1)
    title: str = Field(default="Conversation fork", max_length=200)


class SendMessageRequest(BaseModel):
    content: str = Field(min_length=1, max_length=100_000)
    branch: str | None = None
    checkpointId: str | None = None
    maxTokens: int = Field(default=512, ge=1, le=4096)
    temperature: float = Field(default=0.7, ge=0.0, le=5.0)
    topK: int | None = Field(default=50, ge=0, le=100_000)
    topP: float = Field(default=0.9, gt=0.0, le=1.0)
    repetitionPenalty: float = Field(default=1.1, gt=0.0, le=10.0)
    stopSequences: list[str] = Field(default_factory=list, max_length=16)
    seed: int | None = None
    stream: bool = True

    def toOptions(self) -> GenerationOptions:
        return GenerationOptions(
            maxTokens=self.maxTokens,
            temperature=self.temperature,
            topK=self.topK,
            topP=self.topP,
            repetitionPenalty=self.repetitionPenalty,
            stopSequences=list(self.stopSequences),
            seed=self.seed,
            stream=self.stream,
        )


@dataclass(frozen=True)
class ChatCompletionResponse:
    id: str
    created: int
    model: str
    choices: list[dict[str, object]]
    usage: dict[str, int]
    object: str = "chat.completion"

    def toDict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "object": self.object,
            "created": self.created,
            "model": self.model,
            "choices": self.choices,
            "usage": self.usage,
        }


@dataclass(frozen=True)
class ChatCompletionChunk:
    id: str
    created: int
    model: str
    choices: list[dict[str, object]]
    object: str = "chat.completion.chunk"

    def toDict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "object": self.object,
            "created": self.created,
            "model": self.model,
            "choices": self.choices,
        }


__all__ = [
    "ChatMessage",
    "ChatSession",
    "GenerationOptions",
    "ChatCompletionRequest",
    "ChatCompletionResponse",
    "ChatCompletionChunk",
    "CreateSessionRequest",
    "RenameSessionRequest",
    "ForkSessionRequest",
    "SendMessageRequest",
]
