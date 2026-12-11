"""
alerts/service.py
-----------------
Evaluate alert rules and record in-app notifications.

`evaluate_alert` is pure (unit-tested); `evaluate_alerts` loads the data and
writes `AlertEvent` rows. Rating-change detection uses per-user `RatingState`
snapshots, scored with each user's own investing style.
"""

import logging
from datetime import date, datetime, timedelta

from sqlalchemy import select

import mail
from accounts.models import User
from accounts.preferences import alert_email_settings, styles_by_user
from alerts.models import Alert, AlertEvent, RatingState
from alerts.notify import send_quietly
from clock import local_today, utcnow
from config import settings
from database import AsyncSessionLocal
from market.prices import latest_daily
from portfolio.dividend_calendar import UpcomingDividend, next_expected
from signals.recommendation import compute_universe_cached, rating_label
from signals.schemas import Rating

log = logging.getLogger("bursa.alerts")

THRESHOLD_TYPES = {"price_above", "price_below", "pct_change"}
DIVIDEND_DAYS_DEFAULT = 3
# One reminder per expected dividend (they're about a year apart).
_DIVIDEND_REPEAT = timedelta(days=30)


def dividend_due(
    upcoming: UpcomingDividend | None, today: date, days_ahead: float | None
) -> int | None:
    """Days until the expected cum date when it's within `days_ahead`, else None."""
    if upcoming is None:
        return None
    days = (upcoming["cum_date"] - today).days
    limit = DIVIDEND_DAYS_DEFAULT if days_ahead is None else days_ahead
    return days if 0 <= days <= limit else None


def _dividend_message(ticker: str, upcoming: UpcomingDividend) -> str:
    return (
        f"{ticker} dividend expected: last day to buy ≈ "
        f"{upcoming['cum_date']:%a %d %b} (ex-date ≈ {upcoming['expected_ex_date']:%d %b}), "
        f"about Rp {upcoming['amount_per_share']:,.0f}/share. Estimated from last year's "
        "dates; check the company's announcement."
    )


def evaluate_alert(
    alert_type: str,
    threshold: float | None,
    price: float | None,
    prev_close: float | None,
    rating: Rating | None,
    prev_rating: Rating | None,
) -> tuple[bool, float | None]:
    """Return (triggered, value) for a single rule."""
    if alert_type == "price_above":
        if price is not None and threshold is not None and price >= threshold:
            return True, price
    elif alert_type == "price_below":
        if price is not None and threshold is not None and price <= threshold:
            return True, price
    elif alert_type == "pct_change":
        if price is not None and prev_close:
            pct = (price - prev_close) / prev_close * 100
            if threshold is not None and abs(pct) >= abs(threshold):
                return True, round(pct, 2)
    elif alert_type == "rating_change":
        if rating and prev_rating and rating != prev_rating:
            return True, None
    return False, None


def _message(
    alert: Alert, value: float | None, rating: Rating | None, prev_rating: Rating | None
) -> str:
    t = alert.ticker
    if alert.type == "price_above":
        return f"{t} price {value:g} ≥ {alert.threshold:g}"
    if alert.type == "price_below":
        return f"{t} price {value:g} ≤ {alert.threshold:g}"
    if alert.type == "pct_change":
        return f"{t} moved {value:+.2f}% today"
    if alert.type == "rating_change":
        before = rating_label(prev_rating) if prev_rating else "no rating"
        after = rating_label(rating) if rating else "no rating"
        return f"{t} signal {before} → {after}"
    return f"{t} alert"


