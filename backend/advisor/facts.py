"""
advisor/facts.py
----------------
Everything Bursa knows about one stock that bears on buy / hold / sell, gathered
from stored data (no provider calls) and numbered as sources the AI must cite:

  R      the app's rating for the user's style (score, strength, reasons)
  P      price, returns and risk (volatility, drawdown, liquidity) vs IHSG
  N1…    recent headlines naming the stock, with the AI's stored reading
  G1…    recent policy headlines about its part of the market
  M-…    the economy indicators linked to it and how they moved
  W-…    this week's big world events that reach it through those indicators
"""

import math
import statistics
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from advisor.schemas import AdviceSource, DataDates, Position
from clock import local_today, utcnow
from macro.indicators import BY_CODE, source_of
from macro.service import drivers
from market.models import DailyBar, IndexBar, Stock
from news.feeds import SOURCES as NEWS_SOURCES
from news.matching import split_topics
from news.models import NewsArticle, NewsMention
from news.policy import KIND_LABELS
from news.queries import affecting, scope_tickers, stock_themes
from news.schemas import is_kind
from news.world_week import world_week
from schemas import InvestingStyle
from signals.recommendation import compute_universe_cached, rating_label
from signals.schemas import RecommendationOut

NEWS_DAYS = 30
NEWS_MAX = 8
POLICY_DAYS = 90
POLICY_MAX = 5
WORLD_DAYS = 7
MONTH = 20  # trading days


@dataclass
class Facts:
    ticker: str
    name: str
    style: InvestingStyle
    position: Position
    rating: RecommendationOut | None
    price: float | None
    price_day: date | None
    sources: list[AdviceSource] = field(default_factory=lambda: [])
    dates: DataDates = field(default_factory=DataDates)

    def prompt(self) -> str:
        lines = [f"Stock: {self.ticker} ({self.name})",
                 f"Investing style: {self.style}",
                 f"The user {_POSITION[self.position]}.",
                 f"Today: {local_today():%d %b %Y}", "", "Facts:"]
        for s in self.sources:
            when = f" ({s.day:%d %b %Y})" if s.day else ""
            lines.append(f"[{s.id}] {s.title}{when}")
            if s.detail:
                lines.append(f"    {s.detail}")
        return "\n".join(lines)

    def as_tool(self) -> dict[str, Any]:
        """For the assistant: the same facts, compact."""
        return {
            "ticker": self.ticker, "name": self.name, "style": self.style,
            "position": self.position,
            "facts": [s.model_dump(mode="json", exclude_none=True) for s in self.sources],
            "data_dates": self.dates.model_dump(mode="json"),
        }


_POSITION: dict[Position, str] = {
    "held": "holds this stock",
    "watchlist": "has it on the watchlist (doesn't hold it)",
    "none": "doesn't hold it and doesn't watch it",
}


def _pct(a: float, b: float) -> float:
    return (a / b - 1) * 100


def _fmt(v: float | None, digits: int = 1, sign: bool = True) -> str:
    if v is None:
        return "n/a"
    return f"{v:+.{digits}f}%" if sign else f"{v:.{digits}f}%"


def price_stats(closes: list[float], volumes: list[int]) -> dict[str, float | None]:
    """Returns, yearly volatility, drawdown from the 1-year high and the average
    traded value (IDR bn) over the last 20 days, from oldest-first closes."""
    def back(n: int) -> float | None:
        return _pct(closes[-1], closes[-1 - n]) if len(closes) > n and closes[-1 - n] else None

    rets = [math.log(b / a) for a, b in zip(closes[-61:], closes[-60:], strict=False)
            if a > 0 and b > 0]
    vol = statistics.stdev(rets) * math.sqrt(250) * 100 if len(rets) >= 20 else None
    high = max(closes[-250:])
    traded = [c * v for c, v in zip(closes[-MONTH:], volumes[-MONTH:], strict=True)]
    return {
        "ret_1m": back(MONTH), "ret_3m": back(60), "ret_1y": back(min(len(closes) - 1, 245))
        if len(closes) > 200 else None,
        "volatility": vol, "from_high": _pct(closes[-1], high) if high else None,
        "traded_bn": statistics.fmean(traded) / 1e9 if traded else None,
    }


