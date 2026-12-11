"""
news/routes.py
--------------
/api/news: stored headlines, filtered by the stocks you hold or watch, a stock,
topic, source or words; and the AI's explanation of one headline.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from accounts.models import User
from assistant.service import AssistantUnavailable, spend_question
from deps import current_user, get_session
from market.models import Stock
from news.explain import explain
from news.feeds import SOURCES
from news.matching import split_topics
from news.models import NewsArticle, NewsMention
from news.policy import BY_THEME, is_theme
from news.queries import (
    affecting,
    filtered,
    scope_tickers,
    stock_themes,
    themes_with_stocks,
    to_items,
)
from news.schemas import (
    Explanation,
    NewsPage,
    NewsSource,
    PolicyKind,
    Scope,
    SourceOut,
    ThemeOut,
    Topic,
    WorldEvent,
    WorldWeek,
)
from news.world_week import world_week
from schemas import stock_code

router = APIRouter(prefix="/api/news", tags=["news"])


@router.get("", response_model=NewsPage)
async def list_news(
    scope: Scope = "all",
    ticker: str | None = Query(None, max_length=12),
    topic: Topic | None = None,
    source: NewsSource | None = None,
    q: str | None = Query(None, max_length=60),
    with_stocks: bool = Query(False, description="Only headlines that mention an IDX stock"),
    sector: str | None = Query(None, max_length=64, description="Mentions a stock in it"),
    policy: bool = Query(False, description="Only government policy and regulation"),
    policy_kind: PolicyKind | None = None,
    theme: str | None = Query(None, max_length=24, description="A code from /themes"),
    world_event: WorldEvent | None = None,
    affects: str | None = Query(
        None, max_length=12,
        description="Policy headlines for this stock: about its themes or naming it"),
    limit: int = Query(30, ge=1, le=100),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_session),
    user: User = Depends(current_user),
) -> NewsPage:
    """Headlines, newest first. `ticker` narrows to one stock (and ignores `scope`);
    `scope` mine = holdings and watchlist."""
    if theme is not None and not is_theme(theme):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Unknown theme: {theme}")
    tickers = {stock_code(ticker)} if ticker else await scope_tickers(session, user.id, scope)
    query = filtered(tickers, topic, source, q, with_stocks, sector, policy, policy_kind, theme,
                     world_event)
    if affects:
        code = stock_code(affects)
        query = affecting(query, code, await stock_themes(session, code))
    total = (
        await session.execute(select(func.count()).select_from(query.subquery()))
    ).scalar_one()
    rows = list((
        await session.execute(
            query.order_by(NewsArticle.published_at.desc(), NewsArticle.id.desc())
            .limit(limit).offset(offset)
        )
    ).scalars().all())
    last = (await session.execute(select(func.max(NewsArticle.fetched_at)))).scalar_one()
    return NewsPage(items=await to_items(session, rows), total=total, limit=limit,
                    offset=offset, last_fetched_at=last)


@router.get("/world", response_model=WorldWeek)
async def world(
    days: int = Query(7, ge=1, le=30),
    session: AsyncSession = Depends(get_session),
    user: User = Depends(current_user),
) -> WorldWeek:
    """Big global events of the last `days`, the indicators they usually move and how
    those moved, the stocks exposed through them, and the user's own exposure."""
    return await world_week(session, user.id, days)


@router.get("/themes", response_model=list[ThemeOut])
async def list_themes(session: AsyncSession = Depends(get_session)) -> list[ThemeOut]:
    """The parts of the market policy news is tagged with, and the stocks in each
    (fixed rules, news/policy.py)."""
    return await themes_with_stocks(session)


@router.get("/sources", response_model=list[SourceOut])
async def list_sources() -> list[SourceOut]:
    return [SourceOut(source=s, name=name, url=url) for s, (name, url) in SOURCES.items()]


@router.post("/{article_id}/explain", response_model=Explanation)
async def explain_article(
    article_id: str,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(current_user),
) -> Explanation:
    """The AI's reading of a headline: stored after the first request, so it costs
    one assistant question only the first time anyone asks."""
    article = await session.get(NewsArticle, article_id)
    if article is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    is_policy = article.policy_kinds != ","
    # Stored explanations are reused; one made before policy readings existed
    # (no "policy" key) is made again once for a policy headline.
    if article.explanation and (not is_policy or "policy" in article.explanation):
        return Explanation.model_validate(article.explanation)
    names = dict((
        await session.execute(
            select(Stock.ticker, Stock.name)
            .join(NewsMention, NewsMention.ticker == Stock.ticker)
            .where(NewsMention.article_id == article.id)
        )
    ).tuples().all())
    try:
        await spend_question(user.id)
        groups = [BY_THEME[t].label for t in split_topics(article.themes or ",")
                  if t in BY_THEME] if is_policy else None
        result = await explain(article, names, groups)
    except AssistantUnavailable as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc
    article.explanation = result.model_dump(mode="json")
    await session.commit()
    return result