async def evaluate_alerts() -> int:
    """Evaluate every active alert of every user; return the number of events created."""
    async with AsyncSessionLocal() as session:
        alerts = (
            await session.execute(
                select(Alert).where(Alert.active.is_(True), Alert.user_id.is_not(None))
            )
        ).scalars().all()
        if not alerts:
            return 0

        user_ids = {a.user_id for a in alerts}
        tickers = sorted({a.ticker for a in alerts})
        today = local_today()
        upcoming = await next_expected(
            session, sorted({a.ticker for a in alerts if a.type == "dividend_soon"}), today
        )
        price_map = await latest_daily(session, tickers)
        # Ratings depend on each user's investing style: score once per style used.
        style_of = await styles_by_user(session, user_ids)
        recs = {st: await compute_universe_cached(session, st) for st in set(style_of.values())}
        states = {
            (s.user_id, s.ticker): s
            for s in (
                await session.execute(
                    select(RatingState).where(
                        RatingState.user_id.in_(user_ids), RatingState.ticker.in_(tickers)
                    )
                )
            ).scalars().all()
        }
        # Telegram is the operator's own chat (backend/.env): only admins' alerts go there.
        admins = set((
            await session.execute(
                select(User.id).where(User.id.in_(user_ids), User.role == "admin")
            )
        ).scalars().all())

        # Users who want their alerts by email (alerts/emails.py sends them).
        emailed: set[int] = set()
        if mail.configured():
            wants = await alert_email_settings(session, user_ids)
            emailed = {uid for uid, (on, _) in wants.items() if on}

        cooldown = timedelta(hours=settings.alert_cooldown_hours)
        outbox: list[str] = []  # sent after the events are safely committed (admins only)
        now = utcnow()
        created = 0

        for a in alerts:
            assert a.user_id is not None  # filtered in the query
            info = price_map.get(a.ticker, {})
            price = info.get("close")
            prev = info.get("prev_close")
            rec = recs[style_of[a.user_id]].get(a.ticker)
            rating = rec.rating if rec else None
            state = states.get((a.user_id, a.ticker))
            prev_rating = state.rating if state else None

            if a.type == "dividend_soon":
                due = dividend_due(upcoming.get(a.ticker), today, a.threshold)
                if due is None or (
                    a.last_triggered_at and now - a.last_triggered_at < _DIVIDEND_REPEAT
                ):
                    continue
                message = _dividend_message(a.ticker, upcoming[a.ticker])
                session.add(AlertEvent(user_id=a.user_id, alert_id=a.id, ticker=a.ticker,
                                       triggered_at=now, value=due, message=message,
                                       email_pending=a.user_id in emailed))
                a.last_triggered_at = now
                created += 1
                if a.user_id in admins:
                    outbox.append(message)
                continue

            triggered, value = evaluate_alert(
                a.type, a.threshold, price, prev, rating, prev_rating
            )

            # Keep the rating snapshot current (also creates the baseline).
            if a.type == "rating_change" and rec is not None:
                if state is None:
                    state = RatingState(
                        user_id=a.user_id,
                        ticker=a.ticker,
                        rating=rec.rating,
                        strength=rec.strength,
                        updated_at=now,
                    )
                    states[(a.user_id, a.ticker)] = state  # two alerts on one ticker
                    session.add(state)
                elif state.rating != rec.rating:
                    state.rating = rec.rating
                    state.strength = rec.strength
                    state.updated_at = now

            if not triggered:
                continue
            # Throttle price/pct alerts; rating changes are event-based.
            if (
                a.type != "rating_change"
                and a.last_triggered_at
                and now - a.last_triggered_at < cooldown
            ):
                continue

            message = _message(a, value, rating, prev_rating)
            session.add(
                AlertEvent(
                    user_id=a.user_id,
                    alert_id=a.id,
                    ticker=a.ticker,
                    triggered_at=now,
                    value=value,
                    message=message,
                    email_pending=a.user_id in emailed,
                )
            )
            a.last_triggered_at = now
            created += 1
            if a.user_id in admins:
                outbox.append(message)

        await session.commit()

    if created:
        log.info("Alerts: %d event(s) created", created)
    for message in outbox:  # in-app events are recorded first; delivery is best-effort
        await send_quietly(f"🔔 Bursa: {message}")
    if created:
        from alerts.emails import send_alert_emails

        await send_alert_emails()
    return created


