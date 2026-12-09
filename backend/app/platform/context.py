"""Workspace context (C3), clock and id helpers."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

Clock = Callable[[], datetime]


def utc_now() -> datetime:
    return datetime.now(UTC)


def new_id() -> str:
    return str(uuid.uuid4())


@dataclass(frozen=True)
class WorkspaceContext:
    """Built once per request from the session (never from body, query or path). ``user_id`` is
    ``None`` for system work such as a job step, which builds its own context for one workspace."""

    workspace_id: str
    user_id: str | None
    role: str
    request_id: str

    @property
    def is_owner(self) -> bool:
        return self.role == "owner"


def system_context(workspace_id: str, request_id: str = "system") -> WorkspaceContext:
    return WorkspaceContext(
        workspace_id=workspace_id, user_id=None, role="system", request_id=request_id
    )
