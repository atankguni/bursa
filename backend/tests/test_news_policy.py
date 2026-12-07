"""Policy news: kinds and themes, backfill, filters, the timeline feed for a stock,
and the AI's policy reading."""

from typing import Any

from sqlalchemy import select, update

from database import AsyncSessionLocal
from market.models import StockProfile
from news import explain as explain_mod
from news import sync
from news.explain import PolicyDraft, read_policy
from news.models import NewsArticle
from news.policy import kinds_of, themes_for, themes_of
from tests.test_news import _FakeAI, _h


def test_kinds_and_themes():
    text = "Pemerintah larang ekspor bauksit, royalti batu bara naik mulai 2027"
    assert kinds_of(text) == ["export", "royalty"]
    assert kinds_of("Larangan ekspor bauksit berlaku Juni") == ["export"]
    assert themes_of(text) == ["coal", "minerals"]
    assert kinds_of("Cukai rokok naik 10% tahun depan") == ["tax"]
    assert themes_of("Cukai rokok naik 10% tahun depan") == ["tobacco"]
    assert kinds_of("OJK terbitkan POJK free float baru") == ["market_rule"]
    # "HET" counts only in capitals.
    assert kinds_of("HET beras naik") == ["price"] and kinds_of("het beras") == []
    assert kinds_of("Laba BBCA naik 10%") == [] and themes_of("Laba BBCA naik") == []
    # Tax revenue in passing isn't tax policy; a new rate is.
    assert kinds_of("Cadangan devisa naik, didorong sukuk dan pajak") == []
    assert kinds_of("Tarif PPN naik jadi 12%") == ["tax"]


def test_themes_for_stocks():
    assert themes_for("ADRO", "Energy", "Thermal Coal") == ["coal"]
    assert themes_for("GGRM", "Consumer Defensive", "Tobacco") == ["tobacco"]
    # A plantation filed as food is palm oil, not food.
    assert themes_for("SSMS", "Consumer Defensive", "Packaged Foods") == ["palm_oil"]
    assert themes_for("BBCA", "Financial Services", "Banks - Regional") == ["banks"]
    assert themes_for("ASII", None, None) == ["autos"]


async def _seed() -> None:
    await sync.store([
        _h("https://p/1", "Cukai rokok naik 10% mulai 2027", hours_ago=1),
        _h("https://p/2", "Pemerintah larang ekspor bauksit, ANTM siapkan smelter",
           hours_ago=2),
        _h("https://p/3", "OJK terbitkan POJK free float baru", hours_ago=3),
        _h("https://p/4", "BBCA bagikan dividen interim", hours_ago=4),
    ])
    async with AsyncSessionLocal() as s:
        s.add_all([StockProfile(ticker="GGRM", sector="Consumer Defensive", industry="Tobacco"),
                   StockProfile(ticker="BBCA", sector="Financial Services",
                                industry="Banks - Regional")])
        await s.commit()


async def test_store_tags_and_backfill(db):
    await _seed()
    async with AsyncSessionLocal() as s:
        rows = {a.url: a for a in (await s.execute(select(NewsArticle))).scalars()}
    assert rows["https://p/1"].policy_kinds == ",tax," and rows["https://p/1"].themes == ",tobacco,"
    assert rows["https://p/1"].topics == ",policy,"  # a policy kind makes it a policy story
    assert rows["https://p/4"].policy_kinds == "," and rows["https://p/4"].themes == ","

    # Stored before policy tagging: themes NULL until the next sync tags them.
    async with AsyncSessionLocal() as s:
        await s.execute(update(NewsArticle).values(themes=None, policy_kinds=",",
                                                   topics=",dividend,"))
        await s.commit()
    assert await sync.retag() == 4
    async with AsyncSessionLocal() as s:
        a = (await s.execute(select(NewsArticle).where(NewsArticle.url == "https://p/2"))).scalar_one()
    assert a.policy_kinds == ",export," and a.themes == ",minerals,"
    assert a.topics == ",dividend,policy,commodity,"  # kept what it had, in topic order
    assert await sync.retag() == 0


