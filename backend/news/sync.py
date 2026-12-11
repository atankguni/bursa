"""
news/sync.py
------------
The worker's news job: fetch every feed, store new headlines with the stocks
and topics they mention, raise "Company news" alerts, and forget old headlines.
"""

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete, select

from alerts.service import record_news_alerts, record_policy_alerts
from clock import utcnow
from config import settings
from database import AsyncSessionLocal
from market.models import Stock
from news.feeds import FEEDS, Headline, fetch
from news.matching import TOPIC_KEYWORDS, StockMatcher, join_topics, split_topics, topics_of
from news.models import NewsArticle, NewsMention
from news.policy import kinds_of, themes_of
from news.schemas import COMPANY_EVENTS, WORLD_SOURCES
from news.world import events_of

log = logging.getLogger("bursa.news")


_ORDER = list(TOPIC_KEYWORDS)


def _ordered(topics: list[str]) -> list[str]:
    return sorted({t for t in topics if t in _ORDER}, key=_ORDER.index)


@dataclass(frozen=True)
class Tags:
    topics: list[str]
    kinds: list[str]
    themes: list[str]
    events: list[str]


def tag(text: str) -> Tags:
    """Topics, policy kinds, themes and world events of a headline. A policy kind
    makes it a policy story, a world event a global one, even when no general
    topic word matched."""
    topics = topics_of(text)
    kinds: list[str] = list(kinds_of(text))
    events: list[str] = list(events_of(text))
    if kinds:
        topics = _ordered([*topics, "policy"])
    if events:
        topics = _ordered([*topics, "global"])
    return Tags(topics, kinds, themes_of(text), events)


async def retag(limit: int = 5000) -> int:
    """Tag headlines stored before policy tagging (themes NULL)."""
    async with AsyncSessionLocal() as session:
        rows = (await session.execute(
            select(NewsArticle).where(NewsArticle.themes.is_(None)).limit(limit)
        )).scalars().all()
        for a in rows:
            t = tag(f"{a.title}\n{a.summary or ''}")
            a.topics = join_topics(_ordered([*split_topics(a.topics), *t.topics]))
            a.policy_kinds = join_topics(t.kinds)
            a.themes = join_topics(t.themes)
            a.world_events = join_topics(t.events)
        await session.commit()
    return len(rows)


async def store(
    headlines: list[Headline], alert_since: datetime | None = None
) -> list[tuple[str, str]]:
    """Store the headlines not seen before; return (ticker, title) of the new ones
    that report a company event and are dated from `alert_since` on, for alerts
    (a feed resurfacing an old story mustn't alert)."""
    if not headlines:
        return []
    unique: dict[str, Headline] = {}
    for h in headlines:  # the same article in two feeds: the first (domestic) one wins
        unique.setdefault(h.url, h)
    async with AsyncSessionLocal() as session:
        seen = set((
            await session.execute(
                select(NewsArticle.url).where(NewsArticle.url.in_(list(unique)))
            )
        ).scalars().all())
        fresh = [h for url, h in unique.items() if url not in seen]
        if not fresh:
            return []
        names = dict((await session.execute(select(Stock.ticker, Stock.name))).tuples().all())
        matcher = StockMatcher(names)
        events: list[tuple[str, str]] = []
        stored = 0
        for h in fresh:
            text = f"{h.title}\n{h.summary or ''}"
            t = tag(text)
            if h.source in WORLD_SOURCES and not t.events:
                continue  # world news is kept only for the big events
            topics = t.topics
            tickers = matcher.tickers(text)
            article = NewsArticle(source=h.source, url=h.url, title=h.title, summary=h.summary,
                                  published_at=h.published_at, topics=join_topics(topics),
                                  policy_kinds=join_topics(t.kinds), themes=join_topics(t.themes),
                                  world_events=join_topics(t.events))
            stored += 1
            session.add(article)
            await session.flush()
            for t in tickers:
                session.add(NewsMention(article_id=article.id, ticker=t))
            recent = alert_since is None or h.published_at >= alert_since
            if recent and COMPANY_EVENTS.intersection(topics):
                events.extend((t, h.title) for t in tickers)
        await session.commit()
    log.info("News: %d new headline(s)", stored)
    return events


async def prune() -> int:
    """Forget headlines older than `news_keep_days`."""
    cutoff = utcnow() - timedelta(days=settings.news_keep_days)
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            delete(NewsArticle).where(NewsArticle.published_at < cutoff)
        )
        await session.commit()
    return int(getattr(result, "rowcount", 0) or 0)


async def sync_news() -> int:
    """Fetch, store, alert, prune. Returns the number of company-event mentions."""
    if not settings.news_enabled:
        return 0
    headlines: list[Headline] = []
    for feed in FEEDS:
        headlines.extend(await fetch(feed))
    started = utcnow()
    events = await store(headlines, alert_since=started - timedelta(days=2))
    await record_news_alerts(events)
    await record_policy_alerts(stored_since=started, published_since=started - timedelta(days=2))
    await retag()
    await prune()
    return len(events)
