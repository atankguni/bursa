"""
Sign-in endpoints (public, except /me, /password, /sessions and /activity).

The session lives in an HttpOnly cookie, so page scripts can never read it.
SameSite=Lax keeps other sites from sending it with their requests, and
`main.py` additionally rejects writes whose Origin isn't the app's own.
"""

import html
from datetime import timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

import mail
from accounts import auth, passwords, security_log, two_factor
from accounts.models import PasswordReset, User, UserSession
from accounts.schemas import (
    AcceptInviteIn,
    AuthOptionsOut,
    InviteInfoOut,
    LoginIn,
    LoginOut,
    MeOut,
    PasswordChangeIn,
    ResetPasswordIn,
    ResetRequestIn,
    SecurityEventKind,
    SecurityEventOut,
    SessionOut,
    TwoFactorChallengeOut,
    UnlockIn,
)
from clock import utcnow
from config import settings
from deps import current_user, get_session, session_token, signed_in_session, signed_in_user
from mail.templates import layout

router = APIRouter(prefix="/api/auth", tags=["auth"])

# Don't send a user more than one reset email in this window.
_RESET_EMAIL_INTERVAL = timedelta(minutes=2)


def client_ip(request: Request) -> str | None:
    # nginx sets X-Real-IP; direct (dev) connections use the socket address.
    return request.headers.get("x-real-ip") or (request.client.host if request.client else None)


def _set_cookie(response: Response, raw: str) -> None:
    response.set_cookie(
        settings.session_cookie_name, raw,
        max_age=settings.session_days * 86400,
        httponly=True, secure=settings.session_cookie_secure, samesite="lax", path="/",
    )


# "Remember this device": only ever sent to the sign-in endpoints.
TRUSTED_COOKIE = "bursa_trusted"
TRUSTED_PATH = "/api/auth"


def set_trusted_cookie(response: Response, raw: str) -> None:
    response.set_cookie(
        TRUSTED_COOKIE, raw,
        max_age=settings.trusted_device_days * 86400,
        httponly=True, secure=settings.session_cookie_secure, samesite="lax",
        path=TRUSTED_PATH,
    )


# Identifies the browser for the activity log ("new device" sign-ins). Random,
# not a secret: it grants nothing. Browsers cap cookie lifetimes at 400 days.
DEVICE_COOKIE = "bursa_device"


async def log_event(
    session: AsyncSession, user_id: str, kind: SecurityEventKind, request: Request,
    detail: str | None = None,
) -> None:
    """An activity-log entry with the asking browser's address and device."""
    await security_log.record(
        session, user_id, kind, ip=client_ip(request),
        user_agent=request.headers.get("user-agent"), detail=detail,
    )


async def sign_in(
    session: AsyncSession, user: User, request: Request, response: Response
) -> MeOut:
    ip, user_agent = client_ip(request), request.headers.get("user-agent")
    raw = await auth.create_session(session, user, user_agent, ip)
    _set_cookie(response, raw)

    device = request.cookies.get(DEVICE_COOKIE)
    if not device or len(device) > 64:
        device = auth.new_token()[0]
    device_hash = auth.hash_token(device)
    new_device = await security_log.is_new_device(session, user.id, device_hash)
    await security_log.record(
        session, user.id, "sign_in", ip=ip, user_agent=user_agent,
        device_hash=device_hash, new_device=new_device,
    )
    response.set_cookie(
        DEVICE_COOKIE, device, max_age=400 * 86400, httponly=True,
        secure=settings.session_cookie_secure, samesite="lax", path=TRUSTED_PATH,
    )
    if new_device:
        when = utcnow().astimezone(ZoneInfo(settings.timezone)).strftime("%d %b %Y, %H:%M %Z")
        await two_factor.notify(
            user, "New sign-in to your Bursa account",
            f"Your account was signed in from a device it hadn't used before: "
            f"{security_log.describe_device(user_agent)}, address {ip or 'unknown'}, "
            f"on {when}. You can sign it out in Settings → Security.",
        )
    return MeOut.model_validate(user)


