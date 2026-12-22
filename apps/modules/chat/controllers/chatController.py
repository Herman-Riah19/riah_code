"""Chat REST controller and lazy chat composition root."""

from __future__ import annotations

import json
import time
from typing import Any, Literal, cast
from uuid import uuid4

from collections.abc import Iterator

from flask import Blueprint, Response, jsonify, request, stream_with_context

from apps.modules.model.models.generationModel import GenerationOptions as ModelOptions
from apps.modules.model.services.inferenceService import InferenceService
from apps.modules.shared.chatTemplate import buildChatPrompt
from apps.modules.shared.config import settings
from apps.modules.shared.decorators.auth import AuthenticatedUser, requireAuth
from apps.modules.shared.decorators.validation import validateInput
from apps.modules.shared.kernel.exceptions import ResourceNotFoundError, ValidationError

from ..models.chatModel import (
    ChatCompletionChunk,
    ChatCompletionRequest,
    ChatCompletionResponse,
    CreateSessionRequest,
    ForkSessionRequest,
    RenameSessionRequest,
    SendMessageRequest,
)
from ..repositories.chatRepository import ChatRepository
from ..services.chatService import ChatService

chatBlueprint = Blueprint("chat", __name__, url_prefix="/api/chat")


class ChatContainer:
    _chatRepository: ChatRepository | None = None
    _chatService: ChatService | None = None
    _inferenceService: InferenceService | None = None

    @classmethod
    def getChatRepository(cls) -> ChatRepository:
        if cls._chatRepository is None:
            cls._chatRepository = ChatRepository(settings.chatHistoryDir)
        return cls._chatRepository

    @classmethod
    def getInferenceService(cls) -> InferenceService:
        if cls._inferenceService is None:
            from apps.modules.model.controllers.inferenceController import InferenceContainer

            cls._inferenceService = InferenceContainer.getService()
        return cls._inferenceService

    @classmethod
    def getChatService(cls) -> ChatService:
        if cls._chatService is None:
            cls._chatService = ChatService(
                chatRepo=cls.getChatRepository(),
                inferenceService=cls.getInferenceService(),
            )
        return cls._chatService


def _messagesToPrompt(messages: list[dict[str, object]]) -> str:
    """Build the same transcript as the chat session service."""
    return buildChatPrompt(messages)


@chatBlueprint.route("/completions", methods=["POST"])
@requireAuth
@validateInput(ChatCompletionRequest)
def createCompletion(
    validated: ChatCompletionRequest,
    user: AuthenticatedUser,
) -> Any:
    del user
    options = ModelOptions(
        maxTokens=validated.max_tokens or 512,
        temperature=validated.temperature,
        topP=validated.top_p,
        stopSequences=list(validated.stop or []),
    )
    prompt = _messagesToPrompt(validated.messages)
    checkpointId = None if validated.model == "latest" else validated.model

    if validated.stream:

        def stream() -> Any:
            completionId = f"chatcmpl-{uuid4()}"
            created = int(time.time())
            for token in ChatContainer.getInferenceService().streamGenerate(
                prompt,
                options,
                checkpointId,
            ):
                chunk = ChatCompletionChunk(
                    id=completionId,
                    created=created,
                    model=validated.model,
                    choices=[{"index": 0, "delta": {"content": token}, "finish_reason": None}],
                )
                yield f"data: {json.dumps(chunk.toDict(), ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"

        return Response(
            stream_with_context(stream()),
            mimetype="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    output = ChatContainer.getInferenceService().generate(
        prompt,
        options,
        checkpointId,
    )
    response = ChatCompletionResponse(
        id=f"chatcmpl-{uuid4()}",
        created=int(time.time()),
        model=validated.model,
        choices=[
            {
                "index": 0,
                "message": {"role": "assistant", "content": output.completion},
                "finish_reason": "stop",
            }
        ],
        usage={
            "prompt_tokens": 0,
            "completion_tokens": output.generatedTokens,
            "total_tokens": output.generatedTokens,
        },
    )
    return jsonify(response.toDict())


@chatBlueprint.route("/sessions", methods=["GET"])
@requireAuth
def listSessions(user: AuthenticatedUser) -> Any:
    limit = _intArg("limit", 50, 1, 200)
    offset = _intArg("offset", 0, 0, None)
    sessions = ChatContainer.getChatRepository().findSessionsByUser(
        user.id,
        limit,
        offset,
    )
    return jsonify(
        [
            {
                "id": session.id,
                "title": session.title,
                "currentBranch": session.currentBranch,
                "messageCount": len(session.messages),
                "createdAt": session.createdAt.isoformat(),
                "updatedAt": session.updatedAt.isoformat(),
            }
            for session in sessions
        ]
    )


