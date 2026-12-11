"""News: matching rules, feed parsing, storing and alerts, the API, AI explanations."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import select

import news.feeds as feeds
from alerts.models import AlertEvent
from assistant.providers import AssistantMessage, ProviderBusyError
from clock import utcnow
from config import settings
from database import AsyncSessionLocal
from market.models import StockProfile
from news import explain as explain_mod
from news import sync
from news.feeds import Headline, parse, plain_text
from news.matching import StockMatcher, clean_name, split_topics, topics_of
from news.models import NewsArticle, NewsMention
from news.schemas import NewsSource
from portfolio.models import Watchlist
from tests.conftest import make_user, signed_in

NAMES = {
    "BBCA": "PT Bank Central Asia Tbk.",
    "ANTM": "Aneka Tambang (Persero) Tbk.",
    "EMAS": "Merdeka Gold Resources Tbk.",
    "GOTO": "GoTo Gojek Tokopedia Tbk.",
    "BANK": "Bank Aladin Syariah Tbk.",
    "BBRI": "Bank Rakyat Indonesia (Persero) Tbk.",
    "TLKM": "Telkom Indonesia",
    "ASRI": "Alam Sutera Realty Tbk.",
}


# --------------------------------------------------------------------------- #
# Matching
# --------------------------------------------------------------------------- #
def test_codes_names_and_word_codes():
    m = StockMatcher(NAMES)
    assert m.tickers("Saham BBCA dan ANTM menguat") == ["ANTM", "BBCA"]
    assert m.tickers("Laba Bank Central Asia naik 10%") == ["BBCA"]
    assert m.tickers("Aneka Tambang catat rekor") == ["ANTM"]
    # Ordinary words need context.
    assert m.tickers("HARGA EMAS DUNIA NAIK") == []
    assert m.tickers("Saham EMAS melonjak") == ["EMAS"]
    assert m.tickers("Merdeka Gold (EMAS) rights issue") == ["EMAS"]
    assert m.tickers("BANK sentral") == []
    assert m.tickers("Program ASRI diluncurkan") == []
    # Short names the news uses; those in capitals only in capitals.
    assert m.tickers("Laba BRI dan Telkom naik") == ["BBRI", "TLKM"]
    assert m.tickers("bri dan telkom") == ["TLKM"]
    # Lower case and unknown codes don't count; "(Laba)" isn't a code.
    assert m.tickers("bbca naik, XXXX turun (Laba) (IHSG)") == []


def test_clean_name():
    assert clean_name("PT Bank Central Asia Tbk.") == "Bank Central Asia"
    assert clean_name("Aneka Tambang (Persero) Tbk") == "Aneka Tambang"


def test_topics():
    assert topics_of("BBCA bagikan dividen interim") == ["dividend"]
    assert topics_of("Laba bersih ANTM kuartal III naik") == ["results"]
    assert topics_of("Emiten gelar RUPS, setujui HMETD") == ["rights_issue", "agm"]
    assert topics_of("BEI suspensi saham XYZ karena UMA") == ["suspension"]
    # Acronyms in capitals only: "uma" and "rups" in lower case don't count.
    assert topics_of("rumah uma dan rups") == []
    assert topics_of("Harga batu bara turun, rupiah melemah, perang dagang") == [
        "macro", "commodity", "global"]
    assert topics_of("OJK terbitkan peraturan baru") == ["policy"]
    # A regulator's "sanksi" is policy, not world politics.
    assert topics_of("OJK jatuhkan sanksi administratif") == ["policy"]
    assert split_topics(",results,dividend,") == ["results", "dividend"]


# --------------------------------------------------------------------------- #
# Feeds
# --------------------------------------------------------------------------- #
RSS = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/">
<channel><title>x</title>
<item>
  <guid>https://example.com/a</guid>
  <pubDate>Mon, 07 Dec 2026 18:20:22 +0700</pubDate>
  <title><![CDATA[BBCA Bagikan Dividen Rp 50]]></title>
  <description><![CDATA[ <img src="x.jpg"/> PT Bank Central Asia &amp; anak usaha
     membagikan dividen.]]></description>
</item>
<item>
  <title>No date</title><link>https://example.com/b</link>
</item>
<item>
  <title>Video: Same twice</title><link>https://example.com/d</link>
  <pubDate>Mon, 07 Dec 2026 16:00:00 +0700</pubDate>
  <description>Video: Same twice.</description>
</item>
<item>
  <title>Antara style</title><link>https://example.com/c</link>
  <pubDate>Mon, 07 Dec 2026 16:55:31 +0700</pubDate>
  <description>&lt;img src="y.jpg" /&gt;IHSG ditutup melemah</description>
</item>
</channel></rss>"""


