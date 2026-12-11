# API reference

The backend serves interactive OpenAPI docs at http://localhost:8000/docs.
`{ticker}` uses the Yahoo suffix, e.g. `BBCA.JK`.

Every endpoint needs a signed-in session (the `bursa_session` cookie from
`POST /api/auth/login`) except `/api/health` and the public `/api/auth` routes.
Without one the API answers `401`; **admin** endpoints answer `403` to other users.
An admin without two-factor authentication gets `403` with detail
`two_factor_setup_required` everywhere except `/api/auth/me` and `/api/auth/2fa`.
A browser locked after inactivity gets `423` with detail `session_locked` everywhere
except `/api/auth/me` (which answers with `locked: true`), `/unlock`, `/lock` and
`/logout`.
Watchlist, portfolio, alerts, preferences and the assistant act on the signed-in
user's own data. Writes from another site's page are refused (`403`).
Ids are UUIDs (text). `{id}` in a path is the `id` from a response; another user's
id answers `404`, like an id that doesn't exist.

## Auth

| Method | Path | Description |
|--------|------|-------------|
| GET    | `/api/auth/options` | Public: whether reset-by-email is available, minimum password length |
| POST   | `/api/auth/login` | Sign in (`email`, `password`). Returns `{user}` and sets the session cookie, or `{two_factor}` (challenge `token`, `methods`) when a code is needed |
| POST   | `/api/auth/2fa/verify` | Public: finish signing in (`token`, `method`: totp/email/recovery, `code`, `remember_device`) |
| POST   | `/api/auth/2fa/resend` | Public: email a new sign-in code (once a minute) |
| GET    | `/api/auth/2fa` | Your 2FA status (methods, recovery codes left, remembered devices, required) |
| POST   | `/api/auth/2fa/totp` · `/totp/confirm` | Start authenticator setup (secret, `otpauth://` URI, QR SVG) / turn it on with a code |
| POST   | `/api/auth/2fa/email` · `/email/confirm` | Email a code / turn email codes on with it |
| POST   | `/api/auth/2fa/{totp,email}/disable` | Turn a method off (`password`) |
| POST   | `/api/auth/2fa/recovery-codes` | New recovery codes (`password`); shown once |
| DELETE | `/api/auth/2fa/trusted-devices` | Forget every remembered device |
| POST   | `/api/auth/logout` | Sign out this browser |
| GET    | `/api/auth/me` | The signed-in user (`locked`: the lock screen is due) |
| POST   | `/api/auth/active` | The page reports recent use (mouse, keyboard, touch); `423` once locked |
| POST   | `/api/auth/lock` | Lock this browser now |
| POST   | `/api/auth/unlock` | Unlock with `password` (no 2FA code); `LOCK_MAX_ATTEMPTS` wrong ones sign the browser out (`401`) |
| POST   | `/api/auth/password` | Change password (signs out other browsers) |
| GET    | `/api/auth/invites/{token}` | Public: check an invite link |
| POST   | `/api/auth/invites/{token}/accept` | Public: create the account (`name`, `password`; `email` for the setup link) and sign in |
| POST   | `/api/auth/password-reset` | Public: email a reset link (needs email set up) |
| GET/POST | `/api/auth/password-reset/{token}` | Public: check a reset link / set the new password |

## Your account

| Method | Path | Description |
|--------|------|-------------|
| PUT    | `/api/account/name` | Change your name (`name`); returns the user |
| GET    | `/api/account/email-change` | The change waiting for its link (`new_email`), or `null` |
| POST   | `/api/account/email-change` | `new_email`, `password`: email a confirmation link to the new address (expires after `EMAIL_CHANGE_HOURS`, 24) and tell the old one. `409` without email set up |
| DELETE | `/api/account/email-change` | Cancel the waiting change |
| GET/POST | `/api/account/email-change/{token}` | Public: check a confirmation link / switch to the new address (the old one is told) |
| POST   | `/api/account/clear-portfolio` | `password`: delete your transactions, cash movements and notes (watchlist, alerts and settings stay) |
| POST   | `/api/account/delete` | `password`, `confirm: "DELETE"`: delete your account and everything in it, and sign out. Refused for the only admin |

## Admin

All admin only.

| Method | Path | Description |
|--------|------|-------------|
| GET    | `/api/admin/users` | All accounts |
| PATCH  | `/api/admin/users/{id}` | Change `role` or `is_active` (not your own; one active admin always remains) |
| DELETE | `/api/admin/users/{id}` | Delete an account and its data |
| POST   | `/api/admin/users/{id}/reset-link` | One-time password reset link (also emailed if possible) |
| POST   | `/api/admin/users/{id}/reset-2fa` | Turn off a user's 2FA (lost phone and recovery codes) |
| GET/POST | `/api/admin/invites` | Pending invites / invite an email (`email`, `role`); returns the link |
| DELETE | `/api/admin/invites/{id}` | Revoke a pending invite |

## Meta

