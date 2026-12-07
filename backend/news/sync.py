"""
news/sync.py
------------
The worker's news job: fetch every feed, store new headlines with the stocks
and topics they mention, raise "Company news" alerts, and forget old headlines.
"""

import logging
from datetime import datetime, timedelta

from sqlalchemy import delete, select

from alerts.service import record_news_alerts
from clock import utcnow
from config import settings
from database import AsyncSessionLocal
from market.models import Stock
from news.feeds import FEEDS, Headline, fetch
from news.matching import TOPIC_KEYWORDS, StockMatcher, join_topics, split_topics, topics_of
from news.models import NewsArticle, NewsMention
from news.policy import kinds_of, themes_of
from news.schemas import COMPANY_EVENTS

log = logging.getLogger("bursa.news")


_ORDER = list(TOPIC_KEYWORDS)


def _ordered(topics: list[str]) -> list[str]:
    return sorted({t for t in topics if t in _ORDER}, key=_ORDER.index)


def tag(text: str) -> tuple[list[str], list[str], list[str]]:
    """Topics, policy kinds and themes of a headline. A policy kind makes it a
    policy story even when no general policy word matched."""
    topics = topics_of(text)
    kinds: list[str] = list(kinds_of(text))
    if kinds:
        topics = _ordered([*topics, "policy"])
    return topics, kinds, themes_of(text)


async def retag(limit: int = 5000) -> int:
    """Tag headlines stored before policy tagging (themes NULL)."""
    async with AsyncSessionLocal() as session:
        rows = (await session.execute(
            select(NewsArticle).where(NewsArticle.themes.is_(None)).limit(limit)
        )).scalars().all()
        for a in rows:
            topics, kinds, themes = tag(f"{a.title}\n{a.summary or ''}")
            a.topics = join_topics(_ordered([*split_topics(a.topics), *topics]))
            a.policy_kinds = join_topics(kinds)
            a.themes = join_topics(themes)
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
    unique = {h.url: h for h in headlines}  # the same article in two feeds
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
        for h in fresh:
            text = f"{h.title}\n{h.summary or ''}"
            topics, kinds, themes = tag(text)
            tickers = matcher.tickers(text)
            article = NewsArticle(source=h.source, url=h.url, title=h.title, summary=h.summary,
                                  published_at=h.published_at, topics=join_topics(topics),
                                  policy_kinds=join_topics(kinds), themes=join_topics(themes))
            session.add(article)
            await session.flush()
            for t in tickers:
                session.add(NewsMention(article_id=article.id, ticker=t))
            recent = alert_since is None or h.published_at >= alert_since
            if recent and COMPANY_EVENTS.intersection(topics):
                events.extend((t, h.title) for t in tickers)
        await session.commit()
    log.info("News: %d new headline(s)", len(fresh))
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
    events = await store(headlines, alert_since=utcnow() - timedelta(days=2))
    await record_news_alerts(events)
    await retag()
    await prune()
    return len(events)
