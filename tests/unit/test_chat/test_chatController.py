"""Chat controller integration tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from apps.modules.chat.controllers.chatController import ChatContainer
from apps.modules.chat.repositories.chatRepository import ChatRepository
from apps.modules.model.models.generationModel import GenerationOptions
from apps.modules.model.services.inferenceService import GenerationOutput
from apps.modules.shared.config import Settings
from run import createApp


class FakeInferenceService:
    def generate(
        self,
        prompt: str,
        options: GenerationOptions,
        checkpointId: str | None = None,
    ) -> GenerationOutput:
        return GenerationOutput(
            prompt=prompt,
            completion="Bonjour",
            text="Bonjour",
            generatedTokens=1,
            checkpointId=checkpointId or "test-checkpoint",
        )


def test_send_message_returns_updated_session(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    chatRepository = ChatRepository(tmp_path / "chat")
    monkeypatch.setattr(ChatContainer, "_chatRepository", chatRepository)
    monkeypatch.setattr(ChatContainer, "_chatService", None)
    monkeypatch.setattr(ChatContainer, "_inferenceService", FakeInferenceService())
    settings = Settings(
        dataDir=tmp_path / "data",
        logsDir=tmp_path / "logs",
        checkpointDir=tmp_path / "checkpoints",
        corpusDir=tmp_path / "corpus",
        tokenizerDir=tmp_path / "tokenizer",
        chatHistoryDir=tmp_path / "chat",
    )
    client = createApp(settings).test_client()
    headers = {
        "Authorization": "Bearer dev-token",
        "Content-Type": "application/json",
    }

    created = client.post(
        "/api/chat/sessions",
        headers=headers,
        json={"title": "Test"},
    )
    sessionId = created.get_json()["id"]
    response = client.post(
        f"/api/chat/sessions/{sessionId}/messages",
        headers=headers,
        json={"content": "Salut", "stream": False},
    )

    assert response.status_code == 201
    payload = response.get_json()
    assert payload["id"] == sessionId
    assert [message["role"] for message in payload["messages"]] == [
        "user",
        "assistant",
    ]
    assert payload["messages"][-1]["content"] == "Bonjour"
