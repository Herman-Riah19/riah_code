"""Restore a Riah Code backup into a data directory."""

from __future__ import annotations

import json
import shutil
from pathlib import Path


class RestoreManager:
    def __init__(self, backupDir: Path, dataDir: Path) -> None:
        self._backupDir = backupDir
        self._dataDir = dataDir

    def restore(self, backupName: str) -> Path:
        backupPath = self._backupDir / backupName
        if not backupPath.is_dir():
            raise FileNotFoundError(f"Backup introuvable: {backupName}")

        manifestPath = backupPath / "manifest.json"
        if not manifestPath.is_file():
            raise ValueError("Le backup ne contient pas manifest.json")
        json.loads(manifestPath.read_text(encoding="utf-8"))

        self._dataDir.mkdir(parents=True, exist_ok=True)
        for db in backupPath.rglob("*.sqlite"):
            rel = db.relative_to(backupPath)
            dest = self._dataDir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(db, dest)

        appDb = backupPath / "app.db"
        if appDb.exists():
            shutil.copy2(appDb, self._dataDir / "app.db")

        tokenizerBackup = backupPath / "tokenizer"
        if tokenizerBackup.exists():
            tokenizerDest = self._dataDir / "tokenizer"
            if tokenizerDest.exists():
                shutil.rmtree(tokenizerDest)
            shutil.copytree(tokenizerBackup, tokenizerDest)

        corpusIndex = backupPath / "corpus_index.sqlite"
        if corpusIndex.exists():
            corpusDest = self._dataDir / "corpus"
            corpusDest.mkdir(parents=True, exist_ok=True)
            shutil.copy2(corpusIndex, corpusDest / "corpus_index.sqlite")

        return self._dataDir
