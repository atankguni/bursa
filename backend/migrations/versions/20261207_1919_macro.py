"""Macro: economy indicator values (commodities, rupiah, BI rate, inflation);
the "macro_move" alert type.

Revision ID: 20261207_191951
Revises: 20261207_185642
Create Date: 2026-12-07 19:19:51.520140+07:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

import db.types

revision: str = '20261207_191951'
down_revision: str | None = '20261207_185642'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TYPES = (
    "price_above", "price_below", "pct_change", "rating_change", "dividend_soon", "company_news",
)
NEW_TYPES = (*TYPES, "macro_move")
TYPE_CHECK = "type_values"  # named ck_alerts_type_values by the convention


def _type_check(types: tuple[str, ...]) -> str:
    return "type IN (" + ", ".join(f"'{t}'" for t in types) + ")"


def upgrade() -> None:
    op.create_table('macro_points',
    sa.Column('code', sa.String(length=16), nullable=False),
    sa.Column('day', sa.Date(), nullable=False),
    sa.Column('value', sa.Double(), nullable=False),
    sa.Column('added_at', db.types.UTCDateTime(), nullable=False),
    sa.CheckConstraint("code IN ('coal', 'nickel', 'tin', 'cpo', 'oil', 'gold', 'copper', 'usd_idr', 'bi_rate', 'inflation')", name=op.f('ck_macro_points_code_values')),
    sa.PrimaryKeyConstraint('code', 'day', name=op.f('pk_macro_points'))
    )
    with op.batch_alter_table("alerts", schema=None) as batch_op:
        batch_op.drop_constraint(TYPE_CHECK, type_="check")
        batch_op.create_check_constraint(TYPE_CHECK, _type_check(NEW_TYPES))


def downgrade() -> None:
    op.execute("DELETE FROM alerts WHERE type = 'macro_move'")
    with op.batch_alter_table("alerts", schema=None) as batch_op:
        batch_op.drop_constraint(TYPE_CHECK, type_="check")
        batch_op.create_check_constraint(TYPE_CHECK, _type_check(TYPES))
    op.drop_table('macro_points')
