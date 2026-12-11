"""
news/schemas.py
---------------
API models for news: headlines from Indonesian business-news RSS feeds, the
stocks and topics they mention, and the AI's explanation of one article.
"""

from datetime import date, datetime
from typing import Literal, TypeIs, get_args

from schemas import Schema

NewsSource = Literal["cnbc", "antara", "idxchannel", "bbc", "aljazeera", "cnbcworld"]
# World feeds: kept only for headlines about a big global event (news/world.py).
WORLD_SOURCES: frozenset[str] = frozenset({"bbc", "aljazeera", "cnbcworld"})

# What an article is about (keyword rules in news/matching.py). The first group
# are company events, the kind of thing IDX announcements (keterbukaan informasi)
# report; "Company news" alerts fire on those.
Topic = Literal[
    "results",  # earnings, revenue, financial statements (laporan keuangan)
    "dividend",
    "rights_issue",  # rights issue / HMETD / private placement
    "buyback",
    "suspension",  # suspension, UMA, special monitoring, full call auction
    "corporate_action",  # split, merger, acquisition, tender offer, IPO, delisting
    "agm",  # shareholder meetings (RUPS)
    "policy",  # government policy and regulation
    "macro",  # rates, inflation, rupiah, growth
    "commodity",  # coal, nickel, palm oil, oil, gold, tin…
    "global",  # wars, sanctions, trade disputes, the Fed, China
]
_TOPICS: frozenset[str] = frozenset(get_args(Topic))


def is_topic(value: str) -> TypeIs[Topic]:
    return value in _TOPICS


COMPANY_EVENTS: frozenset[str] = frozenset({
    "results", "dividend", "rights_issue", "buyback", "suspension", "corporate_action", "agm",
})

# What kind of government policy or regulation a headline reports (news/policy.py).
PolicyKind = Literal[
    "export", "tax", "subsidy", "royalty", "trade", "price", "permit", "market_rule",
]
_KINDS: frozenset[str] = frozenset(get_args(PolicyKind))


def is_kind(value: str) -> TypeIs[PolicyKind]:
    return value in _KINDS


# Big global events (news/world.py); they reach IDX stocks only through indicators.
WorldEvent = Literal["war", "sanctions", "trade", "central_bank", "china", "opec"]
_EVENTS: frozenset[str] = frozenset(get_args(WorldEvent))


def is_event(value: str) -> TypeIs[WorldEvent]:
    return value in _EVENTS


Scope = Literal["all", "holdings", "watchlist", "mine"]
Effect = Literal["positive", "negative", "mixed", "unclear"]


class StockEffect(Schema):
    ticker: str
    effect: Effect
    why: str


class PolicyReading(Schema):
    """For a policy headline: what changed, when, and who gains or loses. Gains and
    losses only name the groups and stocks Bursa linked to the headline."""

    what_changed: str
    starts: str | None = None  # as the news says it; None when not stated
    gains: list[str] = []
    loses: list[str] = []


class Explanation(Schema):
    """The AI's reading of one article (from its headline and RSS summary only)."""

    summary: str
    effects: list[StockEffect] = []
    policy: PolicyReading | None = None
    provider: str
    model: str
    created_at: datetime


class NewsItem(Schema):
    id: int
    source: NewsSource
    source_name: str
    url: str
    title: str
    summary: str | None = None
    published_at: datetime
    tickers: list[str] = []
    topics: list[Topic] = []
    policy_kinds: list[PolicyKind] = []
    themes: list[str] = []  # theme codes (GET /api/news/themes)
    world_events: list[WorldEvent] = []
    explanation: Explanation | None = None


class NewsPage(Schema):
    items: list[NewsItem]  # newest first
    total: int
    limit: int
    offset: int
    last_fetched_at: datetime | None = None  # newest article stored, any source


class ThemeOut(Schema):
    """A part of the market policy news can touch, and the stocks in it."""

    code: str
    label: str
    tickers: list[str]


class WorldIndicator(Schema):
    """An indicator a world event usually moves, and how it actually moved."""

    code: str
    name: str
    unit: str
    change_kind: Literal["pct", "points"]
    usually: Literal["up", "down", "either"]
    why: str
    change: float | None  # over `span`
    span: Literal["1W", "1M"]  # 1M for monthly and admin-set indicators
    last_day: date | None
    stale: bool


class WorldSector(Schema):
    """Stocks exposed through one indicator (a macro link)."""

    indicator: str
    label: str
    sign: Literal[1, -1]
    tickers: list[str]


class WorldMine(Schema):
    """One of your stocks exposed through an indicator, and what its move meant."""

    ticker: str
    indicator: str
    label: str
    effect: Literal["tailwind", "headwind", "flat", "unknown"]


class WorldEventOut(Schema):
    kind: WorldEvent
    label: str
    count: int
    headlines: list[NewsItem]  # the latest few
    indicators: list[WorldIndicator]
    sectors: list[WorldSector]
    mine: list[WorldMine]  # holdings and watchlist


class WorldWeek(Schema):
    days: int
    since: datetime
    events: list[WorldEventOut]  # most headlines first


class SourceOut(Schema):
    source: NewsSource
    name: str
    url: str  # the site, for credit
