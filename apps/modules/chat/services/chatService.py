"""Chat orchestration and prompt construction."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime
from typing import Any

from apps.modules.shared.chatTemplate import buildChatPrompt
from apps.modules.shared.kernel.exceptions import ResourceNotFoundError

from ..models.chatModel import ChatMessage, ChatSession, GenerationOptions
from ..repositories.chatRepository import ChatRepository


class ChatService:
    def __init__(
        self,
        chatRepo: ChatRepository,
        inferenceService: Any,
        tokenizerRepo: Any | None = None,
        jobRepo: Any | None = None,
    ) -> None:
        del tokenizerRepo, jobRepo
        self._chatRepo = chatRepo
        self._inferenceService = inferenceService

    def createSession(
        self,
        userId: str,
        title: str | None = None,
        systemPrompt: str | None = None,
    ) -> ChatSession:
        session = ChatSession(
            userId=userId,
            title=title or f"Conversation {datetime.utcnow().strftime('%Y-%m-%d %H:%M')}",
            systemPrompt=systemPrompt or "Tu es un assistant IA utile et inoffensif.",
            branches={"main": []},
        )
        return self._chatRepo.saveSession(session)

    def sendMessage(
        self,
        sessionId: str,
        userId: str,
        content: str,
        options: GenerationOptions | None = None,
        branch: str | None = None,
        checkpointId: str | None = None,
    ) -> ChatMessage | Iterator[str]:
        session = self._chatRepo.findSessionById(sessionId)
        if not session or session.userId != userId:
            raise ResourceNotFoundError("Session")

        userMessage = ChatMessage(role="user", content=content)
        session = session.addMessage(userMessage, branch)
        self._chatRepo.saveSession(session)
        context = session.getContext(branch)
        prompt = self._buildPrompt(session.systemPrompt, context)
        generationOptions = options or GenerationOptions(stream=False)

        if generationOptions.stream:
            return self._streamResponse(
                session,
                branch or session.currentBranch,
                prompt,
                generationOptions,
                checkpointId,
            )

        output = self._inferenceService.generate(
            prompt,
            generationOptions,
            checkpointId,
        )
        assistantMessage = ChatMessage(
            role="assistant",
            content=output.completion,
            tokens=output.generatedTokens,
            generationOptions=generationOptions,
            checkpointId=checkpointId or output.checkpointId,
        )
        session = session.addMessage(assistantMessage, branch)
        self._chatRepo.saveSession(session)
        return assistantMessage

    def _buildPrompt(
        self,
        systemPrompt: str,
        messages: list[ChatMessage],
    ) -> str:
        """Build the same EOS-separated transcript as SFT and evaluation."""
        formatted = [{"role": message.role, "content": message.content} for message in messages]
        return buildChatPrompt(formatted, systemPrompt=systemPrompt)

    def _streamResponse(
        self,
        session: ChatSession,
        branch: str,
        prompt: str,
        options: GenerationOptions,
        checkpointId: str | None,
    ) -> Iterator[str]:
        fullResponse = ""
        for token in self._inferenceService.streamGenerate(
            prompt,
            options,
            checkpointId,
        ):
            fullResponse += token
            yield token

        assistantMessage = ChatMessage(
            role="assistant",
            content=fullResponse,
            generationOptions=options,
            checkpointId=checkpointId,
        )
        session = session.addMessage(assistantMessage, branch)
        self._chatRepo.saveSession(session)

    def forkConversation(
        self,
        sessionId: str,
        messageId: str,
        userId: str,
        title: str,
    ) -> ChatSession:
        return self._chatRepo.forkSession(
            sessionId,
            messageId,
            title,
            userId,
        )

    def renameSession(
        self,
        sessionId: str,
        userId: str,
        newTitle: str,
    ) -> ChatSession:
        session = self._chatRepo.findSessionById(sessionId)
        if not session or session.userId != userId:
            raise ResourceNotFoundError("Session")
        updated = ChatSession(
            id=session.id,
            userId=session.userId,
            title=newTitle,
            systemPrompt=session.systemPrompt,
            messages=session.messages,
            currentBranch=session.currentBranch,
            branches=session.branches,
            createdAt=session.createdAt,
            updatedAt=datetime.now(),
            metadata=session.metadata,
        )
        return self._chatRepo.saveSession(updated)


__all__ = ["ChatService"]
