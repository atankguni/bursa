"""
advisor/schemas.py
------------------
The AI's second opinion on one stock (buy / hold / sell with reasons, risks and
sources), the facts it was given, the exposure check, and the track record.
"""

from datetime import date, datetime
from typing import Literal, TypeIs, get_args

from schemas import InvestingStyle, Schema
from signals.schemas import Rating, Strength

View = Literal["buy", "hold", "sell"]
Confidence = Literal["low", "medium", "high"]
SourceKind = Literal["rating", "price", "news", "policy", "macro", "world"]
Position = Literal["held", "watchlist", "none"]
Lean = Literal["positive", "negative", "mixed", "quiet"]

_VIEWS: frozenset[str] = frozenset(get_args(View))
_CONFIDENCE: frozenset[str] = frozenset(get_args(Confidence))


def is_view(value: str) -> TypeIs[View]:
    return value in _VIEWS


def is_confidence(value: str) -> TypeIs[Confidence]:
    return value in _CONFIDENCE


class AdviceSource(Schema):
    """One fact the AI was given, cited by `id` (R, P, N1, G1, M-oil, W-war…)."""

    id: str
    kind: SourceKind
    title: str
    detail: str | None = None
    url: str | None = None
    publisher: str | None = None
    day: date | None = None  # when the fact is from


class Point(Schema):
    text: str
    sources: list[str] = []  # AdviceSource ids


class DataDates(Schema):
    prices: date | None = None
    rating: date | None = None
    news: date | None = None  # the latest headline used
    macro: date | None = None  # the latest indicator value used


class Advice(Schema):
    id: int
    ticker: str
    name: str
    style: InvestingStyle
    position: Position  # when asked
    view: View
    confidence: Confidence
    summary: str
    reasons: list[Point]
    risks: list[Point]
    would_change: list[str]
    sources: list[AdviceSource]  # only the cited ones
    data_dates: DataDates
    rating: Rating | None
    price: float | None
    price_day: date | None
    provider: str
    model: str
    created_at: datetime
    reused: bool = False  # today's view, returned again without asking the AI
    note: str = (
        "A second opinion from an AI reading Bursa's data, not financial advice. "
        "Check the sources and decide for yourself."
    )


class Outcome(Schema):
    """What the price did after a view."""

    id: int
    ticker: str
    name: str
    view: View
    confidence: Confidence
    rating: Rating | None
    created_at: datetime
    price: float | None
    price_day: date | None
    last: float | None
    last_day: date | None
    since: float | None  # % change from the view's price to the latest
    after_1m: float | None  # % change after 20 trading days (None until then)
    index_1m: float | None  # IHSG over the same 20 days
    went_its_way: bool | None  # buy: beat IHSG over 1M; sell: lagged it; hold: None


class ViewRecord(Schema):
    view: View
    n: int
    matured: int  # 1M has passed
    went_its_way: int
    avg_1m: float | None
    avg_vs_index: float | None  # average 1M return minus IHSG's


class TrackRecord(Schema):
    views: list[ViewRecord]
    outcomes: list[Outcome]  # newest first
    how_to_read: str = (
        "A buy view went its way when the stock beat IHSG over the next 20 trading "
        "days; a sell view when it lagged. Few views mean little: treat it as a log."
    )


class ExposureRow(Schema):
    """One stock's lines of evidence, without the AI."""

    ticker: str
    name: str
    position: Position
    rating: Rating | None
    strength: Strength | None
    news: int  # headlines in the last 14 days
    news_positive: int  # by the AI's stored readings
    news_negative: int
    policy: int  # policy headlines about its part of the market, last 30 days
    tailwinds: list[str]  # macro drivers that helped over the last month
    headwinds: list[str]
    world: list[str]  # world events this week reaching it, e.g. "War and conflict via Oil (Brent)"
    lean: Lean
    lines_up: Literal["buy", "caution"] | None  # rating and evidence agree


class Exposure(Schema):
    rows: list[ExposureRow]
    how_to_read: str = (
        "Counts from stored data, no AI: news readings come from Explain; tailwinds and "
        "headwinds from the economy indicators linked to each stock. 'Lines up' means "
        "the rating and the evidence point the same way."
    )
