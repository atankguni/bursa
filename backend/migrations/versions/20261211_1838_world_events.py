"""News: world events on headlines (wars, sanctions, trade, central banks, China,
OPEC) and the world-news sources (BBC, Al Jazeera, CNBC). Every stored headline is
re-tagged by the next news sync (themes set to NULL).

Revision ID: 20261211_183814
Revises: 20261207_194613
Create Date: 2026-12-11 18:38:14.942714+07:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '20261211_183814'
down_revision: str | None = '20261207_194613'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SOURCES = ("cnbc", "antara", "idxchannel")
NEW_SOURCES = (*SOURCES, "bbc", "aljazeera", "cnbcworld")
SOURCE_CHECK = "source_values"  # named ck_news_articles_source_values by the convention


def _check(values: tuple[str, ...]) -> str:
    return "source IN (" + ", ".join(f"'{v}'" for v in values) + ")"


def upgrade() -> None:
    with op.batch_alter_table('news_articles', schema=None) as batch_op:
        batch_op.add_column(sa.Column('world_events', sa.String(length=100),
                                      server_default=',', nullable=False))
        batch_op.drop_constraint(SOURCE_CHECK, type_="check")
        batch_op.create_check_constraint(SOURCE_CHECK, _check(NEW_SOURCES))
    op.execute("UPDATE news_articles SET themes = NULL")


def downgrade() -> None:
    op.execute("DELETE FROM news_articles WHERE source IN ('bbc', 'aljazeera', 'cnbcworld')")
    with op.batch_alter_table('news_articles', schema=None) as batch_op:
        batch_op.drop_constraint(SOURCE_CHECK, type_="check")
        batch_op.create_check_constraint(SOURCE_CHECK, _check(SOURCES))
        batch_op.drop_column('world_events')
