"""The workspace's AI processing setting and its consent record (BR1.8)."""

from __future__ import annotations

from typing import Any

from app.audit.recorder import record
from app.platform.context import Clock, WorkspaceContext, utc_now
from app.platform.db import Database
from app.platform.errors import forbidden, validation_failed
from app.platform.models import Workspace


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
