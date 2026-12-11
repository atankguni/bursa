"""The AI advisor: facts gathered as numbered sources, the checked answer, reuse
for the day, the track record against IHSG, the exposure check, and the
assistant tools."""

from datetime import date, timedelta
from typing import Any

from sqlalchemy import update

from advisor import ai as ai_mod
from advisor.facts import price_stats
from advisor.models import AdviceLog
from advisor.service import lean_of
from clock import local_today, utcnow
from database import AsyncSessionLocal
from macro.models import MacroPoint
from market.models import IndexBar, StockProfile
from news import sync
from news.models import NewsArticle
from tests.conftest import add_daily_bars
from tests.test_news import _FakeAI, _h, _watch

REPLY = """```json
{"view": "Buy", "confidence": "high", "summary": "Dividend news on a steady bank.",
 "reasons": [{"text": "An interim dividend is coming.", "sources": ["N1", "X9"]},
             {"text": "", "sources": ["R"]},
             {"text": "Price held up better than IHSG.", "sources": ["P"]}],
 "risks": [{"text": "A weaker rupiah.", "sources": ["M-usd_idr"]}],
 "would_change": ["A cut to the dividend", " "]}
```"""


def _days(n: int) -> list[date]:
    """The last `n` weekdays up to today, oldest first."""
    out: list[date] = []
    d = local_today()
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d -= timedelta(days=1)
    return out[::-1]


async def _bars(ticker: str, closes: list[float], ihsg: list[float] | None = None) -> list[date]:
    days = _days(len(closes))
    async with AsyncSessionLocal() as s:
        await add_daily_bars(s, [
            {"ticker": ticker, "day": d, "open": c, "high": c, "low": c, "close": c,
             "volume": 1_000_000} for d, c in zip(days, closes, strict=True)])
        if ihsg:
            s.add_all(IndexBar(code="COMPOSITE", day=d, close=c)
                      for d, c in zip(days, ihsg, strict=True))
        await s.commit()
    return days


def _ai(monkeypatch, *replies: object) -> _FakeAI:
    import assistant.service as service

    fake = _FakeAI(*replies)
    monkeypatch.setattr(service, "resolve_chain", lambda: [(fake, "m")])
    monkeypatch.setattr(ai_mod, "resolve_chain", lambda: [(fake, "m")])
    return fake


def test_price_stats():
    closes = [100.0] * 230 + [100.0 + i for i in range(1, 31)]  # up 30% in 30 days
    st = price_stats(closes, [1000] * len(closes))
    assert st["ret_1m"] is not None and round(st["ret_1m"], 1) == round((130 / 110 - 1) * 100, 1)
    assert st["from_high"] == 0.0 and st["volatility"] is not None
    assert st["traded_bn"] is not None and st["ret_1y"] is not None


def test_lean():
    assert lean_of(0, 0) == "quiet"
    assert lean_of(2, 2) == "mixed"
    assert lean_of(2, 1) == "positive"
    assert lean_of(0, 1) == "negative"


async def test_advise_flow(client, monkeypatch):
    await _bars("BBCA", [9000.0 + 10 * i for i in range(30)], [7000.0] * 30)
    async with AsyncSessionLocal() as s:
        s.add(StockProfile(ticker="BBCA", sector="Financial Services",
                           industry="Banks - Regional"))
        await s.commit()
    await sync.store([_h("https://n/1", "BBCA bagikan dividen interim")])
    await _watch(client.user_id, "BBCA")
    fake = _ai(monkeypatch, REPLY)

    r = await client.post("/api/advisor/stocks/bbca")
    assert r.status_code == 200, r.text
    a = r.json()
    assert (a["view"], a["ticker"], a["reused"]) == ("buy", "BBCA", False)
    # Not rated for the investor style (no fundamentals): confidence capped.
    assert a["confidence"] == "low" and a["rating"] is None
    # Unknown ids dropped, empty points dropped.
    assert [p["sources"] for p in a["reasons"]] == [["N1"], ["P"]]
    assert a["would_change"] == ["A cut to the dividend"]
    # Cited facts plus R and P; M-usd_idr is cited and exists (banks follow the rupiah).
    ids = [s["id"] for s in a["sources"]]
    assert ids[:2] == ["R", "P"] and "N1" in ids and "M-usd_idr" in ids
    n1 = next(s for s in a["sources"] if s["id"] == "N1")
    assert n1["url"] == "https://n/1" and n1["publisher"] == "CNBC Indonesia"
    assert a["data_dates"]["prices"] == local_today().isoformat()
    assert a["price"] == 9290.0 and "not financial advice" in a["note"]
    # Personal data is off by default: the AI isn't told about the watchlist.
    assert a["position"] == "none"
    prompt = fake.prompts[-1]
    assert "[N1] BBCA bagikan dividen interim" in prompt and "[P] Price 9,290 IDR" in prompt
    assert "IHSG +0.0%" in prompt

    # Today's view again: no AI call (no replies left), marked reused.
    again = (await client.post("/api/advisor/stocks/BBCA")).json()
    assert again["reused"] is True and again["id"] == a["id"]
    assert (await client.get("/api/advisor/stocks/BBCA")).json()["id"] == a["id"]
    assert (await client.get("/api/advisor/stocks/TLKM")).json() is None

    _ai(monkeypatch, "not json")
    r = await client.post("/api/advisor/stocks/BBCA", params={"fresh": True})
    assert r.status_code == 503
    assert (await client.post("/api/advisor/stocks/NOPE")).status_code == 404