async def _position(session: AsyncSession, user_id: int, ticker: str) -> Position:
    if ticker in (await scope_tickers(session, user_id, "holdings") or set()):
        return "held"
    if ticker in (await scope_tickers(session, user_id, "watchlist") or set()):
        return "watchlist"
    return "none"


async def gather(
    session: AsyncSession, user_id: int, ticker: str, style: InvestingStyle,
    personal: bool = True,
) -> Facts | None:
    """The facts for one stock, or None when Bursa doesn't know it. `personal`:
    whether the user's holdings and watchlist may be used."""
    stock = await session.get(Stock, ticker)
    if stock is None:
        return None
    rec = (await compute_universe_cached(session, style)).get(ticker)
    bars = (await session.execute(
        select(DailyBar.day, DailyBar.close, DailyBar.volume)
        .where(DailyBar.ticker == ticker).order_by(DailyBar.day.desc()).limit(260)
    )).all()[::-1]
    price = bars[-1][1] if bars else None
    price_day = bars[-1][0] if bars else None
    facts = Facts(ticker=ticker, name=stock.name, style=style,
                  position=await _position(session, user_id, ticker) if personal else "none",
                  rating=rec, price=price, price_day=price_day)
    facts.dates.prices = price_day
    src = facts.sources

    # R: the rating.
    if rec is not None:
        cats = ", ".join(f"{c.name} {c.score:.0f}" for c in rec.categories if c.score is not None)
        src.append(AdviceSource(
            id="R", kind="rating",
            title=f"Bursa rating ({style}): {rating_label(rec.rating)}, score {rec.score:.0f}/100, "
                  f"{rec.strength.lower()} conviction, {rec.coverage:.0%} of factors with data",
            detail="; ".join([*rec.reasons, *([f"Category scores: {cats}"] if cats else [])]),
            publisher="Bursa", day=price_day))
        facts.dates.rating = price_day
    else:
        src.append(AdviceSource(
            id="R", kind="rating", title=f"Bursa rating ({style}): not rated",
            detail="Too little data for this style (fundamentals, or price history and "
                   "liquidity).", publisher="Bursa", day=price_day))

    # P: price and risk, against IHSG.
    if bars and price is not None:
        st = price_stats([b[1] for b in bars], [b[2] for b in bars])
        idx = [c for (c,) in (await session.execute(
            select(IndexBar.close).where(IndexBar.code == "COMPOSITE")
            .order_by(IndexBar.day.desc()).limit(MONTH + 1)
        )).all()][::-1]
        ihsg = _pct(idx[-1], idx[0]) if len(idx) > MONTH and idx[0] else None
        src.append(AdviceSource(
            id="P", kind="price", title=f"Price {price:,.0f} IDR", publisher="Bursa", day=price_day,
            detail=f"1M {_fmt(st['ret_1m'])} (IHSG {_fmt(ihsg)}), 3M {_fmt(st['ret_3m'])}, "
                   f"1Y {_fmt(st['ret_1y'])}; volatility {_fmt(st['volatility'], 0, False)} a "
                   f"year; {_fmt(st['from_high'])} from its 1-year high; traded "
                   + (f"{st['traded_bn']:,.1f} bn IDR a day" if st["traded_bn"] is not None
                      else "n/a")))

    # N: headlines naming it.
    now = utcnow()
    news = list((await session.execute(
        select(NewsArticle)
        .where(NewsArticle.id.in_(select(NewsMention.article_id)
                                  .where(NewsMention.ticker == ticker)),
               NewsArticle.published_at >= now - timedelta(days=NEWS_DAYS))
        .order_by(NewsArticle.published_at.desc()).limit(NEWS_MAX)
    )).scalars().all())
    for i, a in enumerate(news, 1):
        reading = _reading(a, ticker)
        src.append(AdviceSource(
            id=f"N{i}", kind="news", title=a.title, url=a.url,
            publisher=NEWS_SOURCES[a.source][0], day=a.published_at.date(),
            detail=" ".join(x for x in ((a.summary or "")[:240], reading) if x) or None))
    # G: policy for its part of the market.
    seen = {a.id for a in news}
    themes = await stock_themes(session, ticker)
    policy = [a for a in (await session.execute(
        affecting(select(NewsArticle), ticker, themes)
        .where(NewsArticle.published_at >= now - timedelta(days=POLICY_DAYS))
        .order_by(NewsArticle.published_at.desc()).limit(POLICY_MAX + len(seen))
    )).scalars().all() if a.id not in seen][:POLICY_MAX]
    for i, a in enumerate(policy, 1):
        kinds = [KIND_LABELS[k] for k in split_topics(a.policy_kinds) if is_kind(k)]
        what = ((a.explanation or {}).get("policy") or {}).get("what_changed")
        src.append(AdviceSource(
            id=f"G{i}", kind="policy", title=a.title, url=a.url,
            publisher=NEWS_SOURCES[a.source][0], day=a.published_at.date(),
            detail="; ".join(x for x in (", ".join(kinds), str(what or ""),
                                         (a.summary or "")[:200]) if x) or None))
    days = [a.published_at.date() for a in [*news, *policy]]
    facts.dates.news = max(days) if days else None

    # M: economy indicators linked to it.
    drv = await drivers(session, ticker)
    for d in drv:
        ind = BY_CODE[d.code]
        moved = ("no recent data" if d.change_1m is None else
                 f"1M {d.change_1m:+.2f} pt" if d.change_kind == "points" else
                 f"1M {d.change_1m:+.1f}%")
        src.append(AdviceSource(
            id=f"M-{d.code}", kind="macro",
            title=f"{d.name}: {d.label} {'gain' if d.sign > 0 else 'lose'} when it rises",
            detail=f"{d.why} Last {d.last.value:,.2f} {d.unit}; {moved}"
                   f"{' (stale)' if d.stale else ''}; for this stock: {d.effect}."
            if d.last else f"{d.why} No values stored.",
            publisher=source_of(ind)[0], url=source_of(ind)[1],
            day=d.last.day if d.last else None))
    macro_days = [d.last.day for d in drv if d.last]
    facts.dates.macro = max(macro_days) if macro_days else None

    # W: world events reaching it through those indicators.
    codes = {d.code: d for d in drv}
    week = await world_week(session, user_id, WORLD_DAYS)
    for e in week.events:
        via = [i for i in e.indicators if i.code in codes]
        if not via:
            continue
        moves = ", ".join(
            f"{i.name} usually {i.usually}, actually "
            + ("n/a" if i.change is None else
               f"{i.change:+.2f} pt" if i.change_kind == "points" else f"{i.change:+.1f}%")
            + f" {i.span}" for i in via)
        latest = e.headlines[0] if e.headlines else None
        src.append(AdviceSource(
            id=f"W-{e.kind}", kind="world",
            title=f"World: {e.label}, {e.count} headline(s) in {WORLD_DAYS} days"
                  + (f", latest: {latest.title}" if latest else ""),
            detail=f"Reaches it through {moves}.", url=latest.url if latest else None,
            publisher=latest.source_name if latest else None,
            day=latest.published_at.date() if latest else None))
    return facts


def _reading(a: NewsArticle, ticker: str) -> str:
    """The AI's stored reading of this headline for the stock, if Explain ran."""
    exp = a.explanation or {}
    for e in exp.get("effects") or []:
        if isinstance(e, dict) and e.get("ticker") == ticker:
            return f"Stored AI reading: {e.get('effect')}, {e.get('why')}"
    return ""
