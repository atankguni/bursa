"""
advisor/service.py
------------------
The second opinion (logged, reused for the rest of the day), the track record of
past views against the price, and the exposure check (no AI).
"""

import bisect
from collections import defaultdict
from datetime import date, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from advisor.ai import Opinion
from advisor.facts import MONTH, Facts
from advisor.models import AdviceLog
from advisor.schemas import (
    Advice,
    Exposure,
    ExposureRow,
    Lean,
    Outcome,
    Position,
    TrackRecord,
    ViewRecord,
    is_view,
)
from clock import local_today, utcnow
from config import settings
from macro.service import drivers
from market.models import DailyBar, IndexBar, Stock
from news.models import NewsArticle, NewsMention
from news.queries import affecting, scope_tickers, stock_themes
from news.schemas import Scope
from news.world_week import world_week
from schemas import InvestingStyle
from signals.recommendation import compute_universe_cached

EXPOSURE_NEWS_DAYS = 14
EXPOSURE_POLICY_DAYS = 30
HISTORY = 200


async def reusable(session: AsyncSession, user_id: str, facts: Facts) -> Advice | None:
    """Today's view of this stock for this style, if the price hasn't moved on since."""
    row = (await session.execute(
        select(AdviceLog)
        .where(AdviceLog.user_id == user_id, AdviceLog.ticker == facts.ticker,
               AdviceLog.style == facts.style)
        .order_by(AdviceLog.created_at.desc(), AdviceLog.id.desc()).limit(1)
    )).scalar_one_or_none()
    made = row.created_at.astimezone(ZoneInfo(settings.timezone)).date() if row else None
    if row is None or made != local_today() \
            or row.price_day != facts.price_day:
        return None
    return Advice.model_validate({**row.answer, "reused": True})


async def record(session: AsyncSession, user_id: str, facts: Facts, op: Opinion) -> Advice:
    """Log the opinion and return it with the facts it cites (plus R and P)."""
    cited = {"R", "P"} | {s for p in [*op.reasons, *op.risks] for s in p.sources}
    row = AdviceLog(user_id=user_id, ticker=facts.ticker, style=facts.style, view=op.view,
                    confidence=op.confidence, rating=facts.rating.rating if facts.rating else None,
                    price=facts.price, price_day=facts.price_day, answer={})
    session.add(row)
    await session.flush()
    advice = Advice(
        id=row.id, ticker=facts.ticker, name=facts.name, style=facts.style,
        position=facts.position, view=op.view, confidence=op.confidence, summary=op.summary,
        reasons=op.reasons, risks=op.risks, would_change=op.would_change,
        sources=[s for s in facts.sources if s.id in cited], data_dates=facts.dates,
        rating=facts.rating.rating if facts.rating else None, price=facts.price,
        price_day=facts.price_day, provider=op.provider, model=op.model,
        created_at=row.created_at,
    )
    row.answer = advice.model_dump(mode="json")
    await session.commit()
    return advice


async def latest(session: AsyncSession, user_id: str, ticker: str) -> Advice | None:
    row = (await session.execute(
        select(AdviceLog).where(AdviceLog.user_id == user_id, AdviceLog.ticker == ticker)
        .order_by(AdviceLog.created_at.desc(), AdviceLog.id.desc()).limit(1)
    )).scalar_one_or_none()
    return Advice.model_validate(row.answer) if row else None


# --------------------------------------------------------------------------- #
# Track record
# --------------------------------------------------------------------------- #
def _series_at(days: list[date], closes: list[float], day: date) -> float | None:
    """The close on `day` or the last one before it."""
    i = bisect.bisect_right(days, day) - 1
    return closes[i] if i >= 0 else None


def _pct(a: float | None, b: float | None) -> float | None:
    return round((a / b - 1) * 100, 2) if a is not None and b else None


