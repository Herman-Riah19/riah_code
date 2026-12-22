"""SQLite persistence for chat sessions and branches."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Literal

from apps.modules.shared.kernel.exceptions import ResourceNotFoundError

from ..models.chatModel import ChatMessage, ChatSession, GenerationOptions


class ChatRepository:
    def __init__(self, baseDir: Path) -> None:
        self._baseDir = baseDir
        self._baseDir.mkdir(parents=True, exist_ok=True)
        self._sessionsDb = baseDir / "chat_sessions.sqlite"
        self._initDb()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._sessionsDb, timeout=30.0)
        connection.row_factory = sqlite3.Row
        return connection

    def _initDb(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_sessions (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    system_prompt TEXT NOT NULL,
                    messages TEXT NOT NULL,
                    current_branch TEXT NOT NULL,
                    branches TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    metadata TEXT NOT NULL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_chat_sessions_user_updated "
                "ON chat_sessions(user_id, updated_at DESC)"
            )

    def saveSession(self, session: ChatSession) -> ChatSession:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO chat_sessions (
                    id, user_id, title, system_prompt, messages, current_branch,
                    branches, created_at, updated_at, metadata
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    title=excluded.title,
                    system_prompt=excluded.system_prompt,
                    messages=excluded.messages,
                    current_branch=excluded.current_branch,
                    branches=excluded.branches,
                    updated_at=excluded.updated_at,
                    metadata=excluded.metadata
                """,
                (
                    session.id,
                    session.userId,
                    session.title,
                    session.systemPrompt,
                    json.dumps([message.toDict() for message in session.messages]),
                    session.currentBranch,
                    json.dumps(
                        {
                            name: [message.toDict() for message in messages]
                            for name, messages in session.branches.items()
                        }
                    ),
                    session.createdAt.isoformat(),
                    session.updatedAt.isoformat(),
                    json.dumps(session.metadata),
                ),
            )
        return session

    def findSessionById(self, sessionId: str) -> ChatSession | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM chat_sessions WHERE id = ?",
                (sessionId,),
            ).fetchone()
        return self._rowToSession(row) if row else None

    def findSessionsByUser(
        self,
        userId: str,
        limit: int = 50,
        offset: int = 0,
    ) -> list[ChatSession]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT * FROM chat_sessions
                WHERE user_id = ?
                ORDER BY updated_at DESC
                LIMIT ? OFFSET ?
                """,
                (userId, limit, offset),
            ).fetchall()
        return [self._rowToSession(row) for row in rows]

    def deleteSession(self, sessionId: str, userId: str) -> bool:
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM chat_sessions WHERE id = ? AND user_id = ?",
                (sessionId, userId),
            )
        return cursor.rowcount > 0

    def forkSession(
        self,
        sessionId: str,
        forkPointMessageId: str,
        newTitle: str,
        userId: str,
    ) -> ChatSession:
        session = self.findSessionById(sessionId)
        if not session or session.userId != userId:
            raise ResourceNotFoundError("Session")

        sourceMessages = session.branches.get(session.currentBranch, session.messages)
        forkIndex = next(
            (
                index
                for index, message in enumerate(sourceMessages)
                if message.id == forkPointMessageId
            ),
            -1,
        )
        if forkIndex < 0:
            raise ResourceNotFoundError("Message")

        forkMessages = list(sourceMessages[: forkIndex + 1])
        forked = ChatSession(
            userId=userId,
            title=newTitle,
            systemPrompt=session.systemPrompt,
            messages=forkMessages,
            currentBranch="main",
            branches={"main": forkMessages},
            metadata={"forkedFrom": session.id, "forkPoint": forkPointMessageId},
        )
        return self.saveSession(forked)

    def exportSession(
        self,
        sessionId: str,
        format: Literal["json", "markdown", "txt"] = "json",
    ) -> str:
        session = self.findSessionById(sessionId)
        if not session:
            raise ResourceNotFoundError("Session")
        if format == "json":
            return json.dumps(session.toDict(), ensure_ascii=False, indent=2)
        if format == "markdown":
            lines = [f"# {session.title}", "", f"*System:* {session.systemPrompt}", ""]
            for message in session.messages:
                lines.append(f"## {message.role}")
                lines.append(message.content)
                lines.append("")
            return "\n".join(lines)
        lines = [session.title, f"System: {session.systemPrompt}", ""]
        for message in session.messages:
            lines.append(f"{message.role}: {message.content}")
        return "\n".join(lines)

    @staticmethod
    def _rowToSession(row: sqlite3.Row) -> ChatSession:
        messages = [ChatRepository._messageFromDict(value) for value in json.loads(row["messages"])]
        branches = {
            name: [ChatRepository._messageFromDict(value) for value in values]
            for name, values in json.loads(row["branches"]).items()
        }
        if not branches:
            branches = {"main": messages}
        return ChatSession(
            id=row["id"],
            userId=row["user_id"],
            title=row["title"],
            systemPrompt=row["system_prompt"],
            messages=messages,
            currentBranch=row["current_branch"],
            branches=branches,
            createdAt=datetime.fromisoformat(row["created_at"]),
            updatedAt=datetime.fromisoformat(row["updated_at"]),
            metadata=json.loads(row["metadata"]),
        )

    @staticmethod
    def _messageFromDict(value: dict[str, object]) -> ChatMessage:
        timestampValue = value.get("timestamp")
        timestamp = (
            datetime.fromisoformat(str(timestampValue)) if timestampValue else datetime.now()
        )
        rawOptions = value.get("generationOptions")
        options = None
        if isinstance(rawOptions, dict):
            options = GenerationOptions(
                maxTokens=int(rawOptions.get("maxTokens", 512)),
                temperature=float(rawOptions.get("temperature", 0.7)),
                topK=(int(rawOptions["topK"]) if rawOptions.get("topK") is not None else None),
                topP=float(rawOptions.get("topP", 0.9)),
                repetitionPenalty=float(rawOptions.get("repetitionPenalty", 1.1)),
                stopSequences=list(rawOptions.get("stopSequences", [])),
                seed=(int(rawOptions["seed"]) if rawOptions.get("seed") is not None else None),
                stream=bool(rawOptions.get("stream", True)),
            )
        rawRole = value.get("role", "user")
        role: Literal["system", "user", "assistant"]
        if rawRole == "system":
            role = "system"
        elif rawRole == "assistant":
            role = "assistant"
        else:
            role = "user"
        rawTokens = value.get("tokens")
        tokens = int(rawTokens) if isinstance(rawTokens, (int, str)) else None
        rawMetadata = value.get("metadata")
        metadata = (
            {str(key): item for key, item in rawMetadata.items()}
            if isinstance(rawMetadata, dict)
            else {}
        )
        return ChatMessage(
            id=str(value.get("id", "")),
            role=role,
            content=str(value.get("content", "")),
            timestamp=timestamp,
            tokens=tokens,
            generationOptions=options,
            checkpointId=(
                str(value["checkpointId"]) if value.get("checkpointId") is not None else None
            ),
            parentId=str(value["parentId"]) if value.get("parentId") else None,
            metadata=metadata,
        )


__all__ = ["ChatRepository"]
