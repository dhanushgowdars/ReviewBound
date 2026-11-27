from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import re
from typing import Iterator

import psycopg
from psycopg import Connection

from api.config import DatabaseSettings
from api.models import MigrationResult


MIGRATION_DIRECTORY = Path(__file__).resolve().parent / "migrations"
MIGRATION_NAME = re.compile(r"^(?P<version>\d{4})_(?P<name>[a-z0-9_]+)\.sql$")
MIGRATION_LOCK_ID = 7_265_429_931


@dataclass(frozen=True)
class Migration:
    version: str
    name: str
    sql: str

    @property
    def checksum(self) -> str:
        return sha256(self.sql.encode("utf-8")).hexdigest()


def connect(
    dsn: str | None = None, *, autocommit: bool = False
) -> Connection:
    database_url = dsn or DatabaseSettings.from_environment().url
    return psycopg.connect(database_url, autocommit=autocommit)


def discover_migrations(directory: Path = MIGRATION_DIRECTORY) -> Iterator[Migration]:
    for path in sorted(directory.glob("*.sql")):
        match = MIGRATION_NAME.fullmatch(path.name)
        if match is None:
            raise ValueError(f"invalid migration filename: {path.name}")
        yield Migration(
            version=match.group("version"),
            name=match.group("name"),
            sql=path.read_text(encoding="utf-8"),
        )


def apply_migration(connection: Connection, migration: Migration) -> MigrationResult:
    with connection.transaction():
        connection.execute("SELECT pg_advisory_xact_lock(%s)", (MIGRATION_LOCK_ID,))
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version text PRIMARY KEY,
                name text NOT NULL,
                checksum char(64) NOT NULL,
                applied_at timestamptz NOT NULL DEFAULT clock_timestamp()
            )
            """
        )
        existing = connection.execute(
            "SELECT name, checksum FROM schema_migrations WHERE version = %s",
            (migration.version,),
        ).fetchone()
        if existing is not None:
            if existing != (migration.name, migration.checksum):
                raise RuntimeError(
                    f"migration {migration.version} is already applied with different content"
                )
            return MigrationResult(
                migration.version,
                migration.name,
                migration.checksum,
                "already_applied",
            )
        connection.execute(migration.sql)
        connection.execute(
            """
            INSERT INTO schema_migrations (version, name, checksum)
            VALUES (%s, %s, %s)
            """,
            (migration.version, migration.name, migration.checksum),
        )
    return MigrationResult(
        migration.version, migration.name, migration.checksum, "applied"
    )


def apply_migrations(dsn: str | None = None) -> list[MigrationResult]:
    with connect(dsn, autocommit=True) as connection:
        return [
            apply_migration(connection, migration)
            for migration in discover_migrations()
        ]