async def record_news_alerts(mentions: list[tuple[str, str]]) -> int:
    """`company_news` alerts for fresh headlines: `mentions` are (ticker, title) of
    company-event articles stored just now. One event per alert and headline, at
    most 3 per alert per run (a busy news day mustn't flood the bell)."""
    if not mentions:
        return 0
    by_ticker: dict[str, list[str]] = {}
    for ticker, title in mentions:
        by_ticker.setdefault(ticker, []).append(title)
    async with AsyncSessionLocal() as session:
        alerts = (
            await session.execute(
                select(Alert).where(
                    Alert.active.is_(True),
                    Alert.type == "company_news",
                    Alert.ticker.in_(sorted(by_ticker)),
                )
            )
        ).scalars().all()
        if not alerts:
            return 0
        user_ids = {a.user_id for a in alerts}
        admins = set((
            await session.execute(
                select(User.id).where(User.id.in_(user_ids), User.role == "admin")
            )
        ).scalars().all())
        emailed: set[int] = set()
        if mail.configured():
            wants = await alert_email_settings(session, user_ids)
            emailed = {uid for uid, (on, _) in wants.items() if on}
        now = utcnow()
        outbox: list[str] = []
        created = 0
        for a in alerts:
            for title in by_ticker[a.ticker][:3]:
                message = f"{a.ticker} news: {title}"[:255]
                session.add(AlertEvent(user_id=a.user_id, alert_id=a.id, ticker=a.ticker,
                                       triggered_at=now, value=None, message=message,
                                       email_pending=a.user_id in emailed))
                created += 1
                if a.user_id in admins:
                    outbox.append(message)
            a.last_triggered_at = now
        await session.commit()
    log.info("News alerts: %d event(s) created", created)
    for message in outbox:
        await send_quietly(f"📰 Bursa: {message}")
    from alerts.emails import send_alert_emails

    await send_alert_emails()
    return created


POLICY_PER_RUN = 3  # headlines per user per news fetch
POLICY_TICKERS_SHOWN = 4


async def record_policy_alerts(stored_since: datetime, published_since: datetime) -> int:
    """`policy_news` alerts: policy headlines stored since `stored_since` (this fetch)
    and published since `published_since`, about a part of the market (theme) of a
    stock with the alert, or naming it. One event per user and headline, naming
    every one of their stocks it touches; at most 3 headlines per user per fetch."""
    from market.models import StockProfile
    from news.matching import split_topics
    from news.models import NewsArticle, NewsMention
    from news.policy import BY_THEME, themes_for

    async with AsyncSessionLocal() as session:
        articles = list((await session.execute(
            select(NewsArticle).where(
                NewsArticle.policy_kinds != ",",
                NewsArticle.fetched_at >= stored_since,
                NewsArticle.published_at >= published_since,
            ).order_by(NewsArticle.published_at.desc())
        )).scalars().all())
        if not articles:
            return 0
        alerts = list((await session.execute(
            select(Alert).where(Alert.active.is_(True), Alert.type == "policy_news")
            .order_by(Alert.ticker)
        )).scalars().all())
        if not alerts:
            return 0
        tickers = sorted({a.ticker for a in alerts})
        profiles = {p.ticker: p for p in (await session.execute(
            select(StockProfile).where(StockProfile.ticker.in_(tickers))
        )).scalars().all()}
        stock_themes = {
            t: set(themes_for(t, profiles[t].sector if t in profiles else None,
                              profiles[t].industry if t in profiles else None))
            for t in tickers
        }
        named: dict[int, set[str]] = {}
        for article_id, ticker in (await session.execute(
            select(NewsMention.article_id, NewsMention.ticker)
            .where(NewsMention.article_id.in_([a.id for a in articles]))
        )).tuples():
            named.setdefault(article_id, set()).add(ticker)

        by_user: dict[int, list[Alert]] = {}
        for a in alerts:
            by_user.setdefault(a.user_id, []).append(a)
        admins = set((await session.execute(
            select(User.id).where(User.id.in_(list(by_user)), User.role == "admin")
        )).scalars().all())
        emailed: set[int] = set()
        if mail.configured():
            wants = await alert_email_settings(session, set(by_user))
            emailed = {uid for uid, (on, _) in wants.items() if on}

        now = utcnow()
        outbox: list[str] = []
        created = 0
        for user_id, mine in by_user.items():
            sent = 0
            for art in articles:
                if sent >= POLICY_PER_RUN:
                    break
                themes = set(split_topics(art.themes or ","))
                hits = [a for a in mine
                        if themes & stock_themes[a.ticker] or a.ticker in named.get(art.id, set())]
                if not hits:
                    continue
                codes = [a.ticker for a in hits]
                shown = ", ".join(codes[:POLICY_TICKERS_SHOWN]) + (
                    f" +{len(codes) - POLICY_TICKERS_SHOWN}"
                    if len(codes) > POLICY_TICKERS_SHOWN else "")
                groups = [BY_THEME[t].label.lower() for t in sorted(themes) if t in BY_THEME]
                about = f" ({', '.join(groups[:2])})" if groups else ""
                message = f"Policy for {shown}{about}: {art.title}"[:255]
                session.add(AlertEvent(user_id=user_id, alert_id=hits[0].id,
                                       ticker=hits[0].ticker, triggered_at=now, value=None,
                                       message=message, email_pending=user_id in emailed))
                for a in hits:
                    a.last_triggered_at = now
                created += 1
                sent += 1
                if user_id in admins:
                    outbox.append(message)
        await session.commit()
    if created:
        log.info("Policy alerts: %d event(s) created", created)
    for message in outbox:
        await send_quietly(f"🏛️ Bursa: {message}")
    if created:
        from alerts.emails import send_alert_emails

        await send_alert_emails()
    return created


