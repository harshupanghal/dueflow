"""Structured JSON logging with an allow-list of fields (NFR12.1, NFR3.1).

Deny by default: a field not in ``ALLOWED_FIELDS`` is dropped, so "no document text in logs" is a
property of the logger. Request and response bodies, headers, extracted text and message text are
never passed in, and the allow-list has no field that could hold them.
"""

from __future__ import annotations

import logging
import sys
from collections.abc import MutableMapping
from typing import Any, TextIO

import structlog

ALLOWED_FIELDS = frozenset(
    {
        "event",
        "ts",
        "level",
        "request_id",
        "workspace_id",
        "user_id",
        "job_id",
        "case_id",
        "route",
        "method",
        "status",
        "duration_ms",
        "error_kind",
        "count",
        "running_jobs",
        "calls",
        "tokens",
        "estimated_cost",
        "worker_id",
        "provider",
        # Mail diagnostics (delivery.mail.failure_fields and the provider selection at startup):
        # fixed words, numeric codes and host names only, never an address or message text.
        "mail_reason",
        "smtp_code",
        "provider_status",
        "provider_error",
        "exception_type",
        "attempt",
        "attempts",
        "smtp_host",
        "smtp_port",
        "from_domain",
    }
)


def _allow_list(
    _logger: Any, _method: str, event_dict: MutableMapping[str, Any]
) -> MutableMapping[str, Any]:
    return {k: v for k, v in event_dict.items() if k in ALLOWED_FIELDS}


def configure_logging(stream: TextIO | None = None) -> None:
    structlog.configure(
        processors=[
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True, key="ts"),
            _allow_list,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        logger_factory=structlog.PrintLoggerFactory(file=stream or sys.stdout),
        cache_logger_on_first_use=False,
    )


def log_event(event: str, **fields: Any) -> None:
    """Log one line. Unlisted field names are dropped silently by the allow-list processor."""
    structlog.get_logger().info(event, **fields)


def log_error(event: str, **fields: Any) -> None:
    structlog.get_logger().error(event, **fields)
