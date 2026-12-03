from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from pathlib import Path
import uuid

import pytest
from sqlalchemy import insert, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.engine import URL

from app.db.base import Base
from app.db.session import create_database_engine
from app.models import ConstellationRecord, DreamRecord, Session, User  # noqa: F401


def test_sqlite_connections_enable_foreign_keys(tmp_path: Path) -> None:
    async def verify() -> None:
        engine = create_database_engine(f"sqlite+aiosqlite:///{tmp_path / 'foreign-keys.db'}")
        try:
            async with engine.connect() as connection:
                result = await connection.execute(text("PRAGMA foreign_keys"))
                assert result.scalar_one() == 1
        finally:
            await engine.dispose()

    asyncio.run(verify())


def test_alembic_initial_migration_creates_tables_and_ownership_indexes(tmp_path: Path) -> None:
    from alembic import command
    from alembic.config import Config

    project_root = Path(__file__).resolve().parents[2]
    config = Config(str(project_root / "backend" / "alembic.ini"))
    database_path = tmp_path / "migration.db"
    config.set_main_option("sqlalchemy.url", f"sqlite:///{database_path.as_posix()}")
    command.upgrade(config, "head")

    from sqlalchemy import create_engine

    engine = create_engine(f"sqlite:///{database_path.as_posix()}")
    try:
        inspector = inspect(engine)
        assert {"users", "sessions", "constellation_records", "dream_records"}.issubset(
            set(inspector.get_table_names())
        )
        assert {"users", "sessions", "constellation_records", "dream_records"}.issubset(
            set(Base.metadata.tables)
        )
        for table in ("constellation_records", "dream_records"):
            indexed_columns = [
                index["column_names"]
                for index in inspector.get_indexes(table)
                if index["column_names"] == ["user_id", "created_at", "id"]
            ]
            assert indexed_columns
    finally:
        engine.dispose()

    async def reject_orphan_record() -> None:
        async_engine = create_database_engine(
            URL.create("sqlite+aiosqlite", database=str(database_path)).render_as_string(
                hide_password=False
            )
        )
        try:
            async with async_engine.begin() as connection:
                with pytest.raises(IntegrityError):
                    await connection.execute(
                        insert(ConstellationRecord).values(
                            id=str(uuid.uuid4()),
                            user_id=str(uuid.uuid4()),
                            created_at=datetime.now(UTC),
                            result_json="{}",
                        )
                    )
        finally:
            await async_engine.dispose()

    asyncio.run(reject_orphan_record())
