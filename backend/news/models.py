"""
news/models.py
--------------
Stored headlines and the stocks they mention. Only what an RSS reader keeps:
title, link, time and the feed's short summary; never the article itself.
"""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from database import Base
from db.columns import created_at_column, stock_fk
from db.types import UTCDateTime, one_of
from news.schemas import NewsSource


class NewsArticle(Base):
    __tablename__ = "news_articles"
    __table_args__ = (
        one_of("source", NewsSource),
        Index("ix_news_articles_published_at", "published_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    source: Mapped[NewsSource] = mapped_column(String(16), nullable=False)
    url: Mapped[str] = mapped_column(String(500), nullable=False, unique=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    # Topics as ",results,dividend," so one LIKE filters on any database.
    topics: Mapped[str] = mapped_column(String(200), default=",", nullable=False)
    # Policy kinds and themes, same format (news/policy.py). Themes NULL = not tagged
    # yet (headlines stored before policy tagging; the next sync tags them).
    policy_kinds: Mapped[str] = mapped_column(
        String(200), default=",", server_default=",", nullable=False
    )
    themes: Mapped[str | None] = mapped_column(String(300), nullable=True)
    # Big global events (news/world.py), same format.
    world_events: Mapped[str] = mapped_column(
        String(100), default=",", server_default=",", nullable=False
    )
    # The AI's explanation (news.schemas.Explanation as JSON), made on request once.
    explanation: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    fetched_at: Mapped[datetime] = created_at_column()

    def __repr__(self) -> str:  # pragma: no cover - debug helper
        return f"<NewsArticle {self.source} {self.title[:30]!r}>"


class NewsMention(Base):
    """A stock an article mentions (by code or company name)."""

    __tablename__ = "news_mentions"

    article_id: Mapped[int] = mapped_column(
        ForeignKey("news_articles.id", ondelete="CASCADE"), primary_key=True
    )
    ticker: Mapped[str] = stock_fk(primary_key=True, index=True)
