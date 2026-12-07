"""
news/queries.py
---------------
Reading stored news: which stocks a scope covers, the filtered query, and rows
as API items. Shared by the API and the assistant's news tool.
"""

from sqlalchemy import Select, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from market.models import StockProfile
from news.feeds import SOURCES
from news.matching import split_topics
from news.models import NewsArticle, NewsMention
from news.schemas import Explanation, NewsItem, NewsSource, Scope, Topic, is_topic
from portfolio.holdings import build_portfolio
from portfolio.models import Watchlist


async def _holdings(session: AsyncSession, user_id: int) -> set[str]:
    _, holdings = await build_portfolio(session, user_id)
    return {h.ticker for h in holdings}


async def _watchlist(session: AsyncSession, user_id: int) -> set[str]:
    rows = await session.execute(select(Watchlist.ticker).where(Watchlist.user_id == user_id))
    return set(rows.scalars().all())


async def scope_tickers(session: AsyncSession, user_id: int, scope: Scope) -> set[str] | None:
    """The stocks a scope covers (None: all news)."""
    if scope == "all":
        return None
    held = await _holdings(session, user_id) if scope in ("holdings", "mine") else set()
    watched = await _watchlist(session, user_id) if scope in ("watchlist", "mine") else set()
    return held | watched


async def to_items(session: AsyncSession, rows: list[NewsArticle]) -> list[NewsItem]:
    ids = [a.id for a in rows]
    mentions: dict[int, list[str]] = {}
    if ids:
        for article_id, ticker in (
            await session.execute(
                select(NewsMention.article_id, NewsMention.ticker)
                .where(NewsMention.article_id.in_(ids))
                .order_by(NewsMention.ticker)
            )
        ).tuples():
            mentions.setdefault(article_id, []).append(ticker)
    return [
        NewsItem(
            id=a.id,
            source=a.source,
            source_name=SOURCES[a.source][0],
            url=a.url,
            title=a.title,
            summary=a.summary,
            published_at=a.published_at,
            tickers=mentions.get(a.id, []),
            topics=[t for t in split_topics(a.topics) if is_topic(t)],
            explanation=Explanation.model_validate(a.explanation) if a.explanation else None,
        )
        for a in rows
    ]


def filtered(
    tickers: set[str] | None,
    topic: Topic | None = None,
    source: NewsSource | None = None,
    q: str | None = None,
    with_stocks: bool = False,
    sector: str | None = None,
) -> Select[NewsArticle]:
    query = select(NewsArticle)
    if sector:
        query = query.where(NewsArticle.id.in_(
            select(NewsMention.article_id)
            .join(StockProfile, StockProfile.ticker == NewsMention.ticker)
            .where(StockProfile.sector == sector)
        ))
    if with_stocks and tickers is None:
        query = query.where(NewsArticle.id.in_(select(NewsMention.article_id)))
    if tickers is not None:
        query = query.where(NewsArticle.id.in_(
            select(NewsMention.article_id).where(NewsMention.ticker.in_(sorted(tickers)))
        ))
    if topic is not None:
        query = query.where(NewsArticle.topics.like(f"%,{topic},%"))
    if source is not None:
        query = query.where(NewsArticle.source == source)
    if q:
        like = f"%{q.strip()}%"
        query = query.where(or_(NewsArticle.title.ilike(like), NewsArticle.summary.ilike(like)))
    return query