async def track_record(session: AsyncSession, user_id: str) -> TrackRecord:
    rows = list((await session.execute(
        select(AdviceLog).where(AdviceLog.user_id == user_id)
        .order_by(AdviceLog.created_at.desc(), AdviceLog.id.desc()).limit(HISTORY)
    )).scalars().all())
    start = min((r.price_day for r in rows if r.price_day), default=None)
    bars: dict[str, tuple[list[date], list[float]]] = defaultdict(lambda: ([], []))
    index: tuple[list[date], list[float]] = ([], [])
    if start is not None:
        for t, d, c in (await session.execute(
            select(DailyBar.ticker, DailyBar.day, DailyBar.close)
            .where(DailyBar.ticker.in_({r.ticker for r in rows}), DailyBar.day >= start)
            .order_by(DailyBar.ticker, DailyBar.day)
        )).tuples():
            bars[t][0].append(d)
            bars[t][1].append(c)
        for d, c in (await session.execute(
            select(IndexBar.day, IndexBar.close)
            .where(IndexBar.code == "COMPOSITE", IndexBar.day >= start - timedelta(days=10))
            .order_by(IndexBar.day)
        )).tuples():
            index[0].append(d)
            index[1].append(c)

    outcomes: list[Outcome] = []
    for r in rows:
        if not is_view(r.view):
            continue
        days, closes = bars.get(r.ticker, ([], []))
        last = closes[-1] if closes else None
        after = index_1m = None
        if r.price_day and r.price and days:
            i = bisect.bisect_left(days, r.price_day)
            if i + MONTH < len(days):
                after = _pct(closes[i + MONTH], r.price)
                index_1m = _pct(_series_at(*index, days[i + MONTH]),
                                _series_at(*index, r.price_day))
        way: bool | None = None
        if after is not None and r.view != "hold":
            edge = after - (index_1m or 0.0)
            way = edge > 0 if r.view == "buy" else edge < 0
        outcomes.append(Outcome(
            id=r.id, ticker=r.ticker, name=r.answer.get("name", r.ticker), view=r.view,
            confidence=r.answer.get("confidence", "low"),
            rating=r.answer.get("rating"), created_at=r.created_at, price=r.price,
            price_day=r.price_day, last=last, last_day=days[-1] if days else None,
            since=_pct(last, r.price), after_1m=after, index_1m=index_1m, went_its_way=way,
        ))

    views: list[ViewRecord] = []
    for v in ("buy", "hold", "sell"):
        mine = [o for o in outcomes if o.view == v]
        done = [o for o in mine if o.after_1m is not None]
        rets = [o.after_1m for o in done if o.after_1m is not None]
        edges = [o.after_1m - (o.index_1m or 0.0) for o in done if o.after_1m is not None]
        views.append(ViewRecord(
            view=v, n=len(mine), matured=len(done),
            went_its_way=sum(1 for o in done if o.went_its_way),
            avg_1m=round(sum(rets) / len(rets), 2) if rets else None,
            avg_vs_index=round(sum(edges) / len(edges), 2) if edges else None,
        ))
    return TrackRecord(views=views, outcomes=outcomes)


# --------------------------------------------------------------------------- #
# Exposure check
# --------------------------------------------------------------------------- #
def lean_of(plus: int, minus: int) -> Lean:
    if plus == minus:
        return "quiet" if plus == 0 else "mixed"
    return "positive" if plus > minus else "negative"


async def exposure(
    session: AsyncSession, user_id: str, style: InvestingStyle, scope: Scope
) -> Exposure:
    tickers = sorted(await scope_tickers(session, user_id, scope) or set())
    if not tickers:
        return Exposure(rows=[])
    held = await scope_tickers(session, user_id, "holdings") or set()
    names = dict((await session.execute(
        select(Stock.ticker, Stock.name).where(Stock.ticker.in_(tickers))
    )).tuples().all())
    recs = await compute_universe_cached(session, style)
    now = utcnow()

    news_n: dict[str, int] = defaultdict(int)
    pos: dict[str, int] = defaultdict(int)
    neg: dict[str, int] = defaultdict(int)
    for t, exp in (await session.execute(
        select(NewsMention.ticker, NewsArticle.explanation)
        .join(NewsArticle, NewsArticle.id == NewsMention.article_id)
        .where(NewsMention.ticker.in_(tickers),
               NewsArticle.published_at >= now - timedelta(days=EXPOSURE_NEWS_DAYS))
    )).tuples():
        news_n[t] += 1
        for e in (exp or {}).get("effects") or []:
            if isinstance(e, dict) and e.get("ticker") == t:
                if e.get("effect") == "positive":
                    pos[t] += 1
                elif e.get("effect") == "negative":
                    neg[t] += 1

    world: dict[str, list[str]] = defaultdict(list)
    week = await world_week(session, user_id, 7)
    for e in week.events:
        named = {i.code: i.name for i in e.indicators}
        via: dict[str, list[str]] = defaultdict(list)
        for m in e.mine:
            n = named.get(m.indicator, m.indicator)
            if m.ticker in tickers and n not in via[m.ticker]:
                via[m.ticker].append(n)
        for t, names_ in via.items():
            world[t].append(f"{e.label} via {', '.join(names_)}")

    rows: list[ExposureRow] = []
    for t in tickers:
        policy = (await session.execute(select(func.count()).select_from(
            affecting(select(NewsArticle), t, await stock_themes(session, t))
            .where(NewsArticle.published_at >= now - timedelta(days=EXPOSURE_POLICY_DAYS))
            .subquery()))).scalar_one()
        drv = await drivers(session, t)
        tail = [f"{d.name}" for d in drv if d.effect == "tailwind"]
        head = [f"{d.name}" for d in drv if d.effect == "headwind"]
        lean = lean_of(pos[t] + len(tail), neg[t] + len(head))
        rec = recs.get(t)
        rating = rec.rating if rec else None
        lines: Literal["buy", "caution"] | None = None
        if rating in ("Strong Buy", "Buy") and lean == "positive":
            lines = "buy"
        elif rating in ("Reduce", "Avoid") and lean == "negative":
            lines = "caution"
        position: Position = "held" if t in held else "watchlist"
        rows.append(ExposureRow(
            ticker=t, name=names.get(t, t), position=position, rating=rating,
            strength=rec.strength if rec else None, news=news_n[t], news_positive=pos[t],
            news_negative=neg[t], policy=policy, tailwinds=tail, headwinds=head,
            world=world[t], lean=lean, lines_up=lines,
        ))
    return Exposure(rows=rows)
