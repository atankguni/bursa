"""Macro: stock links, World Bank workbook, trends, the sync job, the API, alerts."""

import io
import zipfile
from datetime import date, timedelta
from typing import Any

from sqlalchemy import delete, select, update

import macro.worldbank as wb
from alerts.models import Alert, AlertEvent
from alerts.service import record_macro_alerts
from clock import local_today, utcnow
from config import settings
from database import AsyncSessionLocal
from macro import sync
from macro.indicators import BY_CODE, links_for
from macro.models import MacroPoint
from macro.schemas import MacroValue
from macro.service import effect, summarize
from market.models import StockProfile
from market.providers.base import SeriesPoint
from tests.conftest import make_user, signed_in

PROFILES = {
    "ADRO": ("Energy", "Thermal Coal"),
    "SSMS": ("Consumer Defensive", "Packaged Foods"),  # a plantation, filed as food
    "INDF": ("Consumer Defensive", "Packaged Foods"),
    "BBCA": ("Financial Services", "Banks - Regional"),
    "GIAA": ("Industrials", "Airlines"),
    "TLKM": ("Communication Services", "Telecom Services"),
}


def _links(ticker: str) -> list[tuple[str, int, str]]:
    sector, industry = PROFILES[ticker]
    return [(lk.code, lk.sign, lk.label) for lk in links_for(ticker, sector, industry)]


# --------------------------------------------------------------------------- #
# Links
# --------------------------------------------------------------------------- #
def test_links_by_code_industry_and_sector():
    assert _links("ADRO") == [("coal", 1, "Coal miners"),
                              ("usd_idr", 1, "Exporters paid in dollars")]
    # Named in the plantation list: an exporter, not a food importer, and no
    # inflation squeeze.
    assert _links("SSMS") == [("cpo", 1, "Palm oil plantations"),
                              ("usd_idr", 1, "Exporters paid in dollars")]
    assert _links("INDF") == [("usd_idr", -1, "Importers"),
                              ("inflation", -1, "Food producers")]
    assert _links("BBCA") == [("usd_idr", -1, "Banks"), ("bi_rate", -1, "Banks")]
    assert _links("GIAA") == [("oil", -1, "Airlines"), ("usd_idr", -1, "Importers")]
    assert _links("TLKM") == []
    # Without a profile, only links naming the stock apply.
    assert [lk.code for lk in links_for("UNTR", None, None)] == ["coal", "gold", "usd_idr"]


# --------------------------------------------------------------------------- #
# World Bank workbook
# --------------------------------------------------------------------------- #
def _xlsx(rows: list[list[str | float]]) -> bytes:
    """A minimal workbook: strings shared, numbers inline, sheet 2 = Monthly Prices."""
    strings: list[str] = []

    def cell(ref: str, v: str | float) -> str:
        if isinstance(v, str):
            strings.append(v)
            return f'<c r="{ref}" t="s"><v>{len(strings) - 1}</v></c>'
        return f'<c r="{ref}"><v>{v}</v></c>'

    body = "".join(
        f'<row r="{n}">' + "".join(cell(f"{chr(65 + i)}{n}", v) for i, v in enumerate(r)) + "</row>"
        for n, r in enumerate(rows, start=1)
    )
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    rel = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook {ns} {rel}><sheets>'
                   '<sheet name="Description" sheetId="1" r:id="rId1"/>'
                   '<sheet name="Monthly Prices" sheetId="2" r:id="rId2"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels",
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/'
                   'relationships"><Relationship Id="rId1" Target="worksheets/sheet1.xml"/>'
                   '<Relationship Id="rId2" Target="worksheets/sheet2.xml"/></Relationships>')
        z.writestr("xl/worksheets/sheet1.xml", f"<worksheet {ns}><sheetData/></worksheet>")
        z.writestr("xl/worksheets/sheet2.xml",
                   f"<worksheet {ns}><sheetData>{body}</sheetData></worksheet>")
        z.writestr("xl/sharedStrings.xml", f"<sst {ns}>" + "".join(
            f"<si><t>{s}</t></si>" for s in strings) + "</sst>")
    return buf.getvalue()


WORKBOOK = _xlsx([
    ["World Bank Commodity Price Data (The Pink Sheet)"],
    ["", "Coal, Australian", "Tin ", "Nickel"],
    ["", "($/mt)", "($/mt)", "($/mt)"],
    ["2026M10", 152.3, 52000, 15400],
    ["2026M11", 146.4, "…", 15646],
])


def test_parse_workbook():
    out = wb.parse(WORKBOOK, ["Coal, Australian", "Nickel", "Tin"])
    assert out["Coal, Australian"] == [(date(2026, 10, 1), 152.3), (date(2026, 11, 1), 146.4)]
    assert out["Nickel"][-1] == (date(2026, 11, 1), 15646.0)
    assert out["Tin"] == [(date(2026, 10, 1), 52000.0)]  # "…" = no value


