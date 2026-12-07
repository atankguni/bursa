"""
macro/sync.py
-------------
The worker job: daily prices from Yahoo (two years the first time, then the last
month), monthly prices from the World Bank, then alerts on big moves.
BI rate and inflation are entered by an admin (Bank Indonesia's site refuses
automated readers).
"""

import logging
from datetime import date, timedelta

from sqlalchemy import delete, select

from clock import local_today, utcnow
from config import settings
from database import AsyncSessionLocal
from db.upsert import upsert
from macro import worldbank
from macro.indicators import INDICATORS
from macro.models import MacroPoint
from macro.schemas import MacroCode
from market.providers.governor import governor
from market.providers.registry import price_provider

log = logging.getLogger("bursa.macro")

KEEP_YEARS = 3


async def _yahoo(have: set[MacroCode]) -> dict[MacroCode, list[tuple[date, float]]]:
    provider = price_provider()
    out: dict[MacroCode, list[tuple[date, float]]] = {}
    wanted = [i for i in INDICATORS if i.source == "yahoo"]
    for period, group in (
        ("2y", [i for i in wanted if i.code not in have]),
        ("1mo", [i for i in wanted if i.code in have]),
    ):
        if not group:
            continue
        try:
            series = await governor.call(
                provider.name, "macro", provider.fetch_series, [i.symbol for i in group], period
            )
        except Exception as exc:  # noqa: BLE001 - never crash the job
            log.warning("Macro prices from %s failed: %s", provider.name, exc)
            continue
        for i in group:
            out[i.code] = [(p["day"], p["value"]) for p in series.get(i.symbol, [])]
    return out


async def _worldbank() -> dict[MacroCode, list[tuple[date, float]]]:
    wanted = [i for i in INDICATORS if i.source == "worldbank"]
    series = await worldbank.fetch([i.symbol for i in wanted])
    return {i.code: series[i.symbol] for i in wanted if series.get(i.symbol)}


async def store(series: dict[MacroCode, list[tuple[date, float]]]) -> int:
    """Insert new values and correct changed ones; `added_at` stays as first stored."""
    since = local_today() - timedelta(days=365 * KEEP_YEARS)
    now = utcnow()
    rows = [
        {"code": code, "day": day, "value": value, "added_at": now}
        for code, points in series.items() for day, value in points if day >= since
    ]
    async with AsyncSessionLocal() as session:
        await upsert(session, MacroPoint, rows, keys=["code", "day"], update=["value"])
        await session.execute(
            delete(MacroPoint).where(MacroPoint.day < since, MacroPoint.code.in_(
                [i.code for i in INDICATORS if i.source != "manual"]))
        )
        await session.commit()
    return len(rows)


async def sync_macro() -> int:
    if not settings.macro_enabled:
        return 0
    async with AsyncSessionLocal() as session:
        have = set((await session.execute(select(MacroPoint.code).distinct())).scalars().all())
    series = await _yahoo(have) | await _worldbank()
    n = await store(series)
    log.info("Macro: %d value(s) from %d indicator(s)", n, len(series))
    from alerts.service import record_macro_alerts

    await record_macro_alerts()
    return n
