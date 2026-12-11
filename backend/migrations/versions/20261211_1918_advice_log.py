"""Advisor: the AI's buy / hold / sell views with the price at the time (track record).

Revision ID: 20261211_191851
Revises: 20261211_183814
Create Date: 2026-12-11 19:18:51.711520+07:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

import db.types

revision: str = '20261211_191851'
down_revision: str | None = '20261211_183814'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('advice_log',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('ticker', sa.String(length=12), nullable=False),
    sa.Column('style', sa.String(length=10), nullable=False),
    sa.Column('view', sa.String(length=4), nullable=False),
    sa.Column('confidence', sa.String(length=6), nullable=False),
    sa.Column('rating', sa.String(length=12), nullable=True),
    sa.Column('price', sa.Double(), nullable=True),
    sa.Column('price_day', sa.Date(), nullable=True),
    sa.Column('answer', sa.JSON(), nullable=False),
    sa.Column('created_at', db.types.UTCDateTime(), nullable=False),
    sa.CheckConstraint("confidence IN ('low', 'medium', 'high')", name=op.f('ck_advice_log_confidence_values')),
    sa.CheckConstraint("style IN ('investor', 'trader')", name=op.f('ck_advice_log_style_values')),
    sa.CheckConstraint("view IN ('buy', 'hold', 'sell')", name=op.f('ck_advice_log_view_values')),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_advice_log_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_advice_log'))
    )
    with op.batch_alter_table('advice_log', schema=None) as batch_op:
        batch_op.create_index('ix_advice_log_user_id_created_at', ['user_id', 'created_at'], unique=False)



def downgrade() -> None:
    with op.batch_alter_table('advice_log', schema=None) as batch_op:
        batch_op.drop_index('ix_advice_log_user_id_created_at')

    op.drop_table('advice_log')
