"""World events: tagging, world feeds kept only for big events, and "World this week"
(indicators moved, sectors and your stocks exposed through the macro links)."""

from datetime import timedelta

from sqlalchemy import select

from clock import local_today
from database import AsyncSessionLocal
from macro.models import MacroPoint
from market.models import StockProfile
from news import sync
from news.models import NewsArticle
from news.world import events_of
from tests.test_news import _h, _watch


def test_events_of():
    assert events_of("Israel launches airstrikes on Iran, oil jumps") == ["war"]
    assert events_of("US and China edge toward trade deal as tariffs bite") == ["trade"]
    # A trade war isn't a war.
    assert events_of("Trade war fears return") == ["trade"]
    assert events_of("Perang dagang AS-China memanas") == ["trade"]
    assert events_of("Perang di Timur Tengah meluas") == ["war"]
    # A regulator's fine isn't sanctions; "fed up" isn't the Fed.
    assert events_of("OJK jatuhkan sanksi administratif") == []
    assert events_of("Investors fed up with delays") == []
    assert events_of("The Fed holds rates; Powell signals cuts") == ["central_bank"]
    assert events_of("OPEC+ agrees deeper output cut") == ["opec"]
    assert events_of("China's economy slows as exports fall") == ["china"]
    assert events_of("Sanctions on Russian nickel widen") == ["sanctions"]
    assert events_of("Medieval church unearthed in Sudan") == []
    assert events_of("Israel launches strikes on Iran") == ["war"]
    # War words only count in the title.
    assert events_of("Battle against armed gangs in Haiti\nPolice and troops moved in") == []
    assert events_of("Euro zone inflation eases\nthe war in Ukraine…") == []


async def test_world_feeds_keep_only_big_events(db):
    await sync.store([
        _h("https://w/1", "Missile strikes hit oil depot near Hormuz", source="bbc"),
        _h("https://w/2", "Medieval church unearthed in Sudan", source="aljazeera"),
        _h("https://w/3", "Harga minyak naik di tengah perang", source="cnbc"),
        _h("https://w/4", "BBCA bagikan dividen interim", source="cnbc"),
        _h("https://w/4", "BBCA bagikan dividen interim", source="cnbcworld"),  # first wins
    ])
    async with AsyncSessionLocal() as s:
        rows = {a.url: a for a in (await s.execute(select(NewsArticle))).scalars()}
    assert sorted(rows) == ["https://w/1", "https://w/3", "https://w/4"]
    assert rows["https://w/1"].world_events == ",war,opec,"
    assert rows["https://w/1"].topics.endswith(",global,")
    assert rows["https://w/3"].world_events == ",war,"
    assert rows["https://w/4"].source == "cnbc" and rows["https://w/4"].world_events == ","


async def test_world_week(client):
    await sync.store([
        _h("https://w/1", "Israel launches strikes on Iran; oil jumps", source="bbc"),
        _h("https://w/2", "Ceasefire talks stall as war widens", hours_ago=30, source="aljazeera"),
        _h("https://w/3", "Fed holds rates, Powell cautious", hours_ago=40, source="cnbcworld"),
        _h("https://w/9", "Missiles hit port", hours_ago=24 * 10, source="bbc"),  # too old
    ])
    today = local_today()
    async with AsyncSessionLocal() as s:
        s.add_all(MacroPoint(code="oil", day=today - timedelta(days=n), value=v)
                  for n, v in ((8, 80.0), (7, 80.0), (0, 88.0)))
        s.add_all([StockProfile(ticker="MEDC", sector="Energy", industry="Oil & Gas E&P"),
                   StockProfile(ticker="GIAA", sector="Industrials", industry="Airlines")])
        await s.commit()
    await _watch(client.user_id, "GIAA")

    week = (await client.get("/api/news/world")).json()
    assert [(e["kind"], e["count"]) for e in week["events"]] == [("war", 2),
                                                                  ("central_bank", 1)]
    war = week["events"][0]
    assert war["label"] == "War and conflict"
    assert [h["url"] for h in war["headlines"]] == ["https://w/1", "https://w/2"]
    oil = war["indicators"][0]
    assert (oil["code"], oil["usually"], oil["change"], oil["span"]) == ("oil", "up", 10.0, "1W")
    assert war["indicators"][1]["change"] is None  # no gold prices yet
    sectors = {(x["label"], x["sign"]): x["tickers"] for x in war["sectors"]}
    assert "MEDC" in sectors[("Oil and gas producers and services", 1)]
    # Your stocks, through the indicators only: oil up 10% hurts an airline.
    assert {"ticker": "GIAA", "indicator": "oil", "label": "Airlines",
            "effect": "headwind"} in war["mine"]

    assert (await client.get("/api/news", params={"world_event": "war"})).json()["total"] == 3
    assert (await client.get("/api/news/world", params={"days": 31})).status_code == 422


async def test_assistant_world_tool(client):
    from typing import Any

    from assistant.tools import TOOLS, ToolContext

    await sync.store([_h("https://w/1", "OPEC+ agrees deeper output cut", source="cnbcworld")])
    tools = {t.spec.name: t for t in TOOLS}
    assert not tools["get_world_events"].personal
    async with AsyncSessionLocal() as s:
        ctx = ToolContext(s, client.user_id, "investor")
        out: Any = await tools["get_world_events"].handler(ctx, {"days": 3})
        (opec,) = out["events"]
        assert opec["event"] == "OPEC and oil supply" and opec["headlines"] == 1
        assert opec["indicators"][0]["code"] == "oil" and "mine" not in opec
        out = await tools["get_news"].handler(ctx, {"world_event": "opec"})
        assert out["articles"][0]["world_events"] == ["opec"]