def test_find_link():
    page = ('<a href="https://thedocs.worldbank.org/en/doc/abc-0050012026/related/'
            'CMO-Historical-Data-Monthly.xlsx">Monthly prices</a>')
    assert wb.find_link(page) == ("https://thedocs.worldbank.org/en/doc/abc-0050012026/"
                                  "related/CMO-Historical-Data-Monthly.xlsx")
    assert wb.find_link("<html>nothing</html>") is None


# --------------------------------------------------------------------------- #
# Trends
# --------------------------------------------------------------------------- #
def test_summarize_and_effect():
    today = date(2026, 12, 7)
    coal = BY_CODE["coal"]
    monthly = [MacroValue(day=date(2026, m, 1), value=v) for m, v in ((8, 135.0), (10, 152.0),
                                                                 (11, 146.4))]
    t = summarize(coal, monthly, today)
    assert t.last == monthly[-1] and not t.stale
    assert round(t.change_1m or 0, 2) == -3.68  # against October
    assert round(t.change_3m or 0, 2) == 8.44  # against August
    assert effect(1, coal, t.change_1m, t.stale) == "headwind"
    assert effect(-1, coal, t.change_1m, t.stale) == "tailwind"
    assert effect(1, coal, 1.5, False) == "flat"
    assert summarize(coal, monthly, date(2027, 2, 20)).stale  # no December or January

    rate = BY_CODE["bi_rate"]
    steps = [MacroValue(day=date(2026, 9, 23), value=5.75),
             MacroValue(day=date(2026, 11, 18), value=6.0)]
    t = summarize(rate, steps, today)
    assert t.change_1m == 0.25  # percentage points
    assert effect(-1, rate, t.change_1m, t.stale) == "headwind"
    assert summarize(rate, [], today).stale and effect(-1, rate, None, True) == "unknown"


# --------------------------------------------------------------------------- #
# Sync
# --------------------------------------------------------------------------- #
class _Prices:
    name = "fake"

    def __init__(self) -> None:
        self.periods: list[str] = []

    def fetch_series(self, symbols: list[str], period: str) -> dict[str, list[SeriesPoint]]:
        self.periods.append(period)
        today = local_today()
        return {s: [{"day": today - timedelta(days=n), "value": 100.0 + n} for n in (2, 1, 0)]
                for s in symbols if s != "CPO=F"}  # one symbol with nothing


async def test_sync_stores_and_keeps_added_at(db, monkeypatch):
    prices = _Prices()
    monkeypatch.setattr(sync, "price_provider", lambda: prices)

    def download(url: str, timeout: float = 30.0) -> bytes:
        if url == wb.PAGE:
            return b'<a href="https://thedocs.worldbank.org/x/CMO-Historical-Data-Monthly.xlsx">'
        return WORKBOOK

    monkeypatch.setattr(wb, "_download", download)
    assert await sync.sync_macro() == 4 * 3 + 2 + 2 + 1
    async with AsyncSessionLocal() as s:
        first = {(p.code, p.day): p.added_at
                 for p in (await s.execute(select(MacroPoint))).scalars()}
    assert {code for code, _ in first} == {"coal", "nickel", "tin", "oil", "gold", "copper",
                                           "usd_idr"}

    # Next time: only the last month from Yahoo for codes it has; old values keep
    # their first arrival time.
    await sync.sync_macro()
    assert prices.periods == ["2y", "2y", "1mo"]  # cpo had nothing, so 2y again
    async with AsyncSessionLocal() as s:
        again = {(p.code, p.day): p.added_at
                 for p in (await s.execute(select(MacroPoint))).scalars()}
    assert again == first

    monkeypatch.setattr(settings, "macro_enabled", False)
    assert await sync.sync_macro() == 0


async def test_failing_sources_store_nothing(db, monkeypatch):
    class Broken(_Prices):
        def fetch_series(self, symbols, period):
            raise OSError("down")

    monkeypatch.setattr(sync, "price_provider", lambda: Broken())
    assert await sync.sync_macro() == 0  # the World Bank download is blocked in tests


# --------------------------------------------------------------------------- #
# API
# --------------------------------------------------------------------------- #
async def _profiles() -> None:
    async with AsyncSessionLocal() as s:
        s.add_all(StockProfile(ticker=t, sector=sec, industry=ind)
                  for t, (sec, ind) in PROFILES.items())
        await s.commit()


async def _points(code: str, values: list[tuple[date, float]], added_days_ago: int = 0) -> None:
    async with AsyncSessionLocal() as s:
        s.add_all(MacroPoint(code=code, day=d, value=v,
                             added_at=utcnow() - timedelta(days=added_days_ago))
                  for d, v in values)
        await s.commit()