def _bad_request(exc: auth.AuthError) -> HTTPException:
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("/options", response_model=AuthOptionsOut)
async def options() -> AuthOptionsOut:
    return AuthOptionsOut(
        password_reset_by_email=mail.configured(),
        password_min_length=settings.password_min_length,
        password_min_score=settings.password_min_score,
    )


@router.post("/login", response_model=LoginOut)
async def login(
    payload: LoginIn, request: Request, response: Response,
    session: AsyncSession = Depends(get_session),
) -> LoginOut:
    """Check the password. With 2FA on (and this device not remembered) the answer
    is a challenge for /api/auth/2fa/verify instead of a session."""
    ip = client_ip(request)
    if await auth.login_blocked(payload.email, ip):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed sign-in attempts. Try again in a few minutes.",
        )
    user = await auth.authenticate(session, payload.email, payload.password)
    if user is None:
        await auth.record_failure(payload.email, ip)
        known = await auth.user_by_email(session, payload.email)
        if known is not None:
            await log_event(
                session, known.id, "sign_in_failed", request,
                "wrong password" if known.is_active else "account disabled",
            )
        # Same message whether the email exists or not.
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    # The only moment the plain password is known: flag it if today's policy
    # (stronger than when it was chosen, or a breach since) would refuse it.
    weak = await passwords.is_weak(payload.password, email=user.email, name=user.name)
    if weak is not None and weak != user.password_weak:
        user.password_weak = weak
        await session.commit()
    if user.has_2fa and not await two_factor.is_trusted(
        session, user, request.cookies.get(TRUSTED_COOKIE)
    ):
        # Failures aren't cleared yet: wrong codes keep counting toward the limit.
        raw, challenge = await two_factor.start_login(session, user)
        return LoginOut(two_factor=TwoFactorChallengeOut(
            token=raw,
            methods=two_factor.login_methods(user),
            email_hint=two_factor.email_hint(user.email),
            email_sent=challenge.email_sent_at is not None,
        ))
    await auth.clear_failures(payload.email)
    return LoginOut(user=await sign_in(session, user, request, response))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request, response: Response, session: AsyncSession = Depends(get_session)
) -> Response:
    raw = session_token(request)
    if raw:
        await auth.revoke_session(session, raw)
    response.status_code = status.HTTP_204_NO_CONTENT
    response.delete_cookie(settings.session_cookie_name, path="/")
    return response


@router.get("/me", response_model=MeOut)
async def me(
    current: tuple[UserSession, User] = Depends(signed_in_session),
    session: AsyncSession = Depends(get_session),
) -> MeOut:
    """Who is signed in, also while locked (the page then shows the lock screen)."""
    sess, user = current
    locked = await auth.is_locked(session, sess, user)
    return MeOut.model_validate(user).model_copy(update={"locked": locked})


