"""Central application settings (environment-driven)."""

import os
import re
from typing import Self

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from signals.schemas import Rating

# BURSA_ENV_FILE="" reads no file (the tests use this so a local .env with real
# keys or a mail provider never leaks into them).
_ENV_FILE = os.environ.get("BURSA_ENV_FILE", ".env") or None


class Settings(BaseSettings):
    """Runtime configuration. Env vars override the defaults (e.g. DATABASE_URL)."""

    model_config = SettingsConfigDict(env_file=_ENV_FILE, extra="ignore")

    # Database
    database_url: str = "sqlite+aiosqlite:///./data/bursa.db"
    # Nightly SQLite backups (system/backup.py): kept next to the database, so
    # also copy them elsewhere. PostgreSQL uses its own tools (pg_dump).
    backup_enabled: bool = True
    backup_dir: str = "./data/backups"
    backup_keep: int = 7
    # Encrypt backups to this age public key ("age1..."; make a key pair with
    # `age-keygen`, keep the private key off this machine). Unset: plain backups.
    backup_recipient: str | None = None
    # AI assistant. Ordered "provider:model" attempts (see assistant/providers):
    # the first configured one answers; on busy/quota/errors the next is tried.
    # Providers without credentials are skipped, so a fallback can be listed
    # before its key exists. Env override: ASSISTANT_CHAIN='["gemini:..."]'.
    assistant_chain: list[str] = ["gemini:gemini-3.5-flash", "gemini:gemini-3.1-flash-lite"]
    # Provider credentials: from the environment / backend/.env, never commit them.
    gemini_api_key: str | None = None
    assistant_daily_limit: int = 100
    assistant_max_tool_rounds: int = 6
    # Off by default: when on, watchlist and portfolio are sent to the AI provider
    # (Gemini's free tier may use prompts for training).
    assistant_personal_data: bool = False
    # Saved assistant chats are deleted this many days after their last message
    # (each user can also turn saving off in Settings).
    assistant_chat_days: int = 90
    # yfinance's timezone cache. Kept on the data volume so it survives rebuilds.
    yfinance_cache_dir: str = "./data/yfinance-cache"

    # CORS: wildcard "*" + allow_credentials is invalid, so list explicit origins.
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    # Market / sync behaviour
    timezone: str = "Asia/Jakarta"
    # Years of daily bars kept for every stock (fetched once per stock by the
    # backfill_history job; the daily sync then extends them). Long history lets
    # scripts/evaluate_signals.py test the signals across rising and falling
    # markets. Signals themselves only read the last trading year.
    daily_history_years: int = 5
    intraday_retention_days: int = 5
    fundamentals_stale_hours: int = 24
    fx_cache_hours: int = 6

    # Data sources. Yahoo is the only implemented provider today; extend the
    # registry in market/providers/ and switch these per capability.
    price_provider: str = "yahoo"
    fundamentals_provider: str = "yahoo"
    base_currency: str = "IDR"

    # News (news/): RSS headlines fetched every 30 minutes, kept this many days.
    news_enabled: bool = True
    news_keep_days: int = 120
    # Commodity, currency and World Bank prices (worker, twice a day).
    macro_enabled: bool = True

    # Alerts: minimum time before the same alert may fire again.
    alert_cooldown_hours: int = 12
    # Optional Telegram delivery of triggered alerts (backend/.env, never commit).
    # Token from @BotFather; chat id = your own chat with the bot.
    telegram_bot_token: str | None = None
    telegram_chat_id: str | None = None

    # Accounts (invite-only). `public_url` is where people open the app; it is
    # used in invite / password-reset links and for the cross-site request check.
    public_url: str = "http://localhost:5173"
    session_cookie_name: str = "bursa_session"
    # True when served over HTTPS: the cookie is then never sent over plain HTTP.
    # Switched on automatically when `public_url` is https:// (e.g. Tailscale's
    # https://<machine>.<tailnet>.ts.net); must stay False for http://localhost.
    session_cookie_secure: bool = False
    session_days: int = 30
    invite_days: int = 7
    password_reset_hours: int = 2
    # How long the link confirming a new email address works.
    email_change_hours: int = 24
    password_min_length: int = 12
    # Strength (accounts/passwords.py): zxcvbn guessability score 0-4 required.
    password_min_score: int = 3
    # Refuse passwords found in data breaches (Have I Been Pwned range API: only the
    # first 5 characters of the password's SHA-1 leave the server). If the service
    # can't be reached, the check is skipped rather than blocking sign-up.
    password_breach_check: bool = True
    password_breach_timeout: float = 3.0
    # Sign-in attempts allowed per email (and 3x that per IP) in the window below.
    login_max_failures: int = 10
    login_window_minutes: int = 15

    # Two-factor authentication (accounts/two_factor.py). Required for admins.
    # Server secret that encrypts authenticator-app secrets and keys the hashes of
    # recovery / email codes. Unset: generated once into `secret_key_file` (back it
    # up with the database; without it, 2FA has to be reset for every user).
    secret_key: str | None = None
    secret_key_file: str = "./data/secret.key"
    mfa_issuer: str = "Bursa"  # the name shown in authenticator apps
    mfa_code_minutes: int = 10  # a sign-in / email code expires after this
    mfa_max_attempts: int = 5  # wrong codes allowed per sign-in attempt
    trusted_device_days: int = 30  # "Remember this device"
    # Account activity log (sign-ins, password / 2FA changes): kept this long.
    security_log_days: int = 180
    # Lock a signed-in browser after this many minutes without use (mouse,
    # keyboard, touch); unlocking needs the password, no 2FA code. Each user
    # picks 0 (off), 5, 15, 30 or 60 in Settings; this is the default.
    lock_default_minutes: int = 15
    lock_max_attempts: int = 5  # wrong passwords on the lock screen before sign-out

    # Optional email (mail/ package). `mail_provider` picks the adapter:
    # "smtp" (any mailbox: Gmail app password, Outlook, Zoho, Brevo, ...) or
    # "resend" (Resend API). Unset = email disabled. Secrets go in backend/.env.
    mail_provider: str | None = None
    # Sender, e.g. "Bursa <bursa@example.com>" (Resend: a verified domain).
    mail_from: str | None = None
    # Default recipient(s) when a caller names none; comma-separated.
    mail_to: str | None = None
    mail_timeout_seconds: float = 20.0
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    # "starttls" (port 587), "ssl" (implicit TLS, port 465) or "none" (local relay).
    smtp_security: str = "starttls"
    resend_api_key: str | None = None

    # Outbound provider governance (anti-burst / anti-blacklist).
    provider_max_concurrency: int = 2
    provider_min_interval_ms: int = 200
    search_cache_seconds: int = 300
    # Catalog sync: symbols per download batch, and the intraday universe cap.
    provider_chunk_size: int = 50
    intraday_max_symbols: int = 100

    # IDX trades in lots; 1 lot = 100 shares.
    lot_size: int = 100

    # Screener "sync missing data" job (manual; fundamentals-only, bounded).
    screener_sync_limit: int = 40
    screener_sync_throttle: float = 0.4
    # "Sync all" mode: batches of `screener_sync_limit`, with a pause between
    # them; a batch with no data at all looks like a block -> wait longer, and
    # stop after this many empty batches in a row.
    screener_sync_batch_pause: float = 60.0
    screener_sync_blocked_wait: float = 900.0
    screener_sync_max_empty_batches: int = 3

    # IDX trading sessions (local exchange time, "HH:MM"). Session 2 end is the
    # point after which intraday data stops; the lunch break is skipped.
    pre_open_start: str = "08:45"
    session1_start: str = "09:00"
    session1_end: str = "12:00"
    session2_start: str = "13:30"
    session2_end: str = "15:50"

    # Recommendation engine -------------------------------------------------
    # Category weights (must sum to ~1.0). Tune here; no code changes needed.
    # Chosen with scripts/evaluate_signals.py on a time split (picked on Jan-May
    # 2026, validated on Jun-Sep): valuation was the strongest factor and growth
    # was consistently negative, so weight moved from growth to valuation/health.
    # 5-year re-check (2026-10, 921 stocks): Valuation is the only category with
    # an edge in every year; Growth and Health showed none, Quality failed in
    # 2025. Reweighting toward valuation (e.g. 0.7/0.2/0.1) gained only noise
    # (+0.009 IC) and made the top rating do worse than the second (the very
    # cheapest stocks are often value traps), so these weights were kept.
    recommendation_weights: dict[str, float] = {
        "quality": 0.30,
        "valuation": 0.40,
        "growth": 0.05,
        "momentum": 0.10,
        "health": 0.15,
    }
    # Composite score (0-100) -> rating label. Highest threshold that is met wins.
    recommendation_ratings: list[tuple[Rating, int]] = [
        ("Strong Buy", 80),
        ("Buy", 65),
        ("Hold", 45),
        ("Reduce", 30),
        ("Avoid", 0),
    ]
    # Investor style has no top rating: in the 5-year backtest the highest scores
    # (often the very cheapest stocks: value traps) did no better than the next
    # band, so "Strong Buy" (Very positive) would overstate the evidence.
    recommendation_investor_ratings: list[tuple[Rating, int]] = [
        ("Buy", 65),
        ("Hold", 45),
        ("Reduce", 30),
        ("Avoid", 0),
    ]
    # Conviction blend: magnitude (distance from neutral), agreement, coverage.
    conviction_very_strong: float = 0.75
    conviction_strong: float = 0.55
    conviction_moderate: float = 0.35
    # Guards backed by scripts/evaluate_signals.py (a point-in-time backtest):
    # * A stock is only rated when it has Quality or Valuation data, i.e.
    #   fundamentals; price-only (momentum-only) scores had no predictive power.
    # * Buy / Strong Buy need this median daily traded value (IDR, last 20 days);
    #   thinly traded names are capped at Hold.
    recommendation_min_traded_value: float = 1_000_000_000
    # Trader (swing, 1-4 weeks) style: price behaviour only, for liquid stocks.
    # From the factor research: low volatility and a tight range near the
    # 20-day high predicted 1-4 week returns; classic momentum did not. A
    # "pullback" factor (weak 20-day return) was dropped after the 5-year
    # backtest: no edge, and the 4-week IC rose in every year without it
    # (0.099 -> 0.112).
    recommendation_trader_weights: dict[str, float] = {
        "stability": 0.625,
        "setup": 0.375,
    }
    # Leverage ratios are structural for balance-sheet businesses (bank deposits
    # are liabilities), so Health (Debt/Equity, equity ratio) is not scored here.
    recommendation_no_leverage_sectors: list[str] = ["Financial Services"]
    # Reuse a computed universe score for this long (seconds) to avoid
    # recomputing on every 60s poll.
    recommendation_cache_seconds: int = 60

    @field_validator("backup_recipient")
    @classmethod
    def _age_public_key(cls, value: str | None) -> str | None:
        """Fail at startup, not at 02:30, on a mistyped key (or a private one)."""
        value = (value or "").strip()
        if not value:
            return None
        if not re.fullmatch(r"age1[02-9ac-hj-np-z]{58}", value):
            raise ValueError(
                "BACKUP_RECIPIENT must be an age public key (age1 followed by 58 "
                "characters), as printed by age-keygen. Never the private key."
            )
        return value

    @model_validator(mode="after")
    def _secure_cookies_over_https(self) -> Self:
        if self.public_url.lower().startswith("https://"):
            self.session_cookie_secure = True
        return self


settings = Settings()
