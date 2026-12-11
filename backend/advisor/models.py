"""
advisor/models.py
-----------------
Every AI view given, with the price and rating at the time, so the track record
can compare it with what the price did later.
"""

from datetime import date, datetime
from typing import Any

from sqlalchemy import JSON, Date, Double, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from advisor.schemas import Confidence, View
from database import Base
from db.columns import created_at_column, user_fk
from db.types import one_of
from schemas import InvestingStyle


class AdviceLog(Base):
    __tablename__ = "advice_log"
    __table_args__ = (
        Index("ix_advice_log_user_id_created_at", "user_id", "created_at"),
        one_of("view", View),
        one_of("confidence", Confidence),
        one_of("style", InvestingStyle),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = user_fk()
    # Plain code, not a reference: the log outlives a delisted stock.
    ticker: Mapped[str] = mapped_column(String(12), nullable=False)
    style: Mapped[str] = mapped_column(String(10), nullable=False)
    view: Mapped[str] = mapped_column(String(4), nullable=False)
    confidence: Mapped[str] = mapped_column(String(6), nullable=False)
    rating: Mapped[str | None] = mapped_column(String(12), nullable=True)
    price: Mapped[float | None] = mapped_column(Double, nullable=True)
    price_day: Mapped[date | None] = mapped_column(Date, nullable=True)
    answer: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)  # schemas.Advice
    created_at: Mapped[datetime] = created_at_column()

    def __repr__(self) -> str:  # pragma: no cover - debug helper
        return f"<AdviceLog {self.id} {self.ticker} {self.view}>"
