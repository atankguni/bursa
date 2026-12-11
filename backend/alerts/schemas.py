"""
alerts/schemas.py
-----------------
API models (Pydantic) for alerts.
"""

from datetime import datetime
from typing import Literal

from pydantic import ConfigDict

from schemas import Schema, StockCode

# --------------------------------------------------------------------------- #
# Alerts
# --------------------------------------------------------------------------- #

AlertType = Literal[
    "price_above", "price_below", "pct_change", "rating_change",
    # Expected dividend: threshold = days ahead of the (estimated) cum date, default 3.
    "dividend_soon",
    # A headline about a company event (results, dividend, rights issue, buyback,
    # suspension, corporate action, AGM) mentions the stock (news/sync.py).
    "company_news",
    # A big move in an indicator linked to the stock (macro/indicators.py): threshold =
    # % move, default 5; rates and inflation alert on a 0.25-point change.
    "macro_move",
    # A new government-policy headline about the stock's part of the market (its
    # themes, news/policy.py) or naming it. One event per headline per user.
    "policy_news",
]


class AlertIn(Schema):
    ticker: StockCode
    type: AlertType
    threshold: float | None = None


class PolicyForMineOut(Schema):
    """Policy alerts added for the user's holdings and watchlist."""

    created: list[str]  # tickers that got one now
    already: int  # stocks that had one (on or paused)


class AlertOut(Schema):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticker: str
    type: AlertType
    threshold: float | None = None
    active: bool
    last_triggered_at: datetime | None = None
    created_at: datetime


class AlertEventOut(Schema):
    model_config = ConfigDict(from_attributes=True)

    id: int
    alert_id: int
    ticker: str
    triggered_at: datetime
    value: float | None = None
    message: str


class NotificationStatusOut(Schema):
    """Which out-of-app channels are configured (and whether a test was delivered)."""

    telegram: bool
    delivered: bool | None = None
