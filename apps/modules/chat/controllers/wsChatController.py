"""WebSocket chat streaming controller."""

from __future__ import annotations

import json
from typing import Protocol

from flask_sock import Sock  # type: ignore[import-untyped]

from apps.modules.model.models.generationModel import GenerationOptions as ModelOptions
from apps.modules.shared.decorators.auth import _validateToken

from ..models.chatModel import ChatMessage, GenerationOptions
from .chatController import ChatContainer


class _WebSocket(Protocol):
    """Minimal flask-sock connection contract."""

    def receive(self) -> str | None: ...

    def send(self, data: str) -> None: ...


chatSock = Sock()


@chatSock.route("/ws/chat")
def wsChat(ws: _WebSocket) -> None:
    try:
        while True:
            rawMessage = ws.receive()
            if not rawMessage:
                break
            message = json.loads(rawMessage)
            if message.get("type") == "ping":
                ws.send(json.dumps({"type": "pong"}))
                continue
            if message.get("type") != "chat":
                ws.send(json.dumps({"type": "error", "message": "Type de message invalide"}))
                continue

            token = message.get("token")
            user = _validateToken(token) if isinstance(token, str) else None
            if user is None:
                ws.send(json.dumps({"type": "error", "message": "Authentification requise"}))
                continue

            sessionId = message.get("sessionId")
            content = str(message.get("content", "")).strip()
            if not content:
                ws.send(json.dumps({"type": "error", "message": "Contenu requis"}))
                continue

            if sessionId:
                session = ChatContainer.getChatRepository().findSessionById(str(sessionId))
                if not session or session.userId != user.id:
                    ws.send(json.dumps({"type": "error", "message": "Session introuvable"}))
                    continue
            else:
                session = ChatContainer.getChatService().createSession(user.id)

            optionsPayload = message.get("options", {})
            if not isinstance(optionsPayload, dict):
                optionsPayload = {}
            options = GenerationOptions(
                maxTokens=int(optionsPayload.get("maxTokens", 512)),
                temperature=float(optionsPayload.get("temperature", 0.7)),
                topK=optionsPayload.get("topK", 50),
                topP=float(optionsPayload.get("topP", 0.9)),
                repetitionPenalty=float(optionsPayload.get("repetitionPenalty", 1.1)),
                stopSequences=list(optionsPayload.get("stopSequences", [])),
                seed=optionsPayload.get("seed"),
                stream=True,
            )
            checkpointId = message.get("checkpointId")
            userMessage = ChatMessage(role="user", content=content)
            session = session.addMessage(userMessage)
            prompt = ChatContainer.getChatService()._buildPrompt(
                session.systemPrompt,
                session.getContext(),
            )
            ws.send(
                json.dumps(
                    {
                        "type": "start",
                        "messageId": userMessage.id,
                        "sessionId": session.id,
                    },
                    ensure_ascii=False,
                )
            )

            fullResponse = ""
            modelOptions = ModelOptions(
                maxTokens=options.maxTokens,
                temperature=options.temperature,
                topK=options.topK,
                topP=options.topP,
                repetitionPenalty=options.repetitionPenalty,
                stopSequences=list(options.stopSequences),
                seed=options.seed,
            )
            for tokenDelta in ChatContainer.getInferenceService().streamGenerate(
                prompt,
                modelOptions,
                checkpointId if isinstance(checkpointId, str) else None,
            ):
                fullResponse += tokenDelta
                ws.send(
                    json.dumps(
                        {"type": "token", "content": tokenDelta},
                        ensure_ascii=False,
                    )
                )

            assistantMessage = ChatMessage(
                role="assistant",
                content=fullResponse,
                generationOptions=options,
                checkpointId=checkpointId if isinstance(checkpointId, str) else None,
            )
            session = session.addMessage(assistantMessage)
            ChatContainer.getChatRepository().saveSession(session)
            ws.send(
                json.dumps(
                    {
                        "type": "end",
                        "messageId": assistantMessage.id,
                        "usage": {
                            "completion_tokens": len(fullResponse.split()),
                            "total_tokens": len(fullResponse.split()),
                        },
                    },
                    ensure_ascii=False,
                )
            )
    except (json.JSONDecodeError, KeyError, ValueError) as error:
        ws.send(json.dumps({"type": "error", "message": str(error)}, ensure_ascii=False))


__all__ = ["chatSock", "wsChat"]
