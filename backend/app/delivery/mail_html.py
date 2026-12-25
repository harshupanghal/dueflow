"""The styled version of the system emails (verify, reset, account exists, invite).

Inline styles and a table, because mail apps ignore most other CSS. The plain-text body is always
sent too. Approved buyer messages are never styled: they leave exactly as the Owner approved them.
"""

from __future__ import annotations

from html import escape

# template: (heading, explanation, button, note)
COPY = {
    "verify": (
        "Confirm your email address",
        "One step left: confirm this address to start using your DueFlow workspace.",
        "Verify email",
        "If you did not sign up for DueFlow, you can ignore this email.",
    ),
    "reset": (
        "Choose a new password",
        "We received a request to reset the password for your DueFlow account.",
        "Reset password",
        "The link works for one hour. If you did not ask for it, your password stays as it is.",
    ),
    "account-exists": (
        "You already have an account",
        "Someone, probably you, asked for a new workspace with this address. Sign in, then choose "
        "\u201cCreate another workspace\u201d in the menu beside your workspace\u2019s name.",
        "Sign in",
        "If it was not you, you can ignore this email. Nothing was created.",
    ),
    "invite": (
        "You are invited to DueFlow",
        "A colleague invited you to their workspace, where invoices are checked against orders "
        "and deliveries before payment is chased.",
        "Join the workspace",
        "If you were not expecting this, you can ignore this email.",
    ),
}

_PAGE = """\
<!doctype html>
<html lang="en"><body style="margin:0;padding:0;background:#F6F8FB;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#F6F8FB;">
<tr><td align="center" style="padding:32px 16px;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"
 style="max-width:520px;background:#FFFFFF;border:1px solid #DEE5F0;border-radius:12px;
 font-family:'IBM Plex Sans','Segoe UI',Arial,sans-serif;color:#152033;">
<tr><td style="background:#0E1B33;color:#FFFFFF;padding:18px 32px;border-radius:12px 12px 0 0;
 font-size:18px;font-weight:600;">DueFlow</td></tr>
<tr><td style="padding:32px;">
<h1 style="margin:0 0 12px;font-size:22px;line-height:1.3;">{heading}</h1>
<p style="margin:0 0 24px;font-size:15px;line-height:1.6;color:#46546C;">{text}</p>
<a href="{link}" style="display:inline-block;background:#1D4ED8;color:#FFFFFF;
 text-decoration:none;font-weight:600;font-size:15px;padding:12px 24px;border-radius:8px;">{button}</a>
<p style="margin:24px 0 4px;font-size:13px;color:#46546C;">Or copy this link into your browser:</p>
<p style="margin:0;font-size:13px;word-break:break-all;"><a href="{link}" style="color:#1D4ED8;">{link}</a></p>
</td></tr>
<tr><td style="padding:16px 32px 24px;border-top:1px solid #DEE5F0;font-size:12px;
 line-height:1.5;color:#46546C;">{note}</td></tr>
</table></td></tr></table></body></html>
"""


def render(template: str, link: str) -> str:
    heading, text, button, note = (escape(part) for part in COPY[template])
    return _PAGE.format(
        heading=heading, text=text, button=button, note=note, link=escape(link, quote=True)
    )