# --- inactivity lock ----------------------------------------------------------
@router.post("/active", status_code=status.HTTP_204_NO_CONTENT)
async def report_activity(
    user: User = Depends(signed_in_user),  # 423 once locked: activity can't lift a lock
    current: tuple[UserSession, User] = Depends(signed_in_session),
    session: AsyncSession = Depends(get_session),
) -> Response:
    """The page reports that someone used it (mouse, keyboard, touch) recently."""
    await auth.mark_active(session, current[0])
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/lock", status_code=status.HTTP_204_NO_CONTENT)
async def lock(
    current: tuple[UserSession, User] = Depends(signed_in_session),
    session: AsyncSession = Depends(get_session),
) -> Response:
    """Lock this browser now (idle timer in the page, or "Lock now")."""
    await auth.lock(session, current[0])
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/unlock", response_model=MeOut)
async def unlock(
    payload: UnlockIn, request: Request,
    current: tuple[UserSession, User] = Depends(signed_in_session),
    session: AsyncSession = Depends(get_session),
) -> MeOut | JSONResponse:
    """Unlock with the password (no 2FA code: this browser already passed it).
    Too many wrong passwords sign the browser out."""
    sess, user = current
    if not await auth.is_locked(session, sess, user):  # e.g. unlocked in another tab
        return MeOut.model_validate(user)
    ip = client_ip(request)
    if await auth.login_blocked(user.email, ip):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed attempts. Try again in a few minutes.",
        )
    if await auth.unlock(session, sess, user, payload.password):
        await auth.clear_failures(user.email)
        await log_event(session, user.id, "session_unlocked", request)
        return MeOut.model_validate(user)

    await auth.record_failure(user.email, ip)
    await log_event(session, user.id, "sign_in_failed", request,
                    "wrong password on the lock screen")
    if sess.unlock_failures >= settings.lock_max_attempts:
        failures = sess.unlock_failures
        await session.delete(sess)
        await log_event(session, user.id, "session_revoked", request,
                        f"{failures} wrong passwords on the lock screen")
        response = JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": "Signed out after too many wrong passwords."},
        )
        response.delete_cookie(settings.session_cookie_name, path="/")
        return response
    left = settings.lock_max_attempts - sess.unlock_failures
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"Wrong password. {left} attempt{'' if left == 1 else 's'} left before "
               "this browser is signed out.",
    )


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(
    payload: PasswordChangeIn, request: Request,
    session: AsyncSession = Depends(get_session), user: User = Depends(signed_in_user),
) -> Response:
    """Change the password; every other browser is signed out."""
    try:
        await auth.change_password(
            session, user, payload.current_password, payload.new_password, session_token(request)
        )
    except auth.AuthError as exc:
        raise _bad_request(exc) from exc
    await log_event(session, user.id, "password_changed", request)
    await two_factor.notify(user, "Your Bursa password was changed",
                            "The password of your Bursa account was just changed.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- invites -----------------------------------------------------------------
@router.get("/invites/{token}", response_model=InviteInfoOut)
async def invite_info(token: str, session: AsyncSession = Depends(get_session)) -> InviteInfoOut:
    try:
        invite = await auth.open_invite(session, token)
    except auth.AuthError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return InviteInfoOut(email=invite.email or None, role=invite.role)


@router.post("/invites/{token}/accept", response_model=MeOut, status_code=201)
async def accept_invite(
    token: str, payload: AcceptInviteIn, request: Request, response: Response,
    session: AsyncSession = Depends(get_session),
) -> MeOut:
    """Create the account from an invite and sign it in."""
    try:
        user = await auth.accept_invite(
            session, token, payload.name, payload.password, payload.email
        )
    except auth.AuthError as exc:
        raise _bad_request(exc) from exc
    await log_event(session, user.id, "account_created", request, f"as {user.role}")
    return await sign_in(session, user, request, response)


# --- password reset ----------------------------------------------------------
async def send_reset_email(user: User, link: str) -> bool:
    text = (
        f"Hi {user.name},\n\nUse this link to choose a new Bursa password. It works once "
        f"and expires in {settings.password_reset_hours} hours:\n\n{link}\n\n"
        "If you didn't ask for this, ignore this email; your password stays the same."
    )
    body = (
        f"<p>Hi {html.escape(user.name)},</p><p>Use this link to choose a new Bursa "
        f"password. It works once and expires in {settings.password_reset_hours} hours:</p>"
        f'<p><a href="{html.escape(link)}">Reset password</a></p>'
        "<p>If you didn't ask for this, ignore this email; your password stays the same.</p>"
    )
    return await mail.send_quietly(mail.Email(
        subject="Reset your Bursa password", text=text, html=layout("Reset password", body),
        to=(user.email,),
    ))


@router.post("/password-reset", status_code=status.HTTP_202_ACCEPTED)
async def request_reset(
    payload: ResetRequestIn, request: Request, session: AsyncSession = Depends(get_session)
) -> dict[str, str]:
    """Email a reset link. The answer never reveals whether the email has an account."""
    done = {"detail": "If that email has an account, a reset link is on its way."}
    if not mail.configured():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password reset by email isn't available; ask your admin for a reset link.",
        )
    user = await auth.user_by_email(session, payload.email)
    if user is None or not user.is_active:
        return done
    recent = (await session.execute(
        select(PasswordReset.id).where(
            PasswordReset.user_id == user.id,
            PasswordReset.created_at > utcnow() - _RESET_EMAIL_INTERVAL,
        )
    )).first()
    if recent is None:
        raw = await auth.create_reset(session, user)
        await log_event(session, user.id, "reset_link_created", request, "emailed on request")
        await send_reset_email(user, auth.link(f"/reset/{raw}"))
    return done