| Method | Path | Description |
|--------|------|-------------|
| GET    | `/api/health` | Health check |
| GET    | `/api/status` | Global status (last sync, provider, session, counts) |
| GET    | `/api/market-status` | IDX trading status (open / break / closed), and when an order placed now trades and settles (T+2) |
| GET    | `/api/providers` | Active data providers + registry |
| GET    | `/api/indexes` | Available index names |
| GET    | `/api/data-health` | Jobs, freshness, coverage, suspicious values (admin) |
| GET/PUT | `/api/preferences` | Your preferences: investing style, assistant access to your data, `assistant_save_chats` (`false` also deletes saved chats), `display` settings (camelCase, as the Settings menu), `alerts_seen_at` (only moves forward), `trading_costs` (buy/sell fee and dividend tax, %), `daily_digest` (summary email), `alert_emails`, `quiet_hours` (`{start, end}` as `HH:MM` Jakarta time, or `null`), `benchmark` (`COMPOSITE`, `LQ45` or `JII`), `risk_limits` (`stock_pct`, `sector_pct`) |
| POST   | `/api/preferences/digest/preview` | Email today's summary to yourself now (409 without email or followed stocks) |

## Stocks

| Method | Path | Description |
|--------|------|-------------|
| GET    | `/api/stocks?index=LQ45&index=IDX30` | Stocks (AND across indices) + latest price/change |
| POST   | `/api/stocks` | Track a new ticker |
| GET    | `/api/stocks/{ticker}` | Single tracked stock summary |
| GET    | `/api/stocks/{ticker}/history?interval=1d\|1m` | OHLCV bars for charts |
| GET    | `/api/stocks/{ticker}/fundamentals` | Yearly fundamentals + PBV/RoE |
| GET    | `/api/stocks/{ticker}/recommendation` | Buy-signal score + rating + conviction + factors |
| GET    | `/api/track-record` | How past ratings (your style) beat the median stock: backtest summary + live record |
| GET    | `/api/stocks/{ticker}/valuation` | PBV/RoE vs own history (percentile) |
| GET    | `/api/stocks/{ticker}/dividends` | Dividend history + trailing yield |
| GET    | `/api/stocks/{ticker}/company` | Company profile + board/management |
| POST/DELETE | `/api/stocks/{ticker}/track` | Add/remove a symbol from the intraday set |
| GET    | `/api/search?q=&all=` | Symbol search (IDX-only by default; `all=1` for every exchange) |
| GET    | `/api/catalog?q=&limit=&offset=` | Browse the full IDX catalog |

## Market and indices

| Method | Path | Description |
|--------|------|-------------|
| GET    | `/api/market/overview` | Breadth, top movers, sector performance |
| GET    | `/api/indices` | Latest value + change of 33 IDX stock indices |
| GET    | `/api/indices/{code}/history?range=1y\|5y\|max` | Daily bars for one index |

## Screener

| Method | Path | Description |
|--------|------|-------------|
| GET    | `/api/screener?min_score=&max_pbv=&min_roe=&rating=&sector=&buy_only=` | Rank/filter the universe |
| POST   | `/api/screener/sync` | Background sync of missing fundamentals (capped) |
| POST   | `/api/screener/sync?all=true` | Paced "sync all missing" |
| POST   | `/api/screener/sync/cancel` | Stop the running sync |
| GET    | `/api/screener/sync/status` | Progress of the sync job |

## Watchlist

| Method | Path | Description |
|--------|------|-------------|
| GET    | `/api/watchlist` | Watchlist with price + fundamentals + ratios |
| POST   | `/api/watchlist/{ticker}` | Add a ticker (fetches fundamentals) |
| DELETE | `/api/watchlist/{ticker}` | Remove a ticker |
| POST   | `/api/watchlist/refresh` | Re-sync all watchlist fundamentals |

## Portfolio

| Method | Path | Description |
|--------|------|-------------|
| GET    | `/api/portfolio` | Holdings + totals (average-cost P/L) |
| GET/POST/DELETE | `/api/portfolio/transactions` | Manage transactions |
| GET    | `/api/portfolio/history` | Portfolio value over time |
| GET    | `/api/portfolio/risk` | Concentration, sectors, beta vs IHSG, stress test, drawdown |
| GET    | `/api/portfolio/dividend-calendar` | Expected (projected) dividends for holdings + watchlist |
| GET    | `/api/portfolio/dividend-income` | Net dividends per month: last 12 received (by ex-date), next 6 expected |
| GET    | `/api/portfolio/cash` | Cash in the trading account (RDN): available, settling (T+2), account value, gain on net deposits, money-weighted annual return (after a year), and the deposits/withdrawals |
| POST   | `/api/portfolio/cash` | Record a deposit or withdrawal (`kind`, `amount`, `day`, `note`) |
| DELETE | `/api/portfolio/cash/{id}` | Delete one |
| GET    | `/api/portfolio/notes` | Your holding notes with the last close and flags (`review_due`, `target_reached`, `stop_hit`) |
| PUT    | `/api/portfolio/notes/{ticker}` | Create or replace a note (`thesis`, `target`, `stop`, `review_on`) |
| DELETE | `/api/portfolio/notes/{ticker}` | Delete it |
| GET    | `/api/portfolio/tax-summary?year=` | A year's holdings on 31 December (acquisition cost, year-end value), sales (0.1% final tax) and dividends, for the SPT |

