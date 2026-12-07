"""
macro/routes.py
---------------
/api/macro: the economy indicators with their trend and the stocks they move;
the indicators behind one stock; admins enter the BI rate and inflation.
"""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from clock import utcnow
from db.upsert import upsert
from deps import get_session, require_admin
from macro.indicators import BY_CODE
from macro.models import MacroPoint
from macro.schemas import DriverOut, IndicatorOut, MacroCode, MacroValueIn
from macro.service import drivers, indicators
from schemas import stock_code

router = APIRouter(prefix="/api/macro", tags=["macro"])


@router.get("", response_model=list[IndicatorOut])
async def list_indicators(session: AsyncSession = Depends(get_session)) -> list[IndicatorOut]:
    """Each indicator: last value and date, change over 1 and 3 months, a year of
    history, and the stocks it tends to move (links set in code)."""
    return await indicators(session)


@router.get("/stocks/{ticker}", response_model=list[DriverOut])
async def stock_drivers(
    ticker: str, session: AsyncSession = Depends(get_session)
) -> list[DriverOut]:
    """What moves this stock: its linked indicators and what the last month meant."""
    return await drivers(session, stock_code(ticker))


def _manual(code: MacroCode) -> None:
    if BY_CODE[code].source != "manual":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This indicator updates by itself.")


@router.put("/{code}/points/{day}", status_code=204, dependencies=[Depends(require_admin)])
async def put_point(
    code: MacroCode, day: date, body: MacroValueIn, session: AsyncSession = Depends(get_session)
) -> Response:
    """Enter (or correct) the BI rate or inflation for a date. Admins only."""
    _manual(code)
    await upsert(session, MacroPoint,
                 {"code": code, "day": day, "value": body.value, "added_at": utcnow()},
                 keys=["code", "day"], update=["value"])
    await session.commit()
    return Response(status_code=204)


@router.delete("/{code}/points/{day}", status_code=204, dependencies=[Depends(require_admin)])
async def delete_point(
    code: MacroCode, day: date, session: AsyncSession = Depends(get_session)
) -> Response:
    _manual(code)
    point = await session.get(MacroPoint, (code, day))
    if point is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No value on that date.")
    await session.delete(point)
    await session.commit()
    return Response(status_code=204)
