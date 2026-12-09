"""Typed application errors mapped to the contract error envelope (BR, C1 Error schema)."""

from __future__ import annotations

from typing import Any

ERROR_CODES = (
    "validation_failed",
    "unauthenticated",
    "forbidden",
    "not_found",
    "conflict",
    "version_conflict",
    "transition_refused",
    "checks_blocked",
    "approval_blocked",
    "rate_limited",
    "payload_too_large",
    "unsupported_type",
    "server_error",
)

STATUS_BY_CODE = {
    "validation_failed": 422,
    "unauthenticated": 401,
    "forbidden": 403,
    "not_found": 404,
    "conflict": 409,
    "version_conflict": 409,
    "transition_refused": 409,
    "checks_blocked": 409,
    "approval_blocked": 409,
    "rate_limited": 429,
    "payload_too_large": 413,
    "unsupported_type": 415,
    "server_error": 500,
}


class AppError(Exception):
    """An error with a contract code, a plain message and optional details (no document text)."""

    def __init__(
        self,
        code: str,
        message: str,
        details: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details
        self.headers = headers or {}

    @property
    def status(self) -> int:
        return STATUS_BY_CODE[self.code]


def validation_failed(field: str, message: str = "The value is not valid.") -> AppError:
    return AppError("validation_failed", message, {"fields": [field]})


def not_found(what: str = "The record") -> AppError:
    return AppError("not_found", f"{what} was not found.")


def forbidden(reason: str | None = None) -> AppError:
    details = {"reason": reason} if reason else None
    return AppError("forbidden", "You are not allowed to do this.", details)


def unauthenticated() -> AppError:
    return AppError("unauthenticated", "Sign in to continue.")


def conflict(
    reason: str, message: str = "The request conflicts with the current state."
) -> AppError:
    return AppError("conflict", message, {"reason": reason})


def transition_refused(reason: str, state: str | None = None) -> AppError:
    details: dict[str, Any] = {"reason": reason}
    if state is not None:
        details["state"] = state
    return AppError(
        "transition_refused", "That is not allowed in the case's current state.", details
    )


def version_conflict(current_version: int, current_value: dict[str, Any] | None = None) -> AppError:
    details: dict[str, Any] = {"currentVersion": current_version}
    if current_value is not None:
        details["currentValue"] = current_value
    return AppError("version_conflict", "A newer version exists.", details)


def approval_blocked(reasons: list[str]) -> AppError:
    return AppError("approval_blocked", "The approval cannot go ahead.", {"reasons": reasons})


def checks_blocked(unconfirmed_fields: list[str], unmatched_lines: list[str]) -> AppError:
    return AppError(
        "checks_blocked",
        "Checks cannot run until every quantity is confirmed and every line is matched.",
        {"unconfirmedFields": unconfirmed_fields, "unmatchedLines": unmatched_lines},
    )