async def test_api(client):
    await _profiles()
    today = local_today()
    await _points("coal", [(today - timedelta(days=40), 150.0), (today - timedelta(days=5), 120.0)])
    rows = (await client.get("/api/macro")).json()
    assert [r["code"] for r in rows][:3] == ["coal", "nickel", "tin"]
    coal = rows[0]
    assert coal["last"]["value"] == 120.0 and coal["change_1m"] == -20.0
    assert coal["source_name"].startswith("World Bank") and not coal["manual"]
    # By industry (ADRO), or named in the link before its profile arrives (UNTR).
    assert coal["links"][0]["tickers"] == ["ADRO", "UNTR"]
    bi = next(r for r in rows if r["code"] == "bi_rate")
    assert bi["manual"] and bi["last"] is None and bi["stale"]

    drivers = (await client.get("/api/macro/stocks/adro")).json()
    assert [(d["code"], d["effect"]) for d in drivers] == [("coal", "headwind"),
                                                           ("usd_idr", "unknown")]
    assert (await client.get("/api/macro/stocks/TLKM")).json() == []


async def test_manual_values_admins_only(client):
    day = "2026-11-18"
    url = f"/api/macro/bi_rate/points/{day}"
    assert (await client.put(url, json={"value": 6})).status_code == 204
    assert (await client.put(f"/api/macro/bi_rate/points/{day}",
                             json={"value": 6.25})).status_code == 204  # a correction
    assert (await client.put(f"/api/macro/coal/points/{day}", json={"value": 1})).status_code == 400
    assert (await client.put(f"/api/macro/bi_rate/points/{day}",
                             json={"value": 5000})).status_code == 422
    bi = next(r for r in (await client.get("/api/macro")).json() if r["code"] == "bi_rate")
    assert bi["last"] == {"day": day, "value": 6.25}

    await make_user("reader@example.com")
    async with await signed_in("reader@example.com") as reader:
        assert (await reader.get("/api/macro")).status_code == 200
        r = await reader.put(f"/api/macro/bi_rate/points/{day}", json={"value": 7})
        assert r.status_code == 403
        assert (await reader.delete(f"/api/macro/bi_rate/points/{day}")).status_code == 403

    assert (await client.delete(f"/api/macro/bi_rate/points/{day}")).status_code == 204
    assert (await client.delete(f"/api/macro/bi_rate/points/{day}")).status_code == 404


# --------------------------------------------------------------------------- #
# Alerts
# --------------------------------------------------------------------------- #
async def test_macro_alerts(client):
    await _profiles()
    r = await client.post("/api/alerts", json={"ticker": "TLKM", "type": "macro_move"})
    assert r.status_code == 400  # nothing linked
    r = await client.post("/api/alerts", json={"ticker": "ADRO", "type": "macro_move",
                                               "threshold": 100})
    assert r.status_code == 400
    for t in ("ADRO", "BBCA"):
        r = await client.post("/api/alerts", json={"ticker": t, "type": "macro_move"})
        assert r.status_code == 201

    today = local_today()
    # Coal: a new monthly value 10% lower. Rupiah: daily, 1% weaker in a week (too small).
    await _points("coal", [(date(2026, 10, 1), 150.0), (date(2026, 11, 1), 135.0)])
    await _points("usd_idr", [(today - timedelta(days=n), 18000 + (6 - n) * 30) for n in range(7)])
    # BI rate: raised a quarter point, entered just now.
    await _points("bi_rate", [(today - timedelta(days=60), 5.75)], added_days_ago=60)
    await _points("bi_rate", [(today - timedelta(days=1), 6.0)])

    assert await record_macro_alerts() == 2
    async with AsyncSessionLocal() as s:
        msgs = sorted((await s.execute(select(AlertEvent.message))).scalars().all())
    assert msgs == ["ADRO: Coal (Newcastle) -10.0% (headwind)",
                    "BBCA: BI-Rate +0.25 pt (headwind)"]
    assert await record_macro_alerts() == 0  # not again within 5 days

    # Old news doesn't alert: values that arrived a week ago.
    async with AsyncSessionLocal() as s:
        await s.execute(update(MacroPoint).values(added_at=utcnow() - timedelta(days=7)))
        await s.execute(delete(AlertEvent))
        await s.execute(update(Alert).values(last_triggered_at=None))
        await s.commit()
    assert await record_macro_alerts() == 0


# --------------------------------------------------------------------------- #
# Assistant
# --------------------------------------------------------------------------- #
async def test_assistant_macro_tool(client):
    from assistant.tools import TOOLS, ToolContext

    await _profiles()
    await _points("coal", [(local_today() - timedelta(days=5), 120.0)])
    tool = {t.spec.name: t for t in TOOLS}["get_macro"]
    assert not tool.personal
    async with AsyncSessionLocal() as s:
        ctx = ToolContext(s, client.user_id, "investor")
        out: Any = await tool.handler(ctx, {})
        coal = out["indicators"][0]
        assert coal["code"] == "coal" and "history" not in coal
        assert coal["links"][0]["examples"] == ["ADRO", "UNTR"]
        out = await tool.handler(ctx, {"ticker": "adro"})
        assert [d["code"] for d in out["drivers"]] == ["coal", "usd_idr"]
        out = await tool.handler(ctx, {"ticker": "TLKM"})
        assert "No indicator" in out["drivers"]
