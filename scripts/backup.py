"""Create consistent local backups of Riah Code data."""

from __future__ import annotations

import json
import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path


class BackupManager:
    def __init__(self, dataDir: Path, backupDir: Path) -> None:
        self._dataDir = dataDir
        self._backupDir = backupDir

    def createBackup(self, name: str | None = None) -> Path:
        timestamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
        backupName = name or f"backup_{timestamp}"
        backupPath = self._backupDir / backupName
        backupPath.mkdir(parents=True, exist_ok=False)

        for db in self._dataDir.rglob("*.sqlite"):
            rel = db.relative_to(self._dataDir)
            dest = backupPath / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            self._backupSqlite(db, dest)

        appDb = self._dataDir / "app.db"
        if appDb.exists():
            self._backupSqlite(appDb, backupPath / "app.db")

        checkpointsDir = self._dataDir / "checkpoints"
        if checkpointsDir.exists():
            metaDir = backupPath / "checkpoints_meta"
            metaDir.mkdir()
            for ckpt in checkpointsDir.glob("*.pt"):
                meta = {"name": ckpt.name, "sizeBytes": ckpt.stat().st_size}
                (metaDir / f"{ckpt.stem}.json").write_text(
                    json.dumps(meta),
                    encoding="utf-8",
                )

        tokenizerDir = self._dataDir / "tokenizer"
        if tokenizerDir.exists():
            shutil.copytree(tokenizerDir, backupPath / "tokenizer")

        corpusIndex = self._dataDir / "corpus" / "corpus_index.sqlite"
        if corpusIndex.exists():
            shutil.copy2(corpusIndex, backupPath / "corpus_index.sqlite")

        manifest = {
            "createdAt": datetime.now(UTC).isoformat(),
            "version": "1.0",
            "dataDir": str(self._dataDir),
            "includes": ["sqlite", "tokenizer", "checkpoint_meta", "corpus_index"],
        }
        (backupPath / "manifest.json").write_text(
            json.dumps(manifest),
            encoding="utf-8",
        )
        return backupPath

    def _backupSqlite(self, src: Path, dest: Path) -> None:
        srcConn = sqlite3.connect(src)
        destConn = sqlite3.connect(dest)
        try:
            srcConn.backup(destConn)
        finally:
            srcConn.close()
            destConn.close()
