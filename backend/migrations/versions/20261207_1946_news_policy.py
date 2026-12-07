"""News: policy kinds and themes on headlines (government policy and regulation).
Existing headlines get themes NULL; the next news sync tags them.

Revision ID: 20261207_194613
Revises: 20261207_191951
Create Date: 2026-12-07 19:46:13.009688+07:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '20261207_194613'
down_revision: str | None = '20261207_191951'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table('news_articles', schema=None) as batch_op:
        batch_op.add_column(sa.Column('policy_kinds', sa.String(length=200), nullable=False,
                                      server_default=","))
        batch_op.add_column(sa.Column('themes', sa.String(length=300), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('news_articles', schema=None) as batch_op:
        batch_op.drop_column('themes')
        batch_op.drop_column('policy_kinds')