async def test_track_record(client):
    # BBCA +10% over 20 trading days while IHSG +2%; TLKM -5%.
    closes = [1000.0] * 5 + [1100.0] * 25
    days = await _bars("BBCA", closes, [100.0] * 5 + [102.0] * 25)
    await _bars("TLKM", [1000.0] * 5 + [950.0] * 25)
    async with AsyncSessionLocal() as s:
        then = utcnow() - timedelta(days=30)
        for n, (t, view) in enumerate((("BBCA", "buy"), ("TLKM", "buy"), ("TLKM", "sell"),
                                       ("BBCA", "hold"))):
            s.add(AdviceLog(user_id=client.user_id, ticker=t, style="investor", view=view,
                            confidence="medium", price=1000.0, price_day=days[4],
                            answer={"confidence": "medium"},
                            created_at=then + timedelta(minutes=n)))
        s.add(AdviceLog(user_id=client.user_id, ticker="BBCA", style="investor", view="buy",
                        confidence="low", price=1100.0, price_day=days[-1], answer={},
                        created_at=utcnow()))
        await s.commit()
    rec = (await client.get("/api/advisor/track-record")).json()
    views = {v["view"]: v for v in rec["views"]}
    assert views["buy"] == {"view": "buy", "n": 3, "matured": 2, "went_its_way": 1,
                            "avg_1m": 2.5, "avg_vs_index": 0.5}
    assert views["sell"]["went_its_way"] == 1 and views["hold"]["went_its_way"] == 0
    first = rec["outcomes"][-1]
    assert (first["after_1m"], first["index_1m"], first["went_its_way"]) == (10.0, 2.0, True)
    pending = rec["outcomes"][0]
    assert pending["after_1m"] is None and pending["since"] == 0.0


async def test_exposure(client):
    await _watch(client.user_id, "BBCA")
    await _watch(client.user_id, "ADRO")
    await sync.store([_h("https://n/1", "BBCA laba turun", hours_ago=5)])
    today = local_today()
    async with AsyncSessionLocal() as s:
        await s.execute(update(NewsArticle).values(explanation={
            "summary": "x", "effects": [{"ticker": "BBCA", "effect": "negative", "why": "y"}]}))
        s.add_all([StockProfile(ticker="ADRO", sector="Energy", industry="Thermal Coal"),
                   StockProfile(ticker="BBCA", sector="Financial Services",
                                industry="Banks - Regional")])
        s.add_all(MacroPoint(code="usd_idr", day=today - timedelta(days=n), value=v)
                  for n, v in ((35, 16000.0), (30, 16000.0), (0, 16800.0)))
        await s.commit()
    assert (await client.get("/api/advisor/exposure")).json()["rows"] == []
    rows = {r["ticker"]: r for r in (await client.get(
        "/api/advisor/exposure", params={"scope": "watchlist"})).json()["rows"]}
    bbca = rows["BBCA"]
    assert (bbca["news"], bbca["news_negative"], bbca["position"]) == (1, 1, "watchlist")
    assert bbca["headwinds"] == ["USD/IDR"] and bbca["lean"] == "negative"
    assert bbca["lines_up"] is None  # not rated
    assert rows["ADRO"]["tailwinds"] == ["USD/IDR"] and rows["ADRO"]["lean"] == "positive"


async def test_assistant_tools(client):
    from assistant.tools import TOOLS, ToolContext

    await _bars("BBCA", [9000.0] * 25)
    await _watch(client.user_id, "BBCA")
    tools = {t.spec.name: t for t in TOOLS}
    assert not tools["get_stock_view"].personal
    assert tools["check_exposure"].personal and tools["get_advice_record"].personal
    async with AsyncSessionLocal() as s:
        ctx = ToolContext(s, client.user_id, "investor")
        out: Any = await tools["get_stock_view"].handler(ctx, {"ticker": "bbca"})
        assert out["ticker"] == "BBCA" and out["position"] == "none"
        assert [f["id"] for f in out["facts"]][:2] == ["R", "P"]
        assert "error" in await tools["get_stock_view"].handler(ctx, {"ticker": "NOPE"})  # type: ignore[operator]
        exp: Any = await tools["check_exposure"].handler(ctx, {"scope": "watchlist"})
        assert [r.ticker for r in exp.rows] == ["BBCA"]
        rec: Any = await tools["get_advice_record"].handler(ctx, {})
        assert rec["latest"] == []
