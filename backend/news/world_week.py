"""
news/world_week.py
------------------
"World this week": the big global events in the news, the indicators each one
usually moves and how they actually moved, the stocks exposed through those
indicators (macro links), and which of the user's stocks are among them.
"""

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from clock import local_today, utcnow
from macro.indicators import BY_CODE, LINKS, links_for
from macro.service import change, effect, link_members, load_points, summarize, value_at
from market.models import StockProfile
from news.matching import split_topics
from news.models import NewsArticle
from news.queries import scope_tickers, to_items
from news.schemas import WorldEventOut, WorldIndicator, WorldMine, WorldSector, WorldWeek, is_event
from news.world import EVENT_LABELS, REACH

HEADLINES = 5


async def world_week(session: AsyncSession, user_id: str, days: int = 7) -> WorldWeek:
    since = utcnow() - timedelta(days=days)
    rows = list((await session.execute(
        select(NewsArticle).where(NewsArticle.world_events != ",",
                                  NewsArticle.published_at >= since)
        .order_by(NewsArticle.published_at.desc())
    )).scalars().all())
    by_kind: dict[str, list[NewsArticle]] = {}
    for a in rows:
        for kind in split_topics(a.world_events):
            by_kind.setdefault(kind, []).append(a)
    if not by_kind:
        return WorldWeek(days=days, since=since, events=[])

    today = local_today()
    points = await load_points(session, since=today - timedelta(days=200))
    members = await link_members(session)
    mine = sorted(await scope_tickers(session, user_id, "mine") or set())
    profiles = {p.ticker: p for p in (await session.execute(
        select(StockProfile).where(StockProfile.ticker.in_(mine))
    )).scalars().all()}

    events: list[WorldEventOut] = []
    for kind, articles in sorted(by_kind.items(), key=lambda kv: -len(kv[1])):
        if not is_event(kind):
            continue
        indicators: list[WorldIndicator] = []
        moved: dict[str, tuple[float | None, bool]] = {}
        for reach in REACH[kind]:
            ind = BY_CODE[reach.code]
            pts = points.get(reach.code, [])
            t = summarize(ind, pts, today)
            if ind.frequency != "daily":  # monthly, or set by an admin
                span, delta = "1M", t.change_1m
            else:
                span = "1W"
                delta = None if t.last is None else change(
                    ind, t.last.value, value_at(pts, t.last.day - timedelta(days=7)))
            moved[reach.code] = (delta, t.stale)
            indicators.append(WorldIndicator(
                code=ind.code, name=ind.name, unit=ind.unit, change_kind=ind.change_kind,
                usually=reach.usually, why=reach.why, change=delta, span=span,
                last_day=t.last.day if t.last else None, stale=t.stale,
            ))
        codes = {r.code for r in REACH[kind]}
        sectors = [
            WorldSector(indicator=lk.code, label=lk.label, sign=lk.sign, tickers=members[lk])
            for lk in LINKS if lk.code in codes and members[lk]
        ]
        exposed: list[WorldMine] = []
        for ticker in mine:
            prof = profiles.get(ticker)
            for lk in links_for(ticker, prof.sector if prof else None,
                                prof.industry if prof else None):
                if lk.code in codes:
                    delta, stale = moved[lk.code]
                    exposed.append(WorldMine(
                        ticker=ticker, indicator=lk.code, label=lk.label,
                        effect=effect(lk.sign, BY_CODE[lk.code], delta, stale)))
        events.append(WorldEventOut(
            kind=kind, label=EVENT_LABELS[kind], count=len(articles),
            headlines=await to_items(session, articles[:HEADLINES]),
            indicators=indicators, sectors=sectors, mine=exposed,
        ))
    return WorldWeek(days=days, since=since, events=events)
