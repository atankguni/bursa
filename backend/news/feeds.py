"""
news/feeds.py
-------------
The RSS feeds Bursa reads, and turning a feed into plain headline rows.

Like any RSS reader it keeps only the title, link, time and the feed's own
short summary, credits the source and links to the article. Feeds are fetched
with an honest user agent and no tricks; a feed that refuses is skipped.

Parsing uses the standard library: ElementTree never fetches external entities,
and the bundled expat (2.4+) refuses entity-expansion bombs.
"""

import asyncio
import html
import logging
import re
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

from news.schemas import NewsSource

log = logging.getLogger("bursa.news")

USER_AGENT = "Mozilla/5.0 (compatible; Bursa RSS reader; personal use)"
MAX_BYTES = 3_000_000
SUMMARY_CHARS = 400


@dataclass(frozen=True)
class Feed:
    source: NewsSource
    url: str


SOURCES: dict[NewsSource, tuple[str, str]] = {
    "cnbc": ("CNBC Indonesia", "https://www.cnbcindonesia.com"),
    "antara": ("ANTARA", "https://www.antaranews.com"),
    "idxchannel": ("IDX Channel", "https://www.idxchannel.com"),
    "bbc": ("BBC News", "https://www.bbc.com/news"),
    "aljazeera": ("Al Jazeera", "https://www.aljazeera.com"),
    "cnbcworld": ("CNBC", "https://www.cnbc.com"),
}

FEEDS: list[Feed] = [
    Feed("cnbc", "https://www.cnbcindonesia.com/market/rss"),
    Feed("cnbc", "https://www.cnbcindonesia.com/news/rss"),
    Feed("antara", "https://www.antaranews.com/rss/ekonomi-bursa.xml"),
    Feed("antara", "https://www.antaranews.com/rss/ekonomi.xml"),
    Feed("idxchannel", "https://www.idxchannel.com/rss"),
    # World news: only headlines about a big global event are kept.
    Feed("bbc", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    Feed("aljazeera", "https://www.aljazeera.com/xml/rss/all.xml"),
    Feed("cnbcworld", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100727362"),
    Feed("cnbcworld", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=20910258"),
]


@dataclass(frozen=True)
class Headline:
    source: NewsSource
    url: str
    title: str
    summary: str | None
    published_at: datetime  # UTC


_TAG = re.compile(r"<[^>]+>")


def plain_text(raw: str | None, limit: int = SUMMARY_CHARS) -> str | None:
    """Feed HTML (images, entities, CDATA) as one line of plain text, cut at a word."""
    if not raw:
        return None
    text = " ".join(html.unescape(_TAG.sub(" ", html.unescape(raw))).split())
    if len(text) > limit:
        text = text[:limit].rsplit(" ", 1)[0] + "…"
    return text or None


def _date(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        d = parsedate_to_datetime(raw.strip())
    except (TypeError, ValueError):
        return None
    if d.tzinfo is None:
        return None
    return d.astimezone(UTC)


def parse(source: NewsSource, xml: bytes) -> list[Headline]:
    """The items of an RSS 2.0 document; items without a title, link or date are skipped."""
    root = ET.fromstring(xml)
    out: list[Headline] = []
    for item in root.iter("item"):
        title = plain_text(item.findtext("title"), 300)
        url = (item.findtext("link") or item.findtext("guid") or "").strip()
        when = _date(item.findtext("pubDate"))
        if not title or not url.startswith(("http://", "https://")) or when is None:
            continue
        summary = plain_text(item.findtext("description"))
        if summary and summary.rstrip(".…").casefold() == title.rstrip(".…").casefold():
            summary = None  # some feeds repeat the headline as the summary
        out.append(Headline(
            source=source,
            url=url[:500],
            title=title,
            summary=summary,
            published_at=when,
        ))
    return out


def _download(url: str, timeout: float) -> bytes:
    req = urllib.request.Request(url, headers={
        "User-Agent": USER_AGENT,
        "Accept": "application/rss+xml, application/xml;q=0.9, */*;q=0.5",
    })
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - fixed https URLs
        return resp.read(MAX_BYTES)


async def fetch(feed: Feed, timeout: float = 20.0) -> list[Headline]:
    """One feed's headlines; [] (logged) when it fails or refuses."""
    try:
        body = await asyncio.to_thread(_download, feed.url, timeout)
        return parse(feed.source, body)
    except Exception as exc:  # noqa: BLE001 - one bad feed must not stop the others
        log.warning("News feed %s failed: %s", feed.url, exc)
        return []
