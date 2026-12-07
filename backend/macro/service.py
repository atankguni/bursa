"""
macro/service.py
----------------
Indicator values as a trend (last value, change over one and three months,
stale or not), the stocks each one moves, and the indicators behind one stock.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from clock import local_today
from macro.indicators import BY_CODE, INDICATORS, LINKS, Indicator, Link, links_for, source_of
from macro.models import MacroPoint
from macro.schemas import DriverOut, Effect, IndicatorOut, MacroCode, MacroLinkOut, MacroValue, Sign
from market.models import Stock, StockProfile

# A value older than this is stale: say so rather than present it as current.
STALE_DAYS = {"daily": 7, "monthly": 75, "event": 75}
# Smaller moves than this over a month count as flat.
FLAT = {"pct": 2.0, "points": 0.1}
HISTORY_DAYS = 366


def change(ind: Indicator, now: float, before: float | None) -> float | None:
    if before is None:
        return None
    if ind.change_kind == "points":
        return round(now - before, 4)
    return None if before == 0 else round((now / before - 1) * 100, 4)


def value_at(points: Sequence[MacroValue], day: date) -> float | None:
    """The value in force on `day`: the last one on or before it (points sorted by day)."""
    found = None
    for p in points:
        if p.day > day:
            break
        found = p.value
    return found


@dataclass(frozen=True)
class Trend:
    last: MacroValue | None
    change_1m: float | None
    change_3m: float | None
    stale: bool
    history: list[MacroValue]


def summarize(ind: Indicator, points: Sequence[MacroValue], today: date) -> Trend:
    """Monthly values are dated the first of their month, so 75 days covers a late
    publication; a daily value a week old means the source stopped."""
    if not points:
        return Trend(None, None, None, True, [])
    last = points[-1]
    return Trend(
        last=last,
        change_1m=change(ind, last.value, value_at(points, last.day - timedelta(days=28))),
        change_3m=change(ind, last.value, value_at(points, last.day - timedelta(days=89))),
        stale=(today - last.day).days > STALE_DAYS[ind.frequency],
        history=[p for p in points if p.day >= today - timedelta(days=HISTORY_DAYS)],
    )


def effect(sign: Sign, ind: Indicator, moved: float | None, stale: bool) -> Effect:
    if moved is None or stale:
        return "unknown"
    if abs(moved) < FLAT[ind.change_kind]:
        return "flat"
    return "tailwind" if moved * sign > 0 else "headwind"


async def load_points(
    session: AsyncSession, codes: Sequence[MacroCode] | None = None, since: date | None = None
) -> dict[MacroCode, list[MacroValue]]:
    query = select(MacroPoint).order_by(MacroPoint.code, MacroPoint.day)
    if codes is not None:
        query = query.where(MacroPoint.code.in_(list(codes)))
    if since is not None:
        query = query.where(MacroPoint.day >= since)
    out: dict[MacroCode, list[MacroValue]] = {}
    for p in (await session.execute(query)).scalars().all():
        out.setdefault(p.code, []).append(MacroValue(day=p.day, value=p.value))
    return out


async def _profiles(session: AsyncSession) -> list[tuple[str, str | None, str | None]]:
    """Every stock with its sector and industry (None before its profile is fetched:
    links naming the stock still apply)."""
    rows = await session.execute(
        select(Stock.ticker, StockProfile.sector, StockProfile.industry)
        .outerjoin(StockProfile, StockProfile.ticker == Stock.ticker)
    )
    return [(t, s, i) for t, s, i in rows.all()]


async def link_members(session: AsyncSession) -> dict[Link, list[str]]:
    """The stocks under each link (by code, industry or sector), sorted."""
    members: dict[Link, list[str]] = {lk: [] for lk in LINKS}
    for ticker, sector, industry in await _profiles(session):
        for lk in links_for(ticker, sector, industry):
            members[lk].append(ticker)
    return {lk: sorted(ts) for lk, ts in members.items()}


async def indicators(session: AsyncSession) -> list[IndicatorOut]:
    today = local_today()
    # Enough to know the value in force a year and three months ago.
    points = await load_points(session, since=today - timedelta(days=HISTORY_DAYS + 120))
    members = await link_members(session)
    out: list[IndicatorOut] = []
    for ind in INDICATORS:
        name, url = source_of(ind)
        t = summarize(ind, points.get(ind.code, []), today)
        out.append(IndicatorOut(
            code=ind.code, name=ind.name, local_name=ind.local_name, unit=ind.unit,
            note=ind.note, frequency=ind.frequency, change_kind=ind.change_kind,
            source_name=name, source_url=url, manual=ind.source == "manual",
            last=t.last, change_1m=t.change_1m, change_3m=t.change_3m, stale=t.stale,
            history=t.history,
            links=[
                MacroLinkOut(label=lk.label, sign=lk.sign, why=lk.why, tickers=members[lk])
                for lk in LINKS if lk.code == ind.code
            ],
        ))
    return out


async def drivers(session: AsyncSession, ticker: str) -> list[DriverOut]:
    """The indicators linked to one stock, and whether the last month helped or hurt."""
    profile = await session.get(StockProfile, ticker)
    links = links_for(ticker, profile.sector if profile else None,
                      profile.industry if profile else None)
    if not links:
        return []
    today = local_today()
    points = await load_points(session, sorted({lk.code for lk in links}),
                               since=today - timedelta(days=200))
    out: list[DriverOut] = []
    for lk in links:
        ind = BY_CODE[lk.code]
        t = summarize(ind, points.get(lk.code, []), today)
        out.append(DriverOut(
            code=ind.code, name=ind.name, unit=ind.unit, change_kind=ind.change_kind,
            frequency=ind.frequency, last=t.last, change_1m=t.change_1m, stale=t.stale,
            sign=lk.sign, label=lk.label, why=lk.why,
            effect=effect(lk.sign, ind, t.change_1m, t.stale),
        ))
    return out


def recent_move(
    ind: Indicator, points: Sequence[MacroPoint], now: datetime, today: date
) -> float | None:
    """A move worth an alert, measured the way each frequency allows; None if nothing new.

    Daily: the last value (at most 4 days old) against five values earlier, about a
    week. Monthly and event: a value that arrived in the last 3 days against the one
    before it."""
    if len(points) < 2:
        return None
    last = points[-1]
    if ind.frequency == "daily":
        if (today - last.day).days > 4 or len(points) < 6:
            return None
        return change(ind, last.value, points[-6].value)
    if now - last.added_at > timedelta(days=3):
        return None
    return change(ind, last.value, points[-2].value)