async def test_policy_filters_and_themes(client):
    await _seed()

    async def urls(**params: Any) -> list[str]:
        r = await client.get("/api/news", params=params)
        assert r.status_code == 200, r.text
        return [i["url"] for i in r.json()["items"]]

    assert await urls(policy="true") == ["https://p/1", "https://p/2", "https://p/3"]
    assert await urls(policy_kind="export") == ["https://p/2"]
    assert await urls(policy="true", theme="tobacco") == ["https://p/1"]
    assert (await client.get("/api/news", params={"theme": "nope"})).status_code == 422
    # For a stock: policy about its themes (GGRM: tobacco), or naming it (ANTM).
    assert await urls(affects="ggrm") == ["https://p/1"]
    assert await urls(affects="ANTM") == ["https://p/2"]
    assert await urls(affects="BBCA") == []  # its dividend isn't policy

    item = (await client.get("/api/news", params={"policy_kind": "tax"})).json()["items"][0]
    assert item["policy_kinds"] == ["tax"] and item["themes"] == ["tobacco"]
    themes = {t["code"]: t for t in (await client.get("/api/news/themes")).json()}
    assert themes["tobacco"]["label"] == "Tobacco" and themes["tobacco"]["tickers"] == ["GGRM"]
    assert "UNTR" in themes["coal"]["tickers"]  # named in the rule, no profile needed


POLICY_REPLY = """{"summary": "Excise on cigarettes (cukai rokok) rises 10% from 2027.",
 "effects": [],
 "policy": {"what_changed": "The finance ministry raised tobacco excise by 10%.",
            "starts": "1 January 2027", "gains": ["Banks"], "loses": ["tobacco", "Tobacco"]}}"""


async def test_policy_reading(client, monkeypatch):
    await _seed()
    ai = _FakeAI(POLICY_REPLY, POLICY_REPLY)
    monkeypatch.setattr(explain_mod, "resolve_chain", lambda: [(ai, "m")])
    import assistant.service as service

    monkeypatch.setattr(service, "resolve_chain", lambda: [(ai, "m")])
    item = (await client.get("/api/news", params={"policy_kind": "tax"})).json()["items"][0]
    body = (await client.post(f"/api/news/{item['id']}/explain")).json()
    # Gains and losses only from the groups given ("Banks" wasn't), in their spelling.
    assert body["policy"] == {"what_changed": "The finance ministry raised tobacco excise by 10%.",
                              "starts": "1 January 2027", "gains": [], "loses": ["Tobacco"]}
    assert "Groups:\n- Tobacco" in ai.prompts[-1]

    # An explanation stored before policy readings existed is made again, once.
    async with AsyncSessionLocal() as s:
        a = await s.get(NewsArticle, item["id"])
        assert a is not None
        a.explanation = {k: v for k, v in body.items() if k != "policy"}
        await s.commit()
    again = (await client.post(f"/api/news/{item['id']}/explain")).json()
    assert again["policy"]["loses"] == ["Tobacco"] and ai.replies == []
    assert (await client.post(f"/api/news/{item['id']}/explain")).json() == again


def test_read_policy():
    assert read_policy(None, ["Coal"]) is None
    assert read_policy(PolicyDraft(what_changed="  "), ["Coal"]) is None
    p = read_policy(PolicyDraft(what_changed="Royalty up", starts="not stated",
                            gains=["coal"], loses=["ADRO", "PTBA"]), ["Coal", "ADRO"])
    assert p is not None and p.starts is None and p.gains == ["Coal"] and p.loses == ["ADRO"]


async def test_assistant_policy_news(client):
    from assistant.tools import TOOLS, ToolContext

    await _seed()
    tool = {t.spec.name: t for t in TOOLS}["get_news"]
    async with AsyncSessionLocal() as s:
        ctx = ToolContext(s, client.user_id, "investor")
        out: Any = await tool.handler(ctx, {"policy": True})
        assert len(out["articles"]) == 3
        out = await tool.handler(ctx, {"theme": "tobacco"})
        assert [a["themes"] for a in out["articles"]] == [["Tobacco"]]
        assert out["articles"][0]["policy_kinds"] == ["tax"]
        out = await tool.handler(ctx, {"theme": "made-up"})  # ignored, not an error
        assert len(out["articles"]) == 4