@router.get("/password-reset/{token}", status_code=status.HTTP_204_NO_CONTENT)
async def check_reset(token: str, session: AsyncSession = Depends(get_session)) -> Response:
    try:
        await auth.open_reset(session, token)
    except auth.AuthError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/password-reset/{token}", status_code=status.HTTP_204_NO_CONTENT)
async def reset_password(
    token: str, payload: ResetPasswordIn, request: Request,
    session: AsyncSession = Depends(get_session),
) -> Response:
    """Set a new password; signs the account out everywhere (sign in again)."""
    try:
        user = await auth.reset_password(session, token, payload.password)
    except auth.AuthError as exc:
        raise _bad_request(exc) from exc
    await log_event(session, user.id, "password_reset", request)
    await two_factor.notify(user, "Your Bursa password was reset",
                            "The password of your Bursa account was reset with a reset link.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- signed-in devices and activity ------------------------------------------
@router.get("/sessions", response_model=list[SessionOut])
async def list_sessions(
    request: Request,
    session: AsyncSession = Depends(get_session), user: User = Depends(current_user),
) -> list[SessionOut]:
    """Browsers signed in to this account, most recently used first."""
    raw = session_token(request)
    current = auth.hash_token(raw) if raw else None
    rows = await session.execute(
        select(UserSession)
        .where(UserSession.user_id == user.id, UserSession.expires_at > utcnow())
        .order_by(UserSession.last_seen_at.desc())
    )
    return [
        SessionOut(
            id=s.id, device=security_log.describe_device(s.user_agent), ip=s.ip,
            created_at=s.created_at, last_seen_at=s.last_seen_at,
            current=s.token_hash == current,
        )
        for s in rows.scalars()
    ]


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_one_session(
    session_id: str, request: Request,
    session: AsyncSession = Depends(get_session), user: User = Depends(current_user),
) -> Response:
    """Sign out one other browser."""
    row = (await session.execute(
        select(UserSession).where(UserSession.id == session_id,
                                  UserSession.user_id == user.id)
    )).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Already signed out")
    raw = session_token(request)
    if raw and row.token_hash == auth.hash_token(raw):
        raise HTTPException(status_code=400, detail="Use Sign out for this browser")
    device = security_log.describe_device(row.user_agent)
    await session.delete(row)
    await log_event(session, user.id, "session_revoked", request, device)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/sessions/sign-out-others", status_code=status.HTTP_204_NO_CONTENT)
async def sign_out_others(
    request: Request,
    session: AsyncSession = Depends(get_session), user: User = Depends(current_user),
) -> Response:
    """Sign out every browser but this one (e.g. after losing a phone)."""
    count = await auth.revoke_sessions(session, user.id, session_token(request))
    await log_event(
        session, user.id, "other_sessions_revoked", request,
        f"{count} device{'' if count == 1 else 's'}",
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/activity", response_model=list[SecurityEventOut])
async def activity(
    session: AsyncSession = Depends(get_session), user: User = Depends(current_user),
) -> list[SecurityEventOut]:
    """The latest entries of this account's activity log."""
    return await security_log.recent(session, user.id, limit=50)
