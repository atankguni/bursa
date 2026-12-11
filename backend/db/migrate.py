"""
Schema migrations (Alembic), run on startup by `database.init_db()`.

Migration scripts live in `migrations/versions/`. After changing a feature's `models.py`,
create one with `alembic revision --autogenerate -m "..."` (from `backend/`),
review it, and commit it; every database is upgraded on its next start.

The migrations were squashed into one baseline on 2026-12-11 (when the ids became
UUIDs). A database from before that is converted (copied into a fresh one) with
scripts/convert_db.py.
"""

import asyncio
import logging
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Connection, inspect, text
from sqlalchemy.ext.asyncio import AsyncEngine

log = logging.getLogger("bursa.db")

_INI = Path(__file__).resolve().parents[1] / "alembic.ini"


class OutdatedDatabase(RuntimeError):
    """The database predates the migration squash; it needs converting."""


def alembic_config(connection: Connection | None = None) -> Config:
    cfg = Config(str(_INI))
    if connection is not None:
        cfg.attributes["connection"] = connection
    return cfg


class ForeignKeyViolation(RuntimeError):
    """A migration left rows pointing at rows that don't exist."""


async def migrate(engine: AsyncEngine, target: str = "head") -> None:
    """Upgrade the database to `target` (the latest migration by default).

    On SQLite, foreign keys are switched off while migrating. Changing a table there
    means rebuilding it (copy, drop, rename), and with foreign keys on, dropping a
    table deletes its rows first, cascading to every table that references it (a
    rebuild of `news_articles` would empty `news_mentions`). The switch only works
    outside a transaction, so it's set before the migration's transaction starts,
    checked afterwards and switched back on."""
    async with engine.connect() as conn:
        sqlite = conn.dialect.name == "sqlite"
        if sqlite:
            await conn.exec_driver_sql("PRAGMA foreign_keys=OFF")
            await conn.commit()
        try:
            await conn.run_sync(_upgrade, target)
            if sqlite:
                broken = (await conn.exec_driver_sql("PRAGMA foreign_key_check")).all()
                if broken:
                    await conn.rollback()
                    raise ForeignKeyViolation(
                        f"Migration left {len(broken)} row(s) with a missing parent, "
                        f"e.g. {broken[0]}. Restore the backup taken before upgrading."
                    )
            await conn.commit()
        finally:
            if sqlite:
                await conn.exec_driver_sql("PRAGMA foreign_keys=ON")
                await conn.commit()


def _is_current(conn: Connection) -> bool:
    cfg = alembic_config(conn)
    head = ScriptDirectory.from_config(cfg).get_current_head()
    if "alembic_version" not in inspect(conn).get_table_names():
        return False
    current = conn.execute(text("SELECT version_num FROM alembic_version")).scalars().all()
    return list(current) == [head]


async def wait_until_current(engine: AsyncEngine, timeout: float = 600) -> None:
    """Wait for another process (prepare.py, before the API) to migrate. Raises
    TimeoutError if the schema isn't at the latest revision within `timeout` s."""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    waited = False
    while True:
        async with engine.connect() as conn:
            if await conn.run_sync(_is_current):
                return
        if loop.time() > deadline:
            raise TimeoutError("The database schema isn't up to date; run prepare.py")
        if not waited:
            log.info("Waiting for the database to be migrated (prepare.py)…")
            waited = True
        await asyncio.sleep(2)


def _upgrade(conn: Connection, target: str = "head") -> None:
    cfg = alembic_config(conn)
    tables = set(inspect(conn).get_table_names())
    known = {s.revision for s in ScriptDirectory.from_config(cfg).walk_revisions()}
    current: list[str] = (
        list(conn.execute(text("SELECT version_num FROM alembic_version")).scalars())
        if "alembic_version" in tables
        else []
    )
    if (tables - {"alembic_version"} and not current) or set(current) - known:
        raise OutdatedDatabase(
            "This database was made by an older Bursa version whose schema can't be "
            "upgraded in place. Convert it first: "
            "python scripts/convert_db.py <old.db> <new.db> (see docs/development.md)."
        )
    command.upgrade(cfg, target)