def test_parse_rss():
    rows = parse("cnbc", RSS)
    assert [r.url for r in rows] == [
        "https://example.com/a", "https://example.com/d", "https://example.com/c"]
    assert rows[1].summary is None  # only repeated the headline
    a = rows[0]
    assert a.title == "BBCA Bagikan Dividen Rp 50"
    assert a.summary == "PT Bank Central Asia & anak usaha membagikan dividen."
    assert a.published_at == datetime(2026, 12, 7, 11, 20, 22, tzinfo=UTC)
    assert rows[2].summary == "IHSG ditutup melemah"


def test_plain_text_is_cut_at_a_word():
    assert plain_text("word " * 200, 20) == "word word word word…"
    assert plain_text("  ") is None


# --------------------------------------------------------------------------- #
# Storing and alerts
# --------------------------------------------------------------------------- #
def _h(url, title, summary=None, hours_ago=1, source: NewsSource = "cnbc"):
    return Headline(source=source, url=url, title=title, summary=summary,
                    published_at=utcnow() - timedelta(hours=hours_ago))


async def test_store_once_with_stocks_and_topics(db):
    heads = [
        _h("https://x/1", "BBCA bagikan dividen interim"),
        _h("https://x/1", "BBCA bagikan dividen interim", source="antara"),  # same link twice
        _h("https://x/2", "IHSG ditutup melemah"),
        _h("https://x/3", "Laba ANTM naik", hours_ago=24 * 5),  # too old to alert
    ]
    events = await sync.store(heads, alert_since=utcnow() - timedelta(days=2))
    assert events == [("BBCA", "BBCA bagikan dividen interim")]
    assert await sync.store(heads) == []  # nothing new the second time
    async with AsyncSessionLocal() as s:
        articles = (await s.execute(select(NewsArticle).order_by(NewsArticle.url))).scalars().all()
        mentions = (await s.execute(select(NewsMention.ticker))).scalars().all()
    assert [a.url for a in articles] == ["https://x/1", "https://x/2", "https://x/3"]
    assert articles[0].topics == ",dividend,"
    assert sorted(mentions) == ["ANTM", "BBCA"]


async def test_sync_alerts_and_prunes(client, monkeypatch):
    r = await client.post("/api/alerts", json={"ticker": "BBCA", "type": "company_news"})
    assert r.status_code == 201
    await client.post("/api/alerts", json={"ticker": "ANTM", "type": "company_news"})
    fresh = _h("https://x/9", "BBCA umumkan buyback saham").published_at

    def download(url, timeout):
        if "antaranews" in url:
            raise OSError("refused")  # one failing feed doesn't stop the others
        return f"""<rss><channel><item><title>BBCA umumkan buyback saham</title>
            <link>https://x/9</link><pubDate>{fresh:%a, %d %b %Y %H:%M:%S +0000}</pubDate>
            </item><item><title>Old story</title><link>https://x/old</link>
            <pubDate>Mon, 01 Jan 2024 10:00:00 +0700</pubDate></item></channel></rss>""".encode()

    monkeypatch.setattr(feeds, "_download", download)
    assert await sync.sync_news() == 1
    async with AsyncSessionLocal() as s:
        events = (await s.execute(select(AlertEvent))).scalars().all()
        urls = (await s.execute(select(NewsArticle.url))).scalars().all()
    assert [e.message for e in events] == ["BBCA news: BBCA umumkan buyback saham"]
    assert urls == ["https://x/9"]  # the 2024 story is past news_keep_days
    assert await sync.sync_news() == 0  # already stored: no second alert

    monkeypatch.setattr(settings, "news_enabled", False)
    assert await sync.sync_news() == 0


# --------------------------------------------------------------------------- #
# API
# --------------------------------------------------------------------------- #
async def _seed_news():
    await sync.store([
        _h("https://x/1", "BBCA bagikan dividen interim", hours_ago=1),
        _h("https://x/2", "Harga nikel naik, ANTM menguat", hours_ago=2, source="antara"),
        _h("https://x/3", "Rupiah melemah terhadap dolar", hours_ago=3, source="idxchannel"),
    ])


async def _watch(user_id: int, ticker: str) -> None:
    async with AsyncSessionLocal() as s:
        s.add(Watchlist(user_id=user_id, ticker=ticker))
        await s.commit()


