"""
advisor/routes.py
-----------------
The AI's second opinion on a stock, past views and how they did, and the
exposure check of holdings and watchlist.
"""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from accounts.models import User
from accounts.preferences import get_assistant_personal_data
from advisor.ai import ask
from advisor.facts import gather
from advisor.schemas import Advice, Exposure, TrackRecord
from advisor.service import exposure, latest, record, reusable, track_record
from assistant.service import AssistantUnavailable, spend_question
from deps import current_user, get_session, user_style
from schemas import InvestingStyle, stock_code

router = APIRouter(prefix="/api/advisor", tags=["advisor"])


@router.post("/stocks/{ticker}", response_model=Advice)
async def advise(
    ticker: str,
    fresh: bool = Query(False, description="Ask again even if there is a view from today"),
    session: AsyncSession = Depends(get_session),
    user: User = Depends(current_user),
    style: InvestingStyle = Depends(user_style),
) -> Advice:
    """Buy / hold / sell from the AI, reading only Bursa's facts about the stock,
    with reasons, risks and sources. Logged for the track record. Today's view is
    returned again (no question used) unless `fresh` or the price has moved on."""
    code = stock_code(ticker)
    personal = await get_assistant_personal_data(session, user.id)
    facts = await gather(session, user.id, code, style, personal=personal)
    if facts is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Unknown stock {code}")
    if not fresh and (again := await reusable(session, user.id, facts)):
        return again
    try:
        await spend_question(user.id)
        opinion = await ask(facts)
    except AssistantUnavailable as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc
    return await record(session, user.id, facts, opinion)


@router.get("/stocks/{ticker}", response_model=Advice | None)
async def last_view(
    ticker: str,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(current_user),
) -> Advice | None:
    """The user's latest view of this stock, if any (no AI)."""
    return await latest(session, user.id, stock_code(ticker))


@router.get("/track-record", response_model=TrackRecord)
async def get_track_record(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(current_user),
) -> TrackRecord:
    """The user's past views and what the price did after (vs IHSG)."""
    return await track_record(session, user.id)


@router.get("/exposure", response_model=Exposure)
async def get_exposure(
    scope: Literal["holdings", "watchlist", "mine"] = "holdings",
    session: AsyncSession = Depends(get_session),
    user: User = Depends(current_user),
    style: InvestingStyle = Depends(user_style),
) -> Exposure:
    """Each holding's (or watched stock's) rating, recent news and its AI readings,
    policy news, macro tailwinds and headwinds, and world events this week; and
    whether the rating and the evidence line up. No AI."""
    return await exposure(session, user.id, style, scope)
