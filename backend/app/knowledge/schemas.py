"""Typed requests and responses of the company-knowledge routes (contract field names)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Kind = Literal["policy", "procedure", "other"]
Audience = Literal["everyone", "owners"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SearchBody(StrictModel):
    question: str = Field(max_length=200)


class LibraryDocument(BaseModel):
    documentId: str  # noqa: N815
    title: str
    kind: Kind
    audience: Audience
    fileName: str  # noqa: N815
    pageCount: int  # noqa: N815
    unreadPages: list[int]  # noqa: N815 - pages without readable text, so never found
    state: Literal["waiting", "approved", "replaced"]
    addedOn: str  # noqa: N815
    addedBy: str | None  # noqa: N815
    approvedOn: str | None  # noqa: N815
    approvedBy: str | None  # noqa: N815
    replacesCurrent: bool  # noqa: N815 - approving it takes the place of one of the same title


class LibraryView(BaseModel):
    documents: list[LibraryDocument]
    allowedActions: list[Literal["add", "approve", "remove"]]  # noqa: N815
    audiences: list[Audience]  # those this person may choose


class QuotePart(BaseModel):
    text: str
    found: bool  # a word that was asked for


class PassageFound(BaseModel):
    documentId: str  # noqa: N815
    title: str
    kind: Kind
    page: int
    pageCount: int  # noqa: N815
    approvedOn: str  # noqa: N815
    quote: list[QuotePart]


class ResolutionFound(BaseModel):
    caseId: str  # noqa: N815
    caseNumber: str  # noqa: N815
    buyerName: str  # noqa: N815
    invoiceNumber: str | None  # noqa: N815
    issue: list[QuotePart]
    outcome: Literal["buyer-accepted", "invoice-corrected", "not-an-issue"]
    note: list[QuotePart]
    resolvedOn: str  # noqa: N815


class Searched(BaseModel):
    documents: int  # approved ones this person may see
    unreadPages: int  # noqa: N815
    resolutions: int


class SearchView(BaseModel):
    documents: list[PassageFound]
    resolutions: list[ResolutionFound]
    notFound: list[str]  # noqa: N815 - words asked for that no source holds
    searched: Searched