async def test_list_and_filter(client):
    await _seed_news()
    page = (await client.get("/api/news")).json()
    assert [i["url"] for i in page["items"]] == ["https://x/1", "https://x/2", "https://x/3"]
    assert page["total"] == 3 and page["last_fetched_at"]
    first = page["items"][0]
    assert first["source_name"] == "CNBC Indonesia" and first["tickers"] == ["BBCA"]
    assert first["topics"] == ["dividend"]

    get = lambda **p: client.get("/api/news", params=p)  # noqa: E731
    assert [i["url"] for i in (await get(ticker="antm")).json()["items"]] == ["https://x/2"]
    assert [i["url"] for i in (await get(topic="macro")).json()["items"]] == ["https://x/3"]
    assert [i["url"] for i in (await get(source="antara")).json()["items"]] == ["https://x/2"]
    assert [i["url"] for i in (await get(q="nikel")).json()["items"]] == ["https://x/2"]
    assert [i["url"] for i in (await get(with_stocks="true")).json()["items"]] == [
        "https://x/1", "https://x/2"]
    async with AsyncSessionLocal() as s:
        s.add(StockProfile(ticker="ANTM", sector="Basic Materials", industry="Gold"))
        await s.commit()
    assert [i["url"] for i in (await get(sector="Basic Materials")).json()["items"]] == [
        "https://x/2"]
    assert (await get(scope="watchlist")).json()["total"] == 0

    await _watch(client.user_id, "ANTM")
    assert [i["url"] for i in (await get(scope="mine")).json()["items"]] == ["https://x/2"]
    sources = (await client.get("/api/news/sources")).json()
    assert {s["source"] for s in sources} == {"cnbc", "antara", "idxchannel", "bbc",
                                             "aljazeera", "cnbcworld"}


class _FakeAI:
    name = "fake"

    def __init__(self, *replies):
        self.replies = list(replies)
        self.prompts: list[str] = []

    async def complete(self, *, model, system, messages, tools, allow_tools=True):
        self.prompts.append(messages[0].text)
        step = self.replies.pop(0)
        if isinstance(step, Exception):
            raise step
        return AssistantMessage(text=step)


REPLY = """```json
{"summary": "BCA will pay an interim dividend (dividen interim).",
 "effects": [{"ticker": "BBCA", "effect": "Positive", "why": "Cash to shareholders."},
             {"ticker": "TLKM", "effect": "negative", "why": "Not in the news."}]}
```"""


async def test_explain_is_made_once_and_cached(client, monkeypatch):
    await _seed_news()
    ai = _FakeAI(ProviderBusyError("busy"), REPLY)
    monkeypatch.setattr(explain_mod, "resolve_chain", lambda: [(ai, "m1"), (ai, "m2")])
    import assistant.service as service

    monkeypatch.setattr(service, "resolve_chain", lambda: [(ai, "m1")])
    item = (await client.get("/api/news", params={"ticker": "BBCA"})).json()["items"][0]
    r = await client.post(f"/api/news/{item['id']}/explain")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["summary"].startswith("BCA will pay")
    # Only stocks the article mentions; the effect normalised.
    assert body["effects"] == [
        {"ticker": "BBCA", "effect": "positive", "why": "Cash to shareholders."}]
    assert body["model"] == "m2"
    assert "Headline: BBCA bagikan dividen interim" in ai.prompts[-1]
    assert "- BBCA: Bank Central Asia" in ai.prompts[-1]

    # Stored: another user gets it without a new AI call (no replies left).
    await make_user("bob@example.com")
    async with await signed_in("bob@example.com") as bob:
        again = await bob.post(f"/api/news/{item['id']}/explain")
        assert again.json()["summary"] == body["summary"]
        listed = (await bob.get("/api/news", params={"ticker": "BBCA"})).json()["items"][0]
        assert listed["explanation"]["summary"] == body["summary"]


async def test_explain_errors(client, monkeypatch):
    await _seed_news()
    item = (await client.get("/api/news")).json()["items"][0]
    import assistant.service as service

    monkeypatch.setattr(service, "resolve_chain", lambda: [])
    assert (await client.post(f"/api/news/{item['id']}/explain")).status_code == 503
    assert (await client.post("/api/news/9999/explain")).status_code == 404

    ai = _FakeAI("not json")
    monkeypatch.setattr(service, "resolve_chain", lambda: [(ai, "m")])
    monkeypatch.setattr(explain_mod, "resolve_chain", lambda: [(ai, "m")])
    r = await client.post(f"/api/news/{item['id']}/explain")
    assert r.status_code == 503 and "couldn't explain" in r.json()["detail"]


def test_read_reply_rejects_empty():
    with pytest.raises(ValueError):
        explain_mod.read_reply('{"summary": ""}', {"BBCA"})


async def test_assistant_news_tools(client):
    from assistant.tools import TOOLS, ToolContext

    await _seed_news()
    await _watch(client.user_id, "BBCA")
    tools = {t.spec.name: t for t in TOOLS}
    assert tools["get_my_news"].personal and not tools["get_news"].personal
    async with AsyncSessionLocal() as s:
        ctx = ToolContext(s, client.user_id, "investor")
        out: Any = await tools["get_news"].handler(ctx, {"ticker": "ANTM"})
        assert [a["title"] for a in out["articles"]] == ["Harga nikel naik, ANTM menguat"]
        assert "not full articles" in out["note"]
        # get_news can't be steered into personal data; get_my_news reads it.
        out: Any = await tools["get_news"].handler(ctx, {"_mine": True, "mine": True})
        assert len(out["articles"]) == 3  # all news, not just the watchlist
        out: Any = await tools["get_my_news"].handler(ctx, {})
        assert [a["stocks"] for a in out["articles"]] == [["BBCA"]]
