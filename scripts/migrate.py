"""Lightweight versioned SQLite migration runner."""

from __future__ import annotations

import importlib
import inspect
import sqlite3
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Migration:
    version: str
    description: str
    up: Callable[[sqlite3.Connection], None]
    down: Callable[[sqlite3.Connection], None]


class BaseMigration(ABC):
    @property
    @abstractmethod
    def version(self) -> str:
        raise NotImplementedError

    @property
    @abstractmethod
    def description(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def up(self, conn: sqlite3.Connection) -> None:
        raise NotImplementedError

    @abstractmethod
    def down(self, conn: sqlite3.Connection) -> None:
        raise NotImplementedError


class MigrationRunner:
    def __init__(self, dbPath: Path, migrationsModule: str = "migrations") -> None:
        self._dbPath = dbPath
        self._migrationsModule = migrationsModule
        self._initSchemaTable()

    def _initSchemaTable(self) -> None:
        with sqlite3.connect(self._dbPath) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version TEXT PRIMARY KEY,
                    description TEXT,
                    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

    def getAppliedVersions(self) -> set[str]:
        with sqlite3.connect(self._dbPath) as conn:
            return {row[0] for row in conn.execute("SELECT version FROM schema_migrations")}

    def discoverMigrations(self) -> list[Migration]:
        module = importlib.import_module(self._migrationsModule)
        migrations: list[Migration] = []
        for _, obj in inspect.getmembers(module):
            if inspect.isclass(obj) and issubclass(obj, BaseMigration) and obj is not BaseMigration:
                migration = obj()
                migrations.append(
                    Migration(
                        version=migration.version,
                        description=migration.description,
                        up=migration.up,
                        down=migration.down,
                    )
                )
        return sorted(migrations, key=lambda item: item.version)

    def migrate(self, targetVersion: str | None = None) -> list[str]:
        applied = self.getAppliedVersions()
        pending = [
            migration
            for migration in self.discoverMigrations()
            if migration.version not in applied
            and (targetVersion is None or migration.version <= targetVersion)
        ]
        appliedVersions: list[str] = []
        with sqlite3.connect(self._dbPath) as conn:
            for migration in pending:
                migrationUp = migration.up
                if not callable(migrationUp):
                    raise TypeError("Migration up doit etre callable")
                migrationUp(conn)
                conn.execute(
                    "INSERT INTO schema_migrations (version, description) VALUES (?, ?)",
                    (migration.version, migration.description),
                )
                appliedVersions.append(migration.version)
        return appliedVersions
