"""
models.py
---------
Every table, registered on `Base.metadata` (Alembic, the schema check and the
processes import this before the first query). The tables live with their
feature, in `<feature>/models.py`:

  accounts   users, sessions, invites, password resets, 2FA, settings, sign-in failures
  market     stocks, indices, bars, quotes, fundamentals, profiles, dividends, splits,
             per-stock sync state
  signals    rating snapshots (the live track record)
  portfolio  watchlist, transactions
  news       headlines from RSS feeds and the stocks they mention
  macro      commodity, currency and rate values (economy indicators)
  alerts     alerts, alert events, last-seen ratings
  advisor    the AI's buy / hold / sell views, for the track record
  assistant  chats, messages, daily usage
  system     the worker's heartbeat, scheduled jobs, worker tasks, data versions

Conventions
  * Stocks are referenced by code with ON UPDATE CASCADE: when IDX renames a
    code, updating `stocks.ticker` updates every table.
  * Points in time are `UTCDateTime` (aware UTC in Python); market days are `Date`.
  * Value sets are CHECK constraints generated from the `Literal`s in each feature's `schemas.py`.
  * Numbers use `Double` (8-byte): a 4-byte float would round large IDR figures.
    Doubles are exact for whole rupiah up to 9e15.
  * Composite natural keys instead of surrogate ids where rows are identified by
    them (bars, dividends, splits, memberships); `WITHOUT ROWID` on SQLite for the
    big bar tables, so rows are stored in key order with no extra index.
  * Tables without a natural key have a UUIDv7 primary key stored as text
    (`id_column()`): random, so ids can't be guessed or counted, and time-ordered,
    so rows sort in the order they were made.
Column helpers shared by the features: db/columns.py.
"""

from accounts import models as accounts
from advisor import models as advisor
from alerts import models as alerts
from assistant import models as assistant
from database import Base
from macro import models as macro
from market import models as market
from news import models as news
from portfolio import models as portfolio
from signals import models as signals
from system import models as system

# Base.metadata with every feature's tables loaded.
metadata = Base.metadata

__all__ = [
    "accounts", "advisor", "alerts", "assistant", "macro", "market", "metadata", "news",
    "portfolio", "signals", "system",
]
