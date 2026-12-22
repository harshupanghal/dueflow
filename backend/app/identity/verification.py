"""A new verification link for an address that signed up but never verified (FR1, BR1.1, BR1.3).

Without it, an account whose first email was lost could never be verified: signing up again with
the same address answers 202 and changes nothing. The answer is the same whether or not the
address exists or is already verified, so it reveals nothing. A new link ends the earlier ones.
"""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select, update

from app.delivery.mail import MailProvider
from app.identity import security as sec
from app.identity import service as identity
from app.platform import rate_limit
from app.platform.context import Clock, new_id, utc_now
from app.platform.db import Database
from app.platform.models import AppUser, VerificationToken

HOUR = 60 * 60
ADDRESS_LIMIT, SOURCE_LIMIT = 3, 20


def resend_verification(
    db: Database,
    mail: MailProvider,
    *,
    app_origin: str,
    email: str,
    source: str,
    now: Clock = utc_now,
    mail_waits: tuple[float, ...] = (0.5, 1.0),
) -> None:
    email = sec.normalise_email(email)
    rate_limit.enforce(db, f"verify-resend:source:{source}", SOURCE_LIMIT, HOUR, now)
    rate_limit.enforce(
        db, f"verify-resend:account:{sec.sha256_hex(email)}", ADDRESS_LIMIT, HOUR, now
    )
    token = sec.new_token()
    with db.begin() as session:
        user = session.execute(select(AppUser).where(AppUser.email == email)).scalar_one_or_none()
        if user is None or user.status != "unverified":
            return
        moment = now()
        session.execute(
            update(VerificationToken)
            .where(VerificationToken.user_id == user.user_id, VerificationToken.used_at.is_(None))
            .values(expires_at=moment)
        )
        session.add(
            VerificationToken(
                token_id=new_id(),
                user_id=user.user_id,
                token_hash=sec.sha256_hex(token),
                expires_at=moment + timedelta(hours=sec.VERIFICATION_HOURS),
            )
        )
    identity.send_verification_mail(
        mail, email, f"{app_origin}/verify?token={token}", waits=mail_waits
    )
