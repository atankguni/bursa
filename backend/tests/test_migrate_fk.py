"""Migrating keeps child rows: on SQLite a table change rebuilds the table, which
with foreign keys on would cascade-delete every row referencing it."""

from pathlib import Path

import pytest
from sqlalchemy import Connection, text
from sqlalchemy.ext.asyncio import create_async_engine

from db import maintenance
from db import migrate as migrate_module
from db.migrate import ForeignKeyViolation, migrate

pytestmark = pytest.mark.skipif(
    "not __import__('database').engine.dialect.name == 'sqlite'")

BBCA = ("INSERT INTO stocks (ticker, name, tracked, created_at) "
        "VALUES ('BBCA', 'Bank Central Asia', 0, '2026-12-01')")
ARTICLE = ("INSERT INTO news_articles (id, source, url, title, published_at, fetched_at, "
           "topics, policy_kinds, world_events) VALUES ('a1', 'cnbc', 'https://x/1', "
           "'BBCA naik', '2026-12-01 00:00:00', '2026-12-01 00:00:00', ',', ',', ',')")


def _rebuild_news_articles(conn: Connection, target: str = "head") -> None:
    """What Alembic's batch mode does to change a table on SQLite."""
    ddl = conn.exec_driver_sql(
        "SELECT sql FROM sqlite_master WHERE name = 'news_articles'").scalar_one()
    conn.exec_driver_sql(ddl.replace("news_articles", "_new", 1))
    conn.exec_driver_sql("INSERT INTO _new SELECT * FROM news_articles")
    conn.exec_driver_sql("DROP TABLE news_articles")
    conn.exec_driver_sql("ALTER TABLE _new RENAME TO news_articles")


async def _migrated(tmp_path: Path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'm.db'}")
    maintenance.configure(engine)  # foreign keys on, as in the app
    await migrate(engine)
    async with engine.begin() as conn:
        await conn.execute(text(BBCA))
        await conn.execute(text(ARTICLE))
        await conn.execute(text("INSERT INTO news_mentions (article_id, ticker) "
                                "VALUES ('a1', 'BBCA')"))
    return engine


async def test_rebuild_keeps_children(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    engine = await _migrated(tmp_path)
    try:
        monkeypatch.setattr(migrate_module, "_upgrade", _rebuild_news_articles)
        await migrate(engine)
        async with engine.connect() as conn:
            assert (await conn.execute(text("SELECT count(*) FROM news_mentions"))).scalar() == 1
            # Switched back on for the app.
            assert (await conn.execute(text("PRAGMA foreign_keys"))).scalar() == 1
    finally:
        await engine.dispose()


async def test_a_migration_that_orphans_rows_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    engine = await _migrated(tmp_path)
    try:
        def drop_parent(conn: Connection, target: str = "head") -> None:
            conn.exec_driver_sql("DELETE FROM news_articles")

        monkeypatch.setattr(migrate_module, "_upgrade", drop_parent)
        with pytest.raises(ForeignKeyViolation):
            await migrate(engine)
        async with engine.connect() as conn:  # rolled back
            assert (await conn.execute(text("SELECT count(*) FROM news_articles"))).scalar() == 1
            assert (await conn.execute(text("PRAGMA foreign_keys"))).scalar() == 1
    finally:
        await engine.dispose()