_MACRO_REPEAT = timedelta(days=5)
MACRO_DEFAULT_PCT = 5.0
MACRO_POINTS = 0.25  # a BI rate step; inflation moving this much in a month


async def record_macro_alerts() -> int:
    """`macro_move` alerts: an indicator linked to the stock moved a lot (a week for
    daily prices, a new value for monthly ones and rates). One event per alert, at
    most every 5 days, naming the moves and what they mean for the stock."""
    from clock import local_today
    from macro.indicators import BY_CODE, links_for
    from macro.models import MacroPoint
    from macro.service import recent_move
    from market.models import StockProfile

    now = utcnow()
    today = local_today()
    async with AsyncSessionLocal() as session:
        alerts = (
            await session.execute(
                select(Alert).where(Alert.active.is_(True), Alert.type == "macro_move")
            )
        ).scalars().all()
        alerts = [a for a in alerts
                  if not a.last_triggered_at or now - a.last_triggered_at >= _MACRO_REPEAT]
        if not alerts:
            return 0
        points: dict[str, list[MacroPoint]] = {}
        for p in (await session.execute(
            select(MacroPoint).where(MacroPoint.day >= today - timedelta(days=120))
            .order_by(MacroPoint.code, MacroPoint.day)
        )).scalars().all():
            points.setdefault(p.code, []).append(p)
        moves = {code: recent_move(BY_CODE[code], pts, now, today)
                 for code, pts in points.items() if code in BY_CODE}
        profiles = {
            p.ticker: p for p in (await session.execute(
                select(StockProfile).where(StockProfile.ticker.in_({a.ticker for a in alerts}))
            )).scalars().all()
        }
        user_ids = {a.user_id for a in alerts}
        admins = set((
            await session.execute(
                select(User.id).where(User.id.in_(user_ids), User.role == "admin")
            )
        ).scalars().all())
        emailed: set[int] = set()
        if mail.configured():
            wants = await alert_email_settings(session, user_ids)
            emailed = {uid for uid, (on, _) in wants.items() if on}
        outbox: list[str] = []
        created = 0
        for a in alerts:
            prof = profiles.get(a.ticker)
            parts: list[str] = []
            biggest = 0.0
            for lk in links_for(a.ticker, prof.sector if prof else None,
                                prof.industry if prof else None):
                ind = BY_CODE[lk.code]
                moved = moves.get(lk.code)
                if moved is None:
                    continue
                limit = MACRO_POINTS if ind.change_kind == "points" else (
                    a.threshold or MACRO_DEFAULT_PCT)
                if abs(moved) < limit:
                    continue
                size = f"{moved:+.2f} pt" if ind.change_kind == "points" else f"{moved:+.1f}%"
                good = "tailwind" if moved * lk.sign > 0 else "headwind"
                parts.append(f"{ind.name} {size} ({good})")
                biggest = max(biggest, abs(moved))
            if not parts:
                continue
            message = f"{a.ticker}: " + "; ".join(dict.fromkeys(parts))
            message = message[:255]
            session.add(AlertEvent(user_id=a.user_id, alert_id=a.id, ticker=a.ticker,
                                   triggered_at=now, value=biggest, message=message,
                                   email_pending=a.user_id in emailed))
            a.last_triggered_at = now
            created += 1
            if a.user_id in admins:
                outbox.append(message)
        await session.commit()
    log.info("Macro alerts: %d event(s) created", created)
    for message in outbox:
        await send_quietly(f"🌐 Bursa: {message}")
    if created:
        from alerts.emails import send_alert_emails

        await send_alert_emails()
    return created
