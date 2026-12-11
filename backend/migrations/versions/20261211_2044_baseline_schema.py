"""Baseline schema (all earlier migrations squashed on 2026-12-11, when the integer
ids became UUIDv7 text ids). Databases from before are converted with
scripts/convert_db.py.

Revision ID: 20261211_204442
Revises: 
Create Date: 2026-12-11 20:44:42.705004+07:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

import db.types

revision: str = '20261211_204442'
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('data_versions',
    sa.Column('name', sa.String(length=16), nullable=False),
    sa.Column('version', sa.BigInteger(), nullable=False),
    sa.CheckConstraint("name IN ('scores')", name=op.f('ck_data_versions_name_values')),
    sa.PrimaryKeyConstraint('name', name=op.f('pk_data_versions'))
    )
    op.create_table('indices',
    sa.Column('code', sa.String(length=20), nullable=False),
    sa.Column('last', sa.Double(), nullable=True),
    sa.Column('previous_close', sa.Double(), nullable=True),
    sa.Column('updated_at', db.types.UTCDateTime(), nullable=True),
    sa.Column('full_history_at', db.types.UTCDateTime(), nullable=True),
    sa.PrimaryKeyConstraint('code', name=op.f('pk_indices'))
    )
    op.create_table('login_failures',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('key', sa.String(length=300), nullable=False),
    sa.Column('at', db.types.UTCDateTime(), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_login_failures'))
    )
    with op.batch_alter_table('login_failures', schema=None) as batch_op:
        batch_op.create_index('ix_login_failures_key_at', ['key', 'at'], unique=False)

    op.create_table('macro_points',
    sa.Column('code', sa.String(length=16), nullable=False),
    sa.Column('day', sa.Date(), nullable=False),
    sa.Column('value', sa.Double(), nullable=False),
    sa.Column('added_at', db.types.UTCDateTime(), nullable=False),
    sa.CheckConstraint("code IN ('coal', 'nickel', 'tin', 'cpo', 'oil', 'gold', 'copper', 'usd_idr', 'bi_rate', 'inflation')", name=op.f('ck_macro_points_code_values')),
    sa.PrimaryKeyConstraint('code', 'day', name=op.f('pk_macro_points'))
    )
    op.create_table('news_articles',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('source', sa.String(length=16), nullable=False),
    sa.Column('url', sa.String(length=500), nullable=False),
    sa.Column('title', sa.String(length=300), nullable=False),
    sa.Column('summary', sa.Text(), nullable=True),
    sa.Column('published_at', db.types.UTCDateTime(), nullable=False),
    sa.Column('topics', sa.String(length=200), nullable=False),
    sa.Column('policy_kinds', sa.String(length=200), server_default=',', nullable=False),
    sa.Column('themes', sa.String(length=300), nullable=True),
    sa.Column('world_events', sa.String(length=100), server_default=',', nullable=False),
    sa.Column('explanation', sa.JSON(), nullable=True),
    sa.Column('fetched_at', db.types.UTCDateTime(), nullable=False),
    sa.CheckConstraint("source IN ('cnbc', 'antara', 'idxchannel', 'bbc', 'aljazeera', 'cnbcworld')", name=op.f('ck_news_articles_source_values')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_news_articles')),
    sa.UniqueConstraint('url', name=op.f('uq_news_articles_url'))
    )
    with op.batch_alter_table('news_articles', schema=None) as batch_op:
        batch_op.create_index('ix_news_articles_published_at', ['published_at'], unique=False)

    op.create_table('scheduled_jobs',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('description', sa.String(length=200), nullable=False),
    sa.Column('next_run_at', db.types.UTCDateTime(), nullable=True),
    sa.Column('last_run_at', db.types.UTCDateTime(), nullable=True),
    sa.Column('ok', sa.Boolean(), nullable=True),
    sa.Column('error', sa.String(length=300), nullable=True),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_scheduled_jobs'))
    )
    op.create_table('stocks',
    sa.Column('ticker', sa.String(length=12), nullable=False),
    sa.Column('name', sa.String(length=160), nullable=False),
    sa.Column('tracked', sa.Boolean(), nullable=False),
    sa.Column('listing_board', sa.String(length=24), nullable=True),
    sa.Column('listed_on', sa.Date(), nullable=True),
    sa.Column('idx_shares', sa.Double(), nullable=True),
    sa.Column('created_at', db.types.UTCDateTime(), nullable=False),
    sa.PrimaryKeyConstraint('ticker', name=op.f('pk_stocks'))
    )
    op.create_table('users',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('email', sa.String(length=254), nullable=False),
    sa.Column('name', sa.String(length=80), nullable=False),
    sa.Column('password_hash', sa.String(length=255), nullable=False),
    sa.Column('role', sa.String(length=8), nullable=False),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.Column('created_at', db.types.UTCDateTime(), nullable=False),
    sa.Column('last_login_at', db.types.UTCDateTime(), nullable=True),
    sa.Column('mfa_email', sa.Boolean(), server_default=sa.false(), nullable=False),
    sa.Column('totp_secret', sa.Text(), nullable=True),
    sa.Column('totp_pending', sa.Text(), nullable=True),
    sa.Column('totp_last_step', sa.BigInteger(), nullable=True),
    sa.Column('password_weak', sa.Boolean(), server_default=sa.false(), nullable=False),
    sa.CheckConstraint("role IN ('user', 'admin')", name=op.f('ck_users_role_values')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_users')),
    sa.UniqueConstraint('email', name=op.f('uq_users_email'))
    )
    op.create_table('worker_status',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('started_at', db.types.UTCDateTime(), nullable=False),
    sa.Column('seen_at', db.types.UTCDateTime(), nullable=False),
    sa.Column('provider_stats', sa.JSON(), nullable=False),
    sa.Column('last_price_sync_at', db.types.UTCDateTime(), nullable=True),
    sa.CheckConstraint('id = 1', name=op.f('ck_worker_status_single_row')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_worker_status'))
    )
    op.create_table('worker_tasks',
    sa.Column('name', sa.String(length=32), nullable=False),
    sa.Column('request', sa.JSON(), nullable=True),
    sa.Column('requested_at', db.types.UTCDateTime(), nullable=True),
    sa.Column('cancel_requested', sa.Boolean(), nullable=False),
    sa.Column('running', sa.Boolean(), nullable=False),
    sa.Column('mode', sa.String(length=8), nullable=False),
    sa.Column('total', sa.Integer(), nullable=False),
    sa.Column('done', sa.Integer(), nullable=False),
    sa.Column('note', sa.String(length=200), nullable=True),
    sa.Column('last_error', sa.String(length=300), nullable=True),
    sa.Column('started_at', db.types.UTCDateTime(), nullable=True),
    sa.Column('finished_at', db.types.UTCDateTime(), nullable=True),
    sa.CheckConstraint("mode IN ('batch', 'all')", name=op.f('ck_worker_tasks_mode_values')),
    sa.CheckConstraint("name IN ('fundamentals_sync')", name=op.f('ck_worker_tasks_name_values')),
    sa.PrimaryKeyConstraint('name', name=op.f('pk_worker_tasks'))
    )
    op.create_table('advice_log',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('user_id', sa.String(length=36), nullable=False),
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

    op.create_table('alerts',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('user_id', sa.String(length=36), nullable=False),
    sa.Column('ticker', sa.String(length=12), nullable=False),
    sa.Column('type', sa.String(length=16), nullable=False),
    sa.Column('threshold', sa.Double(), nullable=True),
    sa.Column('active', sa.Boolean(), nullable=False),
    sa.Column('last_triggered_at', db.types.UTCDateTime(), nullable=True),
    sa.Column('created_at', db.types.UTCDateTime(), nullable=False),
    sa.CheckConstraint("type IN ('price_above', 'price_below', 'pct_change', 'rating_change', 'dividend_soon', 'company_news', 'macro_move', 'policy_news')", name=op.f('ck_alerts_type_values')),
    sa.ForeignKeyConstraint(['ticker'], ['stocks.ticker'], name=op.f('fk_alerts_ticker_stocks'), onupdate='CASCADE', ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_alerts_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_alerts'))
    )
    with op.batch_alter_table('alerts', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_alerts_ticker'), ['ticker'], unique=False)
        batch_op.create_index(batch_op.f('ix_alerts_user_id'), ['user_id'], unique=False)

    op.create_table('assistant_chats',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('user_id', sa.String(length=36), nullable=False),
    sa.Column('title', sa.String(length=120), nullable=False),
    sa.Column('created_at', db.types.UTCDateTime(), nullable=False),
    sa.Column('updated_at', db.types.UTCDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_assistant_chats_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_assistant_chats'))
    )
    with op.batch_alter_table('assistant_chats', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_assistant_chats_updated_at'), ['updated_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_assistant_chats_user_id'), ['user_id'], unique=False)

    op.create_table('assistant_usage',
    sa.Column('user_id', sa.String(length=36), nullable=False),
    sa.Column('day', sa.Date(), nullable=False),
    sa.Column('questions', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_assistant_usage_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id', 'day', name=op.f('pk_assistant_usage'))
    )
    op.create_table('cash_movements',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('user_id', sa.String(length=36), nullable=False),
    sa.Column('kind', sa.String(length=10), nullable=False),
    sa.Column('amount', sa.Double(), nullable=False),
    sa.Column('day', sa.Date(), nullable=False),
    sa.Column('note', sa.String(length=255), nullable=True),
    sa.Column('created_at', db.types.UTCDateTime(), nullable=False),
    sa.CheckConstraint("kind IN ('deposit', 'withdrawal')", name=op.f('ck_cash_movements_kind_values')),
    sa.CheckConstraint('amount > 0', name=op.f('ck_cash_movements_amount_positive')),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_cash_movements_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_cash_movements'))
    )
    with op.batch_alter_table('cash_movements', schema=None) as batch_op:
        batch_op.create_index('ix_cash_movements_user_id_day', ['user_id', 'day'], unique=False)

    op.create_table('daily_bars',
    sa.Column('ticker', sa.String(length=12), nullable=False),
    sa.Column('day', sa.Date(), nullable=False),
    sa.Column('open', sa.Double(), nullable=False),
    sa.Column('high', sa.Double(), nullable=False),
    sa.Column('low', sa.Double(), nullable=False),
    sa.Column('close', sa.Double(), nullable=False),
    sa.Column('volume', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['ticker'], ['stocks.ticker'], name=op.f('fk_daily_bars_ticker_stocks'), onupdate='CASCADE', ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('ticker', 'day', name=op.f('pk_daily_bars')),
    sqlite_with_rowid=False
    )
    with op.batch_alter_table('daily_bars', schema=None) as batch_op:
        batch_op.create_index('ix_daily_bars_day', ['day'], unique=False)

    op.create_table('dividends',
    sa.Column('ticker', sa.String(length=12), nullable=False),
    sa.Column('ex_date', sa.Date(), nullable=False),
    sa.Column('amount', sa.Double(), nullable=False),
    sa.CheckConstraint('amount >= 0', name=op.f('ck_dividends_amount_not_negative')),
    sa.ForeignKeyConstraint(['ticker'], ['stocks.ticker'], name=op.f('fk_dividends_ticker_stocks'), onupdate='CASCADE', ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('ticker', 'ex_date', name=op.f('pk_dividends'))
    )
    op.create_table('email_changes',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('user_id', sa.String(length=36), nullable=False),
    sa.Column('new_email', sa.String(length=254), nullable=False),
    sa.Column('token_hash', sa.String(length=64), nullable=False),
    sa.Column('created_at', db.types.UTCDateTime(), nullable=False),
    sa.Column('expires_at', db.types.UTCDateTime(), nullable=False),
    sa.Column('used_at', db.types.UTCDateTime(), nullable=True),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_email_changes_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_email_changes')),
    sa.UniqueConstraint('token_hash', name=op.f('uq_email_changes_token_hash'))
    )
    with op.batch_alter_table('email_changes', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_email_changes_user_id'), ['user_id'], unique=False)

    op.create_table('fundamentals',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('ticker', sa.String(length=12), nullable=False),
    sa.Column('fiscal_year', sa.Integer(), nullable=False),
    sa.Column('financial_currency', sa.String(length=8), nullable=False),
    sa.Column('total_shares', sa.Double(), nullable=True),
    sa.Column('revenue', sa.Double(), nullable=True),
    sa.Column('net_income', sa.Double(), nullable=True),
    sa.Column('total_assets', sa.Double(), nullable=True),
    sa.Column('total_liabilities', sa.Double(), nullable=True),
    sa.Column('equity', sa.Double(), nullable=True),
    sa.Column('source', sa.String(length=16), nullable=False),
    sa.Column('updated_at', db.types.UTCDateTime(), nullable=False),
    sa.CheckConstraint("source IN ('statements', 'summary')", name=op.f('ck_fundamentals_source_values')),
    sa.ForeignKeyConstraint(['ticker'], ['stocks.ticker'], name=op.f('fk_fundamentals_ticker_stocks'), onupdate='CASCADE', ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_fundamentals')),
    sa.UniqueConstraint('ticker', 'fiscal_year', name=op.f('uq_fundamentals_ticker_fiscal_year'))
    )
    op.create_table('holding_notes',
    sa.Column('user_id', sa.String(length=36), nullable=False),
    sa.Column('ticker', sa.String(length=12), nullable=False),
    sa.Column('thesis', sa.Text(), nullable=True),
    sa.Column('target', sa.Double(), nullable=True),
    sa.Column('stop', sa.Double(), nullable=True),
    sa.Column('review_on', sa.Date(), nullable=True),
    sa.Column('updated_at', db.types.UTCDateTime(), nullable=False),
    sa.CheckConstraint('stop IS NULL OR stop > 0', name=op.f('ck_holding_notes_stop_positive')),
    sa.CheckConstraint('target IS NULL OR stop IS NULL OR stop < target', name=op.f('ck_holding_notes_stop_below_target')),
    sa.CheckConstraint('target IS NULL OR target > 0', name=op.f('ck_holding_notes_target_positive')),
    sa.ForeignKeyConstraint(['ticker'], ['stocks.ticker'], name=op.f('fk_holding_notes_ticker_stocks'), onupdate='CASCADE', ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_holding_notes_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id', 'ticker', name=op.f('pk_holding_notes'))
    )
    with op.batch_alter_table('holding_notes', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_holding_notes_ticker'), ['ticker'], unique=False)

    op.create_table('index_bars',
    sa.Column('code', sa.String(length=20), nullable=False),
    sa.Column('day', sa.Date(), nullable=False),
    sa.Column('open', sa.Double(), nullable=True),
    sa.Column('high', sa.Double(), nullable=True),
    sa.Column('low', sa.Double(), nullable=True),
    sa.Column('close', sa.Double(), nullable=False),
    sa.Column('volume', sa.BigInteger(), nullable=True),
    sa.ForeignKeyConstraint(['code'], ['indices.code'], name=op.f('fk_index_bars_code_indices'), onupdate='CASCADE', ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('code', 'day', name=op.f('pk_index_bars'))
    )
    op.create_table('intraday_bars',
    sa.Column('ticker', sa.String(length=12), nullable=False),
    sa.Column('timestamp', db.types.UTCDateTime(), nullable=False),
    sa.Column('open', sa.Double(), nullable=False),
    sa.Column('high', sa.Double(), nullable=False),
    sa.Column('low', sa.Double(), nullable=False),
    sa.Column('close', sa.Double(), nullable=False),
    sa.Column('volume', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['ticker'], ['stocks.ticker'], name=op.f('fk_intraday_bars_ticker_stocks'), onupdate='CASCADE', ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('ticker', 'timestamp', name=op.f('pk_intraday_bars')),
    sqlite_with_rowid=False
    )
    with op.batch_alter_table('intraday_bars', schema=None) as batch_op:
        batch_op.create_index('ix_intraday_bars_timestamp', ['timestamp'], unique=False)

    op.create_table('invites',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('email', sa.String(length=254), nullable=False),
    sa.Column('role', sa.String(length=8), nullable=False),
    sa.Column('token_hash', sa.String(length=64), nullable=False),
    sa.Column('invited_by', sa.String(length=36), nullable=True),
    sa.Column('created_at', db.types.UTCDateTime(), nullable=False),
    sa.Column('expires_at', db.types.UTCDateTime(), nullable=False),
    sa.Column('accepted_at', db.types.UTCDateTime(), nullable=True),
    sa.CheckConstraint("role IN ('user', 'admin')", name=op.f('ck_invites_role_values')),
    sa.ForeignKeyConstraint(['invited_by'], ['users.id'], name=op.f('fk_invites_invited_by_users'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_invites')),
    sa.UniqueConstraint('token_hash', name=op.f('uq_invites_token_hash'))
    )
    with op.batch_alter_table('invites', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_invites_email'), ['email'], unique=False)

    op.create_table('mfa_challenges',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('token_hash', sa.String(length=64), nullable=True),
    sa.Column('user_id', sa.String(length=36), nullable=False),
    sa.Column('purpose', sa.String(length=16), nullable=False),
    sa.Column('created_at', db.types.UTCDateTime(), nullable=False),
    sa.Column('expires_at', db.types.UTCDateTime(), nullable=False),
    sa.Column('attempts', sa.Integer(), nullable=False),
    sa.Column('email_code_hash', sa.String(length=64), nullable=True),
    sa.Column('email_sent_at', db.types.UTCDateTime(), nullable=True),
    sa.CheckConstraint("purpose IN ('login', 'enroll_email')", name=op.f('ck_mfa_challenges_purpose_values')),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_mfa_challenges_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_mfa_challenges')),
    sa.UniqueConstraint('token_hash', name=op.f('uq_mfa_challenges_token_hash'))
    )
    with op.batch_alter_table('mfa_challenges', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_mfa_challenges_expires_at'), ['expires_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_mfa_challenges_user_id'), ['user_id'], unique=False)

    op.create_table('news_mentions',
    sa.Column('article_id', sa.String(length=36), nullable=False),
    sa.Column('ticker', sa.String(length=12), nullable=False),
    sa.ForeignKeyConstraint(['article_id'], ['news_articles.id'], name=op.f('fk_news_mentions_article_id_news_articles'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['ticker'], ['stocks.ticker'], name=op.f('fk_news_mentions_ticker_stocks'), onupdate='CASCADE', ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('article_id', 'ticker', name=op.f('pk_news_mentions'))
    )
    with op.batch_alter_table('news_mentions', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_news_mentions_ticker'), ['ticker'], unique=False)

    op.create_table('password_resets',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('user_id', sa.String(length=36), nullable=False),
    sa.Column('token_hash', sa.String(length=64), nullable=False),
    sa.Column('created_at', db.types.UTCDateTime(), nullable=False),
    sa.Column('expires_at', db.types.UTCDateTime(), nullable=False),
    sa.Column('used_at', db.types.UTCDateTime(), nullable=True),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_password_resets_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_password_resets')),
    sa.UniqueConstraint('token_hash', name=op.f('uq_password_resets_token_hash'))
    )
    with op.batch_alter_table('password_resets', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_password_resets_user_id'), ['user_id'], unique=False)

    op.create_table('rating_snapshots',
    sa.Column('style', sa.String(length=8), nullable=False),
    sa.Column('day', sa.Date(), nullable=False),
    sa.Column('ticker', sa.String(length=12), nullable=False),
    sa.Column('rating', sa.String(length=16), nullable=False),
    sa.Column('score', sa.Double(), nullable=False),
    sa.Column('liquid', sa.Boolean(), nullable=False),
    sa.CheckConstraint("rating IN ('Strong Buy', 'Buy', 'Hold', 'Reduce', 'Avoid')", name=op.f('ck_rating_snapshots_rating_values')),
    sa.CheckConstraint("style IN ('investor', 'trader')", name=op.f('ck_rating_snapshots_style_values')),
    sa.ForeignKeyConstraint(['ticker'], ['stocks.ticker'], name=op.f('fk_rating_snapshots_ticker_stocks'), onupdate='CASCADE', ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('style', 'day', 'ticker', name=op.f('pk_rating_snapshots'))
    )
    op.create_table('rating_state',
    sa.Column('user_id', sa.String(length=36), nullable=False),
    sa.Column('ticker', sa.String(length=12), nullable=False),
    sa.Column('rating', sa.String(length=16), nullable=False),
    sa.Column('strength', sa.String(length=16), nullable=True),
    sa.Column('updated_at', db.types.UTCDateTime(), nullable=False),
    sa.CheckConstraint("rating IN ('Strong Buy', 'Buy', 'Hold', 'Reduce', 'Avoid')", name=op.f('ck_rating_state_rating_values')),
    sa.CheckConstraint("strength IN ('Weak', 'Moderate', 'Strong', 'Very Strong')", name=op.f('ck_rating_state_strength_values')),
    sa.ForeignKeyConstraint(['ticker'], ['stocks.ticker'], name=op.f('fk_rating_state_ticker_stocks'), onupdate='CASCADE', ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_rating_state_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id', 'ticker', name=op.f('pk_rating_state'))
    )
    with op.batch_alter_table('rating_state', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_rating_state_ticker'), ['ticker'], unique=False)

    op.create_table('recovery_codes',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('user_id', sa.String(length=36), nullable=False),
    sa.Column('code_hash', sa.String(length=64), nullable=False),
    sa.Column('created_at', db.types.UTCDateTime(), nullable=False),
    sa.Column('used_at', db.types.UTCDateTime(), nullable=True),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_recovery_codes_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_recovery_codes'))
    )
    with op.batch_alter_table('recovery_codes', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_recovery_codes_user_id'), ['user_id'], unique=False)

    op.create_table('security_events',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('user_id', sa.String(length=36), nullable=False),
    sa.Column('kind', sa.String(length=32), nullable=False),
    sa.Column('at', db.types.UTCDateTime(), nullable=False),
    sa.Column('ip', sa.String(length=45), nullable=True),
    sa.Column('user_agent', sa.String(length=255), nullable=True),
    sa.Column('device_hash', sa.String(length=64), nullable=True),
    sa.Column('new_device', sa.Boolean(), server_default=sa.false(), nullable=False),
    sa.Column('detail', sa.String(length=255), nullable=True),
    sa.CheckConstraint("kind IN ('account_created', 'sign_in', 'sign_in_failed', 'session_revoked', 'other_sessions_revoked', 'password_changed', 'password_reset', 'reset_link_created', 'two_factor_enabled', 'two_factor_disabled', 'two_factor_reset', 'recovery_codes_regenerated', 'trusted_devices_forgotten', 'account_disabled', 'account_enabled', 'role_changed', 'session_unlocked', 'name_changed', 'email_change_requested', 'email_changed', 'portfolio_cleared')", name=op.f('ck_security_events_kind_values')),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_security_events_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_security_events'))
    )
    with op.batch_alter_table('security_events', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_security_events_at'), ['at'], unique=False)
        batch_op.create_index('ix_security_events_user_id_at', ['user_id', 'at'], unique=False)

    op.create_table('sessions',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('token_hash', sa.String(length=64), nullable=False),
    sa.Column('user_id', sa.String(length=36), nullable=False),
    sa.Column('created_at', db.types.UTCDateTime(), nullable=False),
    sa.Column('last_seen_at', db.types.UTCDateTime(), nullable=False),
    sa.Column('expires_at', db.types.UTCDateTime(), nullable=False),
    sa.Column('user_agent', sa.String(length=255), nullable=True),
    sa.Column('ip', sa.String(length=45), nullable=True),
    sa.Column('active_at', db.types.UTCDateTime(), nullable=False),
    sa.Column('locked', sa.Boolean(), server_default=sa.false(), nullable=False),
    sa.Column('unlock_failures', sa.Integer(), server_default='0', nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_sessions_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_sessions')),
    sa.UniqueConstraint('token_hash', name=op.f('uq_sessions_token_hash'))
    )
    with op.batch_alter_table('sessions', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_sessions_expires_at'), ['expires_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_sessions_user_id'), ['user_id'], unique=False)

    op.create_table('splits',
    sa.Column('ticker', sa.String(length=12), nullable=False),
    sa.Column('ex_date', sa.Date(), nullable=False),
    sa.Column('ratio', sa.Double(), nullable=False),
    sa.CheckConstraint('ratio > 0', name=op.f('ck_splits_ratio_positive')),
    sa.ForeignKeyConstraint(['ticker'], ['stocks.ticker'], name=op.f('fk_splits_ticker_stocks'), onupdate='CASCADE', ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('ticker', 'ex_date', name=op.f('pk_splits'))
    )
    op.create_table('stock_indices',
    sa.Column('index_code', sa.String(length=20), nullable=False),
    sa.Column('ticker', sa.String(length=12), nullable=False),
    sa.ForeignKeyConstraint(['index_code'], ['indices.code'], name=op.f('fk_stock_indices_index_code_indices'), onupdate='CASCADE', ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['ticker'], ['stocks.ticker'], name=op.f('fk_stock_indices_ticker_stocks'), onupdate='CASCADE', ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('index_code', 'ticker', name=op.f('pk_stock_indices'))
    )
    with op.batch_alter_table('stock_indices', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_stock_indices_ticker'), ['ticker'], unique=False)

    op.create_table('stock_profiles',
    sa.Column('ticker', sa.String(length=12), nullable=False),
    sa.Column('sector', sa.String(length=64), nullable=True),
    sa.Column('industry', sa.String(length=96), nullable=True),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('employees', sa.Integer(), nullable=True),
    sa.Column('website', sa.String(length=160), nullable=True),
    sa.Column('country', sa.String(length=64), nullable=True),
    sa.Column('city', sa.String(length=64), nullable=True),
    sa.Column('address', sa.String(length=200), nullable=True),
    sa.Column('phone', sa.String(length=48), nullable=True),
    sa.Column('officers', sa.JSON(), nullable=True),
    sa.Column('trailing_pe', sa.Double(), nullable=True),
    sa.Column('profit_margin', sa.Double(), nullable=True),
    sa.Column('revenue_growth', sa.Double(), nullable=True),
    sa.Column('earnings_growth', sa.Double(), nullable=True),
    sa.Column('dividend_yield', sa.Double(), nullable=True),
    sa.Column('beta', sa.Double(), nullable=True),
    sa.Column('updated_at', db.types.UTCDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['ticker'], ['stocks.ticker'], name=op.f('fk_stock_profiles_ticker_stocks'), onupdate='CASCADE', ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('ticker', name=op.f('pk_stock_profiles'))
    )
    op.create_table('stock_quotes',
    sa.Column('ticker', sa.String(length=12), nullable=False),
    sa.Column('day', sa.Date(), nullable=False),
    sa.Column('close', sa.Double(), nullable=False),
    sa.Column('prev_close', sa.Double(), nullable=True),
    sa.Column('volume', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['ticker'], ['stocks.ticker'], name=op.f('fk_stock_quotes_ticker_stocks'), onupdate='CASCADE', ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('ticker', name=op.f('pk_stock_quotes'))
    )
    op.create_table('sync_state',
    sa.Column('ticker', sa.String(length=12), nullable=False),
    sa.Column('job', sa.String(length=20), nullable=False),
    sa.Column('done_at', db.types.UTCDateTime(), nullable=False),
    sa.CheckConstraint("job IN ('listing', 'history_backfill', 'full_history', 'splits', 'fundamentals')", name=op.f('ck_sync_state_job_values')),
    sa.ForeignKeyConstraint(['ticker'], ['stocks.ticker'], name=op.f('fk_sync_state_ticker_stocks'), onupdate='CASCADE', ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('ticker', 'job', name=op.f('pk_sync_state'))
    )
    op.create_table('transactions',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('user_id', sa.String(length=36), nullable=False),
    sa.Column('ticker', sa.String(length=12), nullable=False),
    sa.Column('side', sa.String(length=4), nullable=False),
    sa.Column('kind', sa.String(length=6), server_default='trade', nullable=False),
    sa.Column('quantity', sa.BigInteger(), nullable=False),
    sa.Column('price', sa.Double(), nullable=False),
    sa.Column('fees', sa.Double(), nullable=False),
    sa.Column('trade_date', sa.Date(), nullable=False),
    sa.Column('note', sa.String(length=255), nullable=True),
    sa.Column('created_at', db.types.UTCDateTime(), nullable=False),
    sa.CheckConstraint("(kind = 'bonus' AND price = 0 AND fees = 0 AND side = 'buy') OR (kind != 'bonus' AND price > 0)", name=op.f('ck_transactions_price_by_kind')),
    sa.CheckConstraint("kind = 'trade' OR side = 'buy'", name=op.f('ck_transactions_received_is_buy')),
    sa.CheckConstraint("kind IN ('trade', 'rights', 'bonus')", name=op.f('ck_transactions_kind_values')),
    sa.CheckConstraint("side IN ('buy', 'sell')", name=op.f('ck_transactions_side_values')),
    sa.CheckConstraint('fees >= 0', name=op.f('ck_transactions_fees_not_negative')),
    sa.CheckConstraint('quantity > 0', name=op.f('ck_transactions_quantity_positive')),
    sa.ForeignKeyConstraint(['ticker'], ['stocks.ticker'], name=op.f('fk_transactions_ticker_stocks'), onupdate='CASCADE', ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_transactions_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_transactions'))
    )
    with op.batch_alter_table('transactions', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_transactions_ticker'), ['ticker'], unique=False)
        batch_op.create_index('ix_transactions_user_id_trade_date', ['user_id', 'trade_date'], unique=False)

    op.create_table('trusted_devices',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('token_hash', sa.String(length=64), nullable=False),
    sa.Column('user_id', sa.String(length=36), nullable=False),
    sa.Column('created_at', db.types.UTCDateTime(), nullable=False),
    sa.Column('expires_at', db.types.UTCDateTime(), nullable=False),
    sa.Column('user_agent', sa.String(length=255), nullable=True),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_trusted_devices_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_trusted_devices')),
    sa.UniqueConstraint('token_hash', name=op.f('uq_trusted_devices_token_hash'))
    )
    with op.batch_alter_table('trusted_devices', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_trusted_devices_expires_at'), ['expires_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_trusted_devices_user_id'), ['user_id'], unique=False)

    op.create_table('user_settings',
    sa.Column('user_id', sa.String(length=36), nullable=False),
    sa.Column('investing_style', sa.String(length=8), server_default='investor', nullable=False),
    sa.Column('assistant_personal_data', sa.Boolean(), nullable=True),
    sa.Column('assistant_save_chats', sa.Boolean(), server_default=sa.true(), nullable=False),
    sa.Column('daily_digest', sa.Boolean(), server_default=sa.false(), nullable=False),
    sa.Column('alerts_seen_at', db.types.UTCDateTime(), nullable=True),
    sa.Column('display', sa.JSON(), nullable=True),
    sa.Column('trading_costs', sa.JSON(), nullable=True),
    sa.Column('lock_minutes', sa.Integer(), nullable=True),
    sa.Column('alert_emails', sa.Boolean(), server_default=sa.false(), nullable=False),
    sa.Column('quiet_hours', sa.JSON(), nullable=True),
    sa.Column('risk_limits', sa.JSON(), nullable=True),
    sa.Column('benchmark', sa.String(length=12), nullable=True),
    sa.Column('updated_at', db.types.UTCDateTime(), nullable=False),
    sa.CheckConstraint("benchmark IN ('COMPOSITE', 'LQ45', 'JII')", name=op.f('ck_user_settings_benchmark_values')),
    sa.CheckConstraint("investing_style IN ('investor', 'trader')", name=op.f('ck_user_settings_investing_style_values')),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_user_settings_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id', name=op.f('pk_user_settings'))
    )
    op.create_table('watchlist',
    sa.Column('user_id', sa.String(length=36), nullable=False),
    sa.Column('ticker', sa.String(length=12), nullable=False),
    sa.Column('added_at', db.types.UTCDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['ticker'], ['stocks.ticker'], name=op.f('fk_watchlist_ticker_stocks'), onupdate='CASCADE', ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_watchlist_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id', 'ticker', name=op.f('pk_watchlist'))
    )
    with op.batch_alter_table('watchlist', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_watchlist_ticker'), ['ticker'], unique=False)

    op.create_table('alert_events',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('user_id', sa.String(length=36), nullable=False),
    sa.Column('alert_id', sa.String(length=36), nullable=False),
    sa.Column('ticker', sa.String(length=12), nullable=False),
    sa.Column('triggered_at', db.types.UTCDateTime(), nullable=False),
    sa.Column('value', sa.Double(), nullable=True),
    sa.Column('message', sa.String(length=255), nullable=False),
    sa.Column('email_pending', sa.Boolean(), server_default=sa.false(), nullable=False),
    sa.ForeignKeyConstraint(['alert_id'], ['alerts.id'], name=op.f('fk_alert_events_alert_id_alerts'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['ticker'], ['stocks.ticker'], name=op.f('fk_alert_events_ticker_stocks'), onupdate='CASCADE', ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_alert_events_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_alert_events'))
    )
    with op.batch_alter_table('alert_events', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_alert_events_alert_id'), ['alert_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_alert_events_ticker'), ['ticker'], unique=False)
        batch_op.create_index('ix_alert_events_user_id_triggered_at', ['user_id', 'triggered_at'], unique=False)

    op.create_table('assistant_chat_messages',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('chat_id', sa.String(length=36), nullable=False),
    sa.Column('role', sa.String(length=16), nullable=False),
    sa.Column('content', sa.Text(), nullable=False),
    sa.Column('tools_used', sa.JSON(), nullable=True),
    sa.Column('created_at', db.types.UTCDateTime(), nullable=False),
    sa.CheckConstraint("role IN ('user', 'assistant')", name=op.f('ck_assistant_chat_messages_role_values')),
    sa.ForeignKeyConstraint(['chat_id'], ['assistant_chats.id'], name=op.f('fk_assistant_chat_messages_chat_id_assistant_chats'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_assistant_chat_messages'))
    )
    with op.batch_alter_table('assistant_chat_messages', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_assistant_chat_messages_chat_id'), ['chat_id'], unique=False)



def downgrade() -> None:
    with op.batch_alter_table('assistant_chat_messages', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_assistant_chat_messages_chat_id'))

    op.drop_table('assistant_chat_messages')
    with op.batch_alter_table('alert_events', schema=None) as batch_op:
        batch_op.drop_index('ix_alert_events_user_id_triggered_at')
        batch_op.drop_index(batch_op.f('ix_alert_events_ticker'))
        batch_op.drop_index(batch_op.f('ix_alert_events_alert_id'))

    op.drop_table('alert_events')
    with op.batch_alter_table('watchlist', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_watchlist_ticker'))

    op.drop_table('watchlist')
    op.drop_table('user_settings')
    with op.batch_alter_table('trusted_devices', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_trusted_devices_user_id'))
        batch_op.drop_index(batch_op.f('ix_trusted_devices_expires_at'))

    op.drop_table('trusted_devices')
    with op.batch_alter_table('transactions', schema=None) as batch_op:
        batch_op.drop_index('ix_transactions_user_id_trade_date')
        batch_op.drop_index(batch_op.f('ix_transactions_ticker'))

    op.drop_table('transactions')
    op.drop_table('sync_state')
    op.drop_table('stock_quotes')
    op.drop_table('stock_profiles')
    with op.batch_alter_table('stock_indices', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_stock_indices_ticker'))

    op.drop_table('stock_indices')
    op.drop_table('splits')
    with op.batch_alter_table('sessions', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_sessions_user_id'))
        batch_op.drop_index(batch_op.f('ix_sessions_expires_at'))

    op.drop_table('sessions')
    with op.batch_alter_table('security_events', schema=None) as batch_op:
        batch_op.drop_index('ix_security_events_user_id_at')
        batch_op.drop_index(batch_op.f('ix_security_events_at'))

    op.drop_table('security_events')
    with op.batch_alter_table('recovery_codes', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_recovery_codes_user_id'))

    op.drop_table('recovery_codes')
    with op.batch_alter_table('rating_state', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_rating_state_ticker'))

    op.drop_table('rating_state')
    op.drop_table('rating_snapshots')
    with op.batch_alter_table('password_resets', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_password_resets_user_id'))

    op.drop_table('password_resets')
    with op.batch_alter_table('news_mentions', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_news_mentions_ticker'))

    op.drop_table('news_mentions')
    with op.batch_alter_table('mfa_challenges', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_mfa_challenges_user_id'))
        batch_op.drop_index(batch_op.f('ix_mfa_challenges_expires_at'))

    op.drop_table('mfa_challenges')
    with op.batch_alter_table('invites', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_invites_email'))

    op.drop_table('invites')
    with op.batch_alter_table('intraday_bars', schema=None) as batch_op:
        batch_op.drop_index('ix_intraday_bars_timestamp')

    op.drop_table('intraday_bars')
    op.drop_table('index_bars')
    with op.batch_alter_table('holding_notes', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_holding_notes_ticker'))

    op.drop_table('holding_notes')
    op.drop_table('fundamentals')
    with op.batch_alter_table('email_changes', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_email_changes_user_id'))

    op.drop_table('email_changes')
    op.drop_table('dividends')
    with op.batch_alter_table('daily_bars', schema=None) as batch_op:
        batch_op.drop_index('ix_daily_bars_day')

    op.drop_table('daily_bars')
    with op.batch_alter_table('cash_movements', schema=None) as batch_op:
        batch_op.drop_index('ix_cash_movements_user_id_day')

    op.drop_table('cash_movements')
    op.drop_table('assistant_usage')
    with op.batch_alter_table('assistant_chats', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_assistant_chats_user_id'))
        batch_op.drop_index(batch_op.f('ix_assistant_chats_updated_at'))

    op.drop_table('assistant_chats')
    with op.batch_alter_table('alerts', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_alerts_user_id'))
        batch_op.drop_index(batch_op.f('ix_alerts_ticker'))

    op.drop_table('alerts')
    with op.batch_alter_table('advice_log', schema=None) as batch_op:
        batch_op.drop_index('ix_advice_log_user_id_created_at')

    op.drop_table('advice_log')
    op.drop_table('worker_tasks')
    op.drop_table('worker_status')
    op.drop_table('users')
    op.drop_table('stocks')
    op.drop_table('scheduled_jobs')
    with op.batch_alter_table('news_articles', schema=None) as batch_op:
        batch_op.drop_index('ix_news_articles_published_at')

    op.drop_table('news_articles')
    op.drop_table('macro_points')
    with op.batch_alter_table('login_failures', schema=None) as batch_op:
        batch_op.drop_index('ix_login_failures_key_at')

    op.drop_table('login_failures')
    op.drop_table('indices')
    op.drop_table('data_versions')
