"""
scripts/convert_db.py
---------------------
Copy a SQLite database from before the 2026-12-11 migration squash, when the
integer ids became UUIDv7 text ids, into a new database with the current schema.
The old file is only read.

    python scripts/convert_db.py data/bursa.db data/bursa.new.db

Stop the API and the worker first (so the old file doesn't change during the copy),
then swap the files: keep the old one as a backup until the new one looks right.

What changes on the way:
* every integer id becomes a UUIDv7, given in the order of the old ids, so rows keep
  their order; the columns that point at them (user_id, chat_id, ...) follow;
* columns the old database didn't have yet get their default.

The old database must be from after the 2026-10-23 squash; an older one is converted
with the version of this script from before 2026-12-11 first.
"""

import argparse
import asyncio
import sqlite3
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import Column, Table  # noqa: E402
from sqlalchemy.dialects import sqlite as sqlite_dialect  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402

import models  # noqa: E402, F401  # pyright: ignore[reportUnusedImport]  (all tables)
from database import Base  # noqa: E402
from db.columns import new_id  # noqa: E402
from db.migrate import migrate  # noqa: E402

DIALECT = sqlite_dialect.dialect()  # pyright: ignore[reportUnknownMemberType]
FIRST_SQUASHED = "20261023_073546"  # the 2026-10-23 baseline: older needs the old script


def columns(con: sqlite3.Connection, schema: str, table: str) -> list[str]:
    return [r[1] for r in con.execute(f"PRAGMA {schema}.table_info({table})")]


def has_text_id(table: Table) -> bool:
    """A table whose key became a UUIDv7 (`id_column()`)."""
    id_ = table.c.get("id")
    return id_ is not None and id_.primary_key and id_.default is not None \
        and id_.type.python_type is str


def id_target(column: Column[Any]) -> str | None:
    """The table whose id `column` points at, if it's one that became a UUIDv7."""
    for fk in column.foreign_keys:
        if fk.column.name == "id" and has_text_id(fk.column.table):
            return fk.column.table.name
    return None


def default_of(column: Column[Any]) -> Callable[[], Any] | None:
    """The stored value of a column's default, for a column the old database lacks.
    None when the database fills it in (server default) or it may stay NULL."""
    if column.server_default is not None or column.default is None:
        if column.nullable or column.server_default is not None:
            return None
        raise SystemExit(f"{column.table.name}.{column.name} is new and has no default")
    arg = getattr(column.default, "arg", None)
    process = column.type.dialect_impl(DIALECT).bind_processor(DIALECT)

    def value() -> Any:
        v = arg(None) if callable(arg) else arg
        return process(v) if process else v

    return value


def copy_table(con: sqlite3.Connection, table: Table, ids: dict[str, dict[int, str]]) -> None:
    name = table.name
    old = set(columns(con, "old", name))
    cols = [c.name for c in table.columns if c.name in old]
    filled = {c.name: f for c in table.columns if c.name not in old
              if (f := default_of(c)) is not None}
    mapped = {c.name: t for c in table.columns if c.name in old if (t := id_target(c))}
    new_key = has_text_id(table)
    if not (filled or mapped or new_key):  # nothing to change: copy inside SQLite
        listed = ", ".join(cols)
        con.execute(f"INSERT INTO main.{name} ({listed}) SELECT {listed} FROM old.{name}")
        return

    order = " ORDER BY id" if new_key else ""
    rows = con.execute(f"SELECT {', '.join(cols)} FROM old.{name}{order}").fetchall()
    if new_key:
        ids[name] = {row[cols.index("id")]: new_id() for row in rows}
    out_cols = cols + list(filled)
    out: list[list[Any]] = []
    for row in rows:
        values = list(row)
        for i, col in enumerate(cols):
            if col == "id" and new_key:
                values[i] = ids[name][values[i]]
            elif col in mapped and values[i] is not None:
                target = ids[mapped[col]]
                if values[i] not in target:  # points at a row that's gone
                    if not table.c[col].nullable:
                        raise SystemExit(f"{name}.{col}={values[i]} has no parent row")
                    values[i] = None
                else:
                    values[i] = target[values[i]]
        out.append(values + [f() for f in filled.values()])
    marks = ", ".join("?" * len(out_cols))
    con.executemany(f"INSERT INTO main.{name} ({', '.join(out_cols)}) VALUES ({marks})", out)


def report(con: sqlite3.Connection, tables: list[Table]) -> None:
    bad = False
    for table in tables:
        a = con.execute(f"SELECT count(*) FROM old.{table.name}").fetchone()[0]
        b = con.execute(f"SELECT count(*) FROM main.{table.name}").fetchone()[0]
        bad |= a != b
        print(f"  {table.name:26} {a:>10} -> {b:<10}{'' if a == b else '  MISMATCH'}")
    problems = con.execute("PRAGMA main.foreign_key_check").fetchall()
    integrity = con.execute("PRAGMA main.integrity_check").fetchone()[0]
    print(f"  foreign key problems: {len(problems)}; integrity: {integrity}")
    if bad or problems or integrity != "ok":
        raise SystemExit("Conversion check failed; the new database is incomplete.")


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[1])
    parser.add_argument("old", type=Path, help="database from before 2026-12-11")
    parser.add_argument("new", type=Path, help="file to create (must not exist)")
    args = parser.parse_args()
    old: Path = args.old.resolve()
    new: Path = args.new.resolve()
    if not old.is_file():
        raise SystemExit(f"{old} not found")
    if new.exists():
        raise SystemExit(f"{new} already exists")

    with sqlite3.connect(f"file:{old}?mode=ro", uri=True) as src:
        version = src.execute("SELECT version_num FROM alembic_version").fetchone()[0]
    if version < FIRST_SQUASHED:
        raise SystemExit(f"{old} is from before 2026-10-23 ({version}); see the docstring.")

    print(f"Creating {new.name} with the current schema…")
    engine = create_async_engine(f"sqlite+aiosqlite:///{new}")
    asyncio.run(migrate(engine))
    asyncio.run(engine.dispose())

    con = sqlite3.connect(new, isolation_level=None)
    try:
        con.execute("PRAGMA foreign_keys=OFF")
        con.execute(f"ATTACH 'file:{old}?mode=ro' AS old")
        present = {r[0] for r in con.execute("SELECT name FROM old.sqlite_master")}
        tables = [t for t in Base.metadata.sorted_tables if t.name in present]
        print(f"Copying {len(tables)} tables from {old.name} (version {version})…")
        con.execute("BEGIN")
        ids: dict[str, dict[int, str]] = {}
        for table in tables:
            copy_table(con, table, ids)
        con.execute("COMMIT")
        report(con, tables)
        con.execute("DETACH old")
        con.execute("VACUUM")
    except BaseException:
        con.close()
        new.unlink(missing_ok=True)
        raise
    con.close()
    print(f"Done. Stop the app, then move {new.name} to {old.name} (keep the old one until "
          "the app looks right).")


if __name__ == "__main__":
    main()