## News

| Method | Path | Description |
|--------|------|-------------|
| GET    | `/api/news?scope=&ticker=&topic=&source=&q=&with_stocks=&limit=&offset=` | Headlines, newest first, with the stocks and topics matched and the stored AI explanation. `scope`: all, mine (holdings and watchlist), holdings, watchlist; `ticker` narrows to one stock; `with_stocks` keeps only headlines that mention a stock; `sector` those that mention a stock in that sector; `policy` only government policy; `policy_kind` (export, tax, subsidy, royalty, trade, price, permit, market_rule); `theme` (a code from `/themes`); `affects=TICKER` policy headlines about the stock's themes or naming it; `world_event` (war, sanctions, trade, central_bank, china, opec) |
| POST   | `/api/advisor/stocks/{ticker}?fresh=` | The AI's second opinion (view, confidence, summary, reasons and risks citing fact ids, what would change it, sources, data dates). Logged; today's view returned again (`reused`) unless `fresh` or the price moved on. One assistant question; 503 when the AI isn't configured, busy or over the daily limit |
| GET    | `/api/advisor/stocks/{ticker}` | The user's latest view of the stock, or null (no AI) |
| GET    | `/api/advisor/track-record` | Past views with the price then, since, after 20 trading days and IHSG over the same days; totals per view |
| GET    | `/api/advisor/exposure?scope=holdings\|watchlist\|mine` | Per stock: rating, recent news and their AI readings, policy news, macro tailwinds/headwinds, world events, lean, and whether rating and evidence line up (no AI) |
| GET    | `/api/news/world?days=` | Big global events of the last `days` (1-30, default 7): headline count and latest, the indicators each usually moves and how they moved, the stocks exposed through them, and the user's own (holdings and watchlist) with tailwind/headwind |
| GET    | `/api/news/themes` | The parts of the market policy news is tagged with, and the stocks in each |
| GET    | `/api/news/sources` | The news sources, with their sites (for credit) |
| POST   | `/api/news/{id}/explain` | The AI's reading (summary, effect per stock; for policy headlines also `policy`: what changed, starts, gains, loses). Stored after the first request; the first one counts as an assistant question. 503 when the AI isn't configured or is busy |

## Economy indicators (macro)

| Method | Path | Description |
|--------|------|-------------|
| GET    | `/api/macro` | Each indicator: last value and date, `change_1m` / `change_3m` (% or, for `change_kind` points, percentage points), `stale`, a year of `history`, and the stocks it moves (`links`: label, sign, why, tickers) |
| GET    | `/api/macro/stocks/{ticker}` | What moves one stock: its linked indicators with the last month's change and `effect` (tailwind / headwind / flat / unknown) |
| PUT    | `/api/macro/{code}/points/{day}` | **Admin.** Enter or correct the BI rate or inflation (`{value}`, %) for a date; 400 for indicators that update by themselves |
| DELETE | `/api/macro/{code}/points/{day}` | **Admin.** Remove an entered value |

## Alerts

| Method | Path | Description |
|--------|------|-------------|
| GET/POST | `/api/alerts` | List / create alert rules (`dividend_soon`: threshold = days before the estimated cum date, default 3; `company_news`: no threshold; `macro_move`: % move, default 5, 0.5-50; 400 when no indicator is linked to the stock; `policy_news`: no threshold) |
| POST   | `/api/alerts/policy-for-mine` | A `policy_news` alert for every held or watched stock without one; returns the tickers added and how many had one |
| POST   | `/api/alerts/{id}/toggle` | Pause / resume an alert |
| DELETE | `/api/alerts/{id}` | Delete an alert |
| GET    | `/api/alerts/events` | Recent triggered alerts |
| GET    | `/api/alerts/notifications` | Telegram status |
| POST   | `/api/alerts/notifications/test` | Send a Telegram test message |

## Mail

| Method | Path | Description |
|--------|------|-------------|
| GET    | `/api/mail/status` | Whether email is configured (provider, sender, recipient count, setup hint) (admin) |
| POST   | `/api/mail/test` | Send a test email to `MAIL_TO` (admin) |

## Assistant

| Method | Path | Description |
|--------|------|-------------|
| GET    | `/api/assistant/status` | Whether the assistant is configured + usage |
| POST   | `/api/assistant/chat` | Ask a question (answers via read-only tools). Send `chat_id` to continue a saved chat; the answer returns the chat's id (`null` when saving is off) |
| GET    | `/api/assistant/chats` | Your saved chats, most recently used first |
| GET    | `/api/assistant/chats/{id}` | One chat with its messages (`404` once expired) |
| DELETE | `/api/assistant/chats/{id}` | Delete a chat |
| DELETE | `/api/assistant/chats` | Delete all your chats |
