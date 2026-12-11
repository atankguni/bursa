"""
db/columns.py
-------------
Column definitions the feature models share: the UUID primary key, references to
a stock and to a user, and created / updated timestamps.
"""

from datetime import datetime
from uuid import uuid7

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from clock import utcnow
from db.types import UTCDateTime


def new_id() -> str:
    """A new primary key: a UUIDv7 as text. Random, so ids can't be guessed or
    counted; time-ordered (the first 48 bits are the creation time in ms), so rows
    sort in the order they were made and the index stays compact."""
    return str(uuid7())


def id_column() -> Mapped[str]:
    """The primary key of a table without a natural key."""
    return mapped_column(String(36), primary_key=True, default=new_id)


def stock_fk(*, primary_key: bool = False, index: bool = False) -> Mapped[str]:
    """A stock code column referencing `stocks.ticker` (follows renames, deleted with it)."""
    return mapped_column(
        String(12),
        ForeignKey("stocks.ticker", ondelete="CASCADE", onupdate="CASCADE"),
        primary_key=primary_key,
        index=index,
        nullable=False,
    )


def user_fk(*, primary_key: bool = False, index: bool = False) -> Mapped[str]:
    return mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=primary_key,
        index=index,
        nullable=False,
    )


def created_at_column() -> Mapped[datetime]:
    return mapped_column(UTCDateTime, default=utcnow, nullable=False)


def updated_at_column() -> Mapped[datetime]:
    return mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow, nullable=False)