@chatBlueprint.route("/sessions", methods=["POST"])
@requireAuth
@validateInput(CreateSessionRequest)
def createSession(validated: CreateSessionRequest, user: AuthenticatedUser) -> Any:
    session = ChatContainer.getChatService().createSession(
        user.id,
        validated.title,
        validated.systemPrompt,
    )
    return jsonify(session.toDict()), 201


@chatBlueprint.route("/sessions/<sessionId>", methods=["GET"])
@requireAuth
def getSession(user: AuthenticatedUser, sessionId: str) -> Any:
    session = ChatContainer.getChatRepository().findSessionById(sessionId)
    if not session or session.userId != user.id:
        raise ResourceNotFoundError("Session")
    return jsonify(session.toDict())


@chatBlueprint.route("/sessions/<sessionId>", methods=["PATCH"])
@requireAuth
@validateInput(RenameSessionRequest)
def renameSession(
    validated: RenameSessionRequest,
    user: AuthenticatedUser,
    sessionId: str,
) -> Any:
    session = ChatContainer.getChatService().renameSession(
        sessionId,
        user.id,
        validated.title,
    )
    return jsonify(session.toDict())


@chatBlueprint.route("/sessions/<sessionId>", methods=["DELETE"])
@requireAuth
def deleteSession(user: AuthenticatedUser, sessionId: str) -> Any:
    ChatContainer.getChatRepository().deleteSession(sessionId, user.id)
    return "", 204


@chatBlueprint.route("/sessions/<sessionId>/messages", methods=["POST"])
@requireAuth
@validateInput(SendMessageRequest)
def sendMessage(
    validated: SendMessageRequest,
    user: AuthenticatedUser,
    sessionId: str,
) -> Any:
    result = ChatContainer.getChatService().sendMessage(
        sessionId=sessionId,
        userId=user.id,
        content=validated.content,
        options=validated.toOptions(),
        branch=validated.branch,
        checkpointId=validated.checkpointId,
    )
    if validated.stream:
        tokenIterator = cast("Iterator[str]", result)

        def stream() -> Any:
            for token in tokenIterator:
                yield f"data: {json.dumps({'type': 'token', 'content': token}, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"

        return Response(
            stream_with_context(stream()),
            mimetype="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    session = ChatContainer.getChatRepository().findSessionById(sessionId)
    if session is None:
        raise ResourceNotFoundError("Session")
    return jsonify(session.toDict()), 201


@chatBlueprint.route("/sessions/<sessionId>/fork", methods=["POST"])
@requireAuth
@validateInput(ForkSessionRequest)
def forkSession(
    validated: ForkSessionRequest,
    user: AuthenticatedUser,
    sessionId: str,
) -> Any:
    session = ChatContainer.getChatService().forkConversation(
        sessionId,
        validated.messageId,
        user.id,
        validated.title,
    )
    return jsonify(session.toDict()), 201


@chatBlueprint.route("/sessions/<sessionId>/export", methods=["GET"])
@requireAuth
def exportSession(user: AuthenticatedUser, sessionId: str) -> Any:
    session = ChatContainer.getChatRepository().findSessionById(sessionId)
    if not session or session.userId != user.id:
        raise ResourceNotFoundError("Session")
    exportFormat = request.args.get("format", "json")
    if exportFormat not in ("json", "markdown", "txt"):
        raise ValidationError(
            "Format d'export invalide",
            details={"format": exportFormat},
        )
    exportFormatLiteral = cast('Literal["json", "markdown", "txt"]', exportFormat)
    content = ChatContainer.getChatRepository().exportSession(
        sessionId,
        exportFormatLiteral,
    )
    mimeTypes = {
        "json": "application/json",
        "markdown": "text/markdown",
        "txt": "text/plain",
    }
    return Response(content, mimetype=mimeTypes[exportFormat])


def _intArg(
    name: str,
    default: int,
    minimum: int,
    maximum: int | None,
) -> int:
    rawValue = request.args.get(name)
    if rawValue is None or rawValue == "":
        return default
    try:
        value = int(rawValue)
    except ValueError:
        raise ValidationError(
            f"Parametre {name} invalide",
            details={"value": rawValue},
        ) from None
    if value < minimum or (maximum is not None and value > maximum):
        raise ValidationError(
            f"Parametre {name} hors bornes",
            details={"value": rawValue, "minimum": minimum, "maximum": maximum},
        )
    return value


__all__ = ["ChatContainer", "chatBlueprint"]
