"""
news/queries.py
---------------
Reading stored news: which stocks a scope covers, the filtered query, and rows
as API items. Shared by the API and the assistant's news tool.
"""

from sqlalchemy import Select, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from market.models import Stock, StockProfile
from news.feeds import SOURCES
from news.matching import split_topics
from news.models import NewsArticle, NewsMention
from news.policy import BY_THEME, themes_for
from news.schemas import (
    Explanation,
    NewsItem,
    NewsSource,
    PolicyKind,
    Scope,
    ThemeOut,
    Topic,
    WorldEvent,
    is_event,
    is_kind,
    is_topic,
)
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
            policy_kinds=[k for k in split_topics(a.policy_kinds) if is_kind(k)],
            themes=[t for t in split_topics(a.themes or ",") if t in BY_THEME],
            world_events=[e for e in split_topics(a.world_events) if is_event(e)],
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
    policy: bool = False,
    policy_kind: PolicyKind | None = None,
    theme: str | None = None,
    world_event: WorldEvent | None = None,
) -> Select[NewsArticle]:
    query = select(NewsArticle)
    if world_event:
        query = query.where(NewsArticle.world_events.like(f"%,{world_event},%"))
    if policy or policy_kind:
        query = query.where(NewsArticle.policy_kinds != ",")
    if policy_kind:
        query = query.where(NewsArticle.policy_kinds.like(f"%,{policy_kind},%"))
    if theme:
        query = query.where(NewsArticle.themes.like(f"%,{theme},%"))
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


async def _profiles(session: AsyncSession) -> list[tuple[str, str | None, str | None]]:
    rows = await session.execute(
        select(Stock.ticker, StockProfile.sector, StockProfile.industry)
        .outerjoin(StockProfile, StockProfile.ticker == Stock.ticker)
    )
    return [(t, s, i) for t, s, i in rows.all()]


async def themes_with_stocks(session: AsyncSession) -> list[ThemeOut]:
    members: dict[str, list[str]] = {code: [] for code in BY_THEME}
    for ticker, sector, industry in await _profiles(session):
        for code in themes_for(ticker, sector, industry):
            members[code].append(ticker)
    return [ThemeOut(code=t.code, label=t.label, tickers=sorted(members[t.code]))
            for t in BY_THEME.values()]


async def stock_themes(session: AsyncSession, ticker: str) -> list[str]:
    profile = await session.get(StockProfile, ticker)
    return themes_for(ticker, profile.sector if profile else None,
                      profile.industry if profile else None)


def affecting(query: Select[NewsArticle], ticker: str, themes: list[str]) -> Select[NewsArticle]:
    """Policy headlines for a stock: about one of its themes, or naming it."""
    return query.where(NewsArticle.policy_kinds != ",").where(or_(
        NewsArticle.id.in_(select(NewsMention.article_id).where(NewsMention.ticker == ticker)),
        *(NewsArticle.themes.like(f"%,{t},%") for t in themes),
    ))
