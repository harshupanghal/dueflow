"""IdentityWorkspace (thin, BR1.1 to BR1.8): sign-up, verification, sign-in, sessions, AI setting.

Each function manages its own transactions because several outcomes (a counted failed sign-in, an
audited refusal) must persist even though the request ends in an error.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from sqlalchemy import delete, select

from app.audit.recorder import record
from app.delivery.mail import MailError, MailProvider
from app.identity import security as sec
from app.platform import rate_limit
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import Database
from app.platform.errors import AppError, forbidden, unauthenticated, validation_failed
from app.platform.logging import log_error
from app.platform.models import AppUser, Session, VerificationToken, Workspace

FIFTEEN_MINUTES = 15 * 60
HOUR = 60 * 60
LOGIN_ACCOUNT_LIMIT = 5  # failed sign-ins per account per 15 minutes
LOGIN_SOURCE_LIMIT = 20
SIGNUP_SOURCE_LIMIT = 5


@dataclass(frozen=True)
class AuthContext:
    ctx: WorkspaceContext
    email: str
    csrf_token: str
    raw_session: str


def _me(user: AppUser, workspace: Workspace, csrf: str | None) -> dict[str, Any]:
    body: dict[str, Any] = {
        "userId": user.user_id,
        "email": user.email,
        "role": user.role,
        "workspaceId": user.workspace_id,
        "aiProcessingEnabled": workspace.ai_processing_enabled,
    }
    if csrf is not None:
        body["csrfToken"] = csrf
    return body


def validate_signup(email: str, password: str, workspace_name: str) -> tuple[str, str]:
    """Return the normalised email and trimmed workspace name, or raise a 422 naming the field."""
    email = sec.normalise_email(email)
    if not sec.is_valid_email(email):
        raise validation_failed("email", "Enter a valid email address.")
    if not sec.PASSWORD_MIN <= len(password) <= sec.PASSWORD_MAX:
        raise validation_failed(
            "password", f"Use {sec.PASSWORD_MIN} to {sec.PASSWORD_MAX} characters."
        )
    name = workspace_name.strip()
    if not 1 <= len(name) <= 120:
        raise validation_failed("workspaceName", "Enter a name of 1 to 120 characters.")
    return email, name


def send_verification_mail(
    mail: MailProvider,
    email: str,
    link: str,
    *,
    waits: tuple[float, ...] = (0.5, 1.0),
    sleep: Any = None,
) -> None:
    """System mail is retried up to 3 times with backoff (C8); a final failure is logged, never raised."""
    import time

    pause = sleep or time.sleep
    for attempt in range(len(waits) + 1):
        try:
            mail.send_system_mail(to=email, template="verify", variables={"link": link})
            return
        except MailError as exc:
            if attempt == len(waits):
                log_error("verification_mail_failed", error_kind=exc.kind)
                return
            pause(waits[attempt])


def signup(
    db: Database,
    mail: MailProvider,
    *,
    app_origin: str,
    email: str,
    password: str,
    workspace_name: str,
    source: str,
    request_id: str,
    now: Clock = utc_now,
    mail_waits: tuple[float, ...] = (0.5, 1.0),
) -> None:
    """BR1.1: answers the same whether or not the address is already used (the caller returns 202)."""
    rate_limit.enforce(db, f"signup:source:{source}", SIGNUP_SOURCE_LIMIT, HOUR, now)
    email, name = validate_signup(email, password, workspace_name)
    password_hash = sec.hash_password(
        password
    )  # always hashed, so timing does not reveal a known address
    token = sec.new_token()
    with db.begin() as session:
        if (
            session.execute(select(AppUser.user_id).where(AppUser.email == email)).first()
            is not None
        ):
            return
        moment = now()
        workspace = Workspace(workspace_id=new_id(), name=name, created_at=moment)
        session.add(workspace)
        session.flush()
        user = AppUser(
            user_id=new_id(),
            workspace_id=workspace.workspace_id,
            email=email,
            role="owner",
            status="unverified",
            sign_in_methods=["password"],
            password_hash=password_hash,
            created_at=moment,
        )
        session.add(user)
        session.flush()
        session.add(
            VerificationToken(
                token_id=new_id(),
                user_id=user.user_id,
                token_hash=sec.sha256_hex(token),
                expires_at=moment + timedelta(hours=sec.VERIFICATION_HOURS),
            )
        )
        ctx = WorkspaceContext(workspace.workspace_id, user.user_id, "owner", request_id)
        record(session, ctx, "sign-up", ref=("user", user.user_id), now=now)
    send_verification_mail(mail, email, f"{app_origin}/verify?token={token}", waits=mail_waits)


def verify_email(db: Database, token: str, *, request_id: str, now: Clock = utc_now) -> None:
    """BR1.3: a token works once, until it expires; every refusal looks the same."""
    refusal = validation_failed("token", "This link is not valid or has expired.")
    with db.begin() as session:
        row = session.execute(
            select(VerificationToken)
            .where(VerificationToken.token_hash == sec.sha256_hex(token))
            .with_for_update()
        ).scalar_one_or_none()
        moment = now()
        if row is None or row.used_at is not None or row.expires_at <= moment:
            raise refusal
        user = session.get(AppUser, row.user_id)
        assert user is not None
        row.used_at = moment
        user.status = "active"
        user.email_verified_at = moment
        ctx = WorkspaceContext(user.workspace_id, user.user_id, user.role, request_id)
        record(session, ctx, "email-verified", ref=("user", user.user_id), now=now)


def _refuse_login(
    db: Database, user: AppUser | None, request_id: str, now: Clock, email: str
) -> AppError:
    rate_limit.hit(db, f"login:account:{sec.sha256_hex(email)}", FIFTEEN_MINUTES, now)
    if user is not None:
        with db.begin() as session:
            ctx = WorkspaceContext(user.workspace_id, user.user_id, user.role, request_id)
            record(
                session,
                ctx,
                "sign-in-refused",
                outcome="refused",
                ref=("user", user.user_id),
                now=now,
            )
    return unauthenticated_credentials()


def unauthenticated_credentials() -> AppError:
    """The one body for an unknown address and a wrong password (BR1.2)."""
    return AppError("unauthenticated", "The email or password is not correct.")


def login(
    db: Database,
    *,
    session_secret: str,
    email: str,
    password: str,
    source: str,
    request_id: str,
    previous_session: str | None = None,
    now: Clock = utc_now,
) -> tuple[dict[str, Any], str]:
    """BR1.2, BR1.4: returns the Me body and the raw session cookie value."""
    email = sec.normalise_email(email)
    rate_limit.enforce(db, f"login:source:{source}", LOGIN_SOURCE_LIMIT, FIFTEEN_MINUTES, now)
    account_key = f"login:account:{sec.sha256_hex(email)}"
    # The sixth failed attempt is refused even when the password is right; unknown addresses count the same.
    if rate_limit.is_blocked(db, account_key, LOGIN_ACCOUNT_LIMIT, FIFTEEN_MINUTES, now):
        raise rate_limit.limited(FIFTEEN_MINUTES)
    with db.begin() as session:
        found = session.execute(select(AppUser).where(AppUser.email == email)).scalar_one_or_none()
    if not sec.verify_password(found.password_hash if found else None, password) or found is None:
        raise _refuse_login(db, found, request_id, now, email)
    if found.status != "active":
        with db.begin() as session:
            ctx = WorkspaceContext(found.workspace_id, found.user_id, found.role, request_id)
            record(
                session,
                ctx,
                "sign-in-refused",
                outcome="refused",
                ref=("user", found.user_id),
                now=now,
            )
        raise AppError(
            "forbidden", "Verify your email address to sign in.", {"reason": "email_not_verified"}
        )

    raw = sec.new_token()
    moment = now()
    with db.begin() as session:
        if previous_session:
            session.execute(
                delete(Session).where(Session.session_id == sec.sha256_hex(previous_session))
            )
        session.execute(
            delete(Session).where(Session.user_id == found.user_id)
        )  # earlier sessions end
        session.add(
            Session(
                session_id=sec.sha256_hex(raw),
                user_id=found.user_id,
                workspace_id=found.workspace_id,
                csrf_token_hash=sec.sha256_hex(sec.csrf_for(session_secret, raw)),
                created_at=moment,
                last_seen_at=moment,
                expires_at=moment + timedelta(hours=sec.SESSION_ABSOLUTE_HOURS),
            )
        )
        workspace = session.get(Workspace, found.workspace_id)
        assert workspace is not None
        ctx = WorkspaceContext(found.workspace_id, found.user_id, found.role, request_id)
        record(session, ctx, "sign-in", ref=("user", found.user_id), now=now)
        return _me(found, workspace, sec.csrf_for(session_secret, raw)), raw


def load_session(
    db: Database, *, session_secret: str, raw: str | None, request_id: str, now: Clock = utc_now
) -> AuthContext:
    """BR1.4: a session is invalid 30 minutes after last use and 12 hours after creation."""
    if not raw:
        raise unauthenticated()
    moment = now()
    with db.begin() as session:
        row = session.get(Session, sec.sha256_hex(raw))
        if row is None:
            raise unauthenticated()
        idle_deadline = row.last_seen_at + timedelta(minutes=sec.SESSION_IDLE_MINUTES)
        if moment >= row.expires_at or moment >= idle_deadline:
            session.delete(row)
            session.commit()
            raise unauthenticated()
        user = session.get(AppUser, row.user_id)
        if user is None or user.status != "active":
            raise unauthenticated()
        if (moment - row.last_seen_at).total_seconds() >= sec.SESSION_TOUCH_SECONDS:
            row.last_seen_at = moment
        ctx = WorkspaceContext(user.workspace_id, user.user_id, user.role, request_id)
        return AuthContext(ctx, user.email, sec.csrf_for(session_secret, raw), raw)


def logout(db: Database, raw: str) -> None:
    with db.begin() as session:
        session.execute(delete(Session).where(Session.session_id == sec.sha256_hex(raw)))


def me(db: Database, auth: AuthContext) -> dict[str, Any]:
    with db.begin() as session:
        user = session.get(AppUser, auth.ctx.user_id)
        workspace = session.get(Workspace, auth.ctx.workspace_id)
        assert user is not None and workspace is not None
        return _me(user, workspace, auth.csrf_token)


def ai_setting(workspace: Workspace) -> dict[str, Any]:
    return {
        "enabled": workspace.ai_processing_enabled,
        "consentNoticeVersion": workspace.ai_consent_notice_version,
        "consentedBy": workspace.ai_consent_user_id,
        "consentedAt": workspace.ai_consent_at.isoformat() if workspace.ai_consent_at else None,
    }


def get_ai_setting(db: Database, ctx: WorkspaceContext) -> dict[str, Any]:
    with db.begin() as session:
        workspace = session.get(Workspace, ctx.workspace_id)
        assert workspace is not None
        return ai_setting(workspace)


def set_ai_processing(
    db: Database,
    ctx: WorkspaceContext,
    *,
    enabled: bool,
    consent_notice_version: str | None,
    now: Clock = utc_now,
) -> dict[str, Any]:
    """BR1.8: Owner only (checked by ``authorize`` before this runs); turning on needs a notice version."""
    if not ctx.is_owner:  # defence in depth: the route has already called authorize()
        raise forbidden()
    version = (consent_notice_version or "").strip()
    if enabled and not 1 <= len(version) <= 40:
        raise validation_failed("consentNoticeVersion", "A consent notice version is required.")
    with db.begin() as session:
        workspace = session.get(Workspace, ctx.workspace_id)
        assert workspace is not None
        if enabled:
            workspace.ai_consent_user_id = ctx.user_id
            workspace.ai_consent_notice_version = version
            workspace.ai_consent_at = now()
        workspace.ai_processing_enabled = enabled
        record(
            session,
            ctx,
            "ai-processing-changed",
            ref=("workspace", workspace.workspace_id),
            now=now,
        )
        return ai_setting(workspace)
