"""
macro/models.py
---------------
Indicator values by day (monthly values on the first of the month).
"""

from datetime import date, datetime

from sqlalchemy import Date, Double, String
from sqlalchemy.orm import Mapped, mapped_column

from database import Base
from db.columns import created_at_column
from db.types import one_of
from macro.schemas import MacroCode


class MacroPoint(Base):
    __tablename__ = "macro_points"
    __table_args__ = (one_of("code", MacroCode),)

    code: Mapped[MacroCode] = mapped_column(String(16), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    value: Mapped[float] = mapped_column(Double, nullable=False)
    # When the value first arrived: a new monthly value can alert once.
    added_at: Mapped[datetime] = created_at_column()
