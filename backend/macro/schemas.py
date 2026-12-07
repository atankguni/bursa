"""
macro/schemas.py
----------------
API models for the economy indicators and the stocks they move.
"""

from datetime import date
from typing import Literal, TypeIs, get_args

from pydantic import Field

from schemas import Schema

MacroCode = Literal[
    "coal", "nickel", "tin", "cpo", "oil", "gold", "copper", "usd_idr", "bi_rate", "inflation",
]
_CODES: frozenset[str] = frozenset(get_args(MacroCode))


def is_code(value: str) -> TypeIs[MacroCode]:
    return value in _CODES


SourceKind = Literal["yahoo", "worldbank", "manual"]
Frequency = Literal["daily", "monthly", "event"]
# How a change is shown: percent of the value, or percentage points (rates).
ChangeKind = Literal["pct", "points"]
# What the latest move means for a stock, from the link's direction set in code.
Effect = Literal["tailwind", "headwind", "flat", "unknown"]
Sign = Literal[1, -1]


class MacroValue(Schema):
    day: date
    value: float


class MacroLinkOut(Schema):
    label: str
    sign: Sign = Field(description="1: these stocks tend to gain when it rises; -1: to lose")
    why: str
    tickers: list[str]


class IndicatorOut(Schema):
    code: MacroCode
    name: str
    local_name: str
    unit: str
    note: str
    frequency: Frequency
    change_kind: ChangeKind
    source_name: str
    source_url: str
    manual: bool = Field(description="Entered by an admin (no automatic source)")
    last: MacroValue | None
    change_1m: float | None = Field(description="Since a month before the last value")
    change_3m: float | None
    stale: bool = Field(description="The last value is older than expected for its frequency")
    history: list[MacroValue] = Field(description="The last year")
    links: list[MacroLinkOut]


class DriverOut(Schema):
    """An indicator linked to one stock, and what its latest month means for it."""

    code: MacroCode
    name: str
    unit: str
    change_kind: ChangeKind
    frequency: Frequency
    last: MacroValue | None
    change_1m: float | None
    stale: bool
    sign: Sign
    label: str
    why: str
    effect: Effect


class MacroValueIn(Schema):
    value: float = Field(ge=-100, le=1000, allow_inf_nan=False)
