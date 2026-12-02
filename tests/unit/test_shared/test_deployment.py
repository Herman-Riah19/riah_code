"""Deployment and observability unit tests."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from scripts.backup import BackupManager
from scripts.restore import RestoreManager

pytestmark = pytest.mark.unit


def test_backup_and_restore_round_trip(tmp_path: Path) -> None:
    dataDir = tmp_path / "data"
    backupDir = tmp_path / "backups"
    dataDir.mkdir()
    backupDir.mkdir()

    dbPath = dataDir / "app.db"
    with sqlite3.connect(dbPath) as conn:
        conn.execute("CREATE TABLE sample (value TEXT)")
        conn.execute("INSERT INTO sample VALUES ('ok')")

    backupManager = BackupManager(dataDir, backupDir)
    backupPath = backupManager.createBackup("test_backup")

    assert (backupPath / "manifest.json").is_file()
    assert (backupPath / "app.db").is_file()

    restoredDir = tmp_path / "restored"
    RestoreManager(backupDir, restoredDir).restore("test_backup")

    with sqlite3.connect(restoredDir / "app.db") as conn:
        value = conn.execute("SELECT value FROM sample").fetchone()
    assert value == ("ok",)
