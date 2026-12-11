"""Alerts: the "policy_news" type (a policy headline about the stock's part of the
market, or naming it).

Revision ID: 20261211_200136
Revises: 20261211_191851
Create Date: 2026-12-11 20:01:36.142135+07:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = '20261211_200136'
down_revision: str | None = '20261211_191851'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TYPES = (
    "price_above", "price_below", "pct_change", "rating_change", "dividend_soon", "company_news",
    "macro_move",
)
NEW_TYPES = (*TYPES, "policy_news")
TYPE_CHECK = "type_values"  # named ck_alerts_type_values by the convention


def _type_check(types: tuple[str, ...]) -> str:
    return "type IN (" + ", ".join(f"'{t}'" for t in types) + ")"


def upgrade() -> None:
    with op.batch_alter_table("alerts", schema=None) as batch_op:
        batch_op.drop_constraint(TYPE_CHECK, type_="check")
        batch_op.create_check_constraint(TYPE_CHECK, _type_check(NEW_TYPES))


def downgrade() -> None:
    op.execute("DELETE FROM alerts WHERE type = 'policy_news'")
    with op.batch_alter_table("alerts", schema=None) as batch_op:
        batch_op.drop_constraint(TYPE_CHECK, type_="check")
        batch_op.create_check_constraint(TYPE_CHECK, _type_check(TYPES))
