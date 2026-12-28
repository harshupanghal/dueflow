"""How a GST number is shown wherever its company is."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class GstNumber(BaseModel):
    number: str
    status: Literal["active", "not-active", "not-found"] | None  # None: never checked
    legalName: str | None  # noqa: N815
    checkedAt: str | None  # noqa: N815
