"""Synthetic marker and invented-identifier checks (BR2.1, BR2.2, NFR3.1, NFR3.2). Pure: text in, findings out.

Findings name the kind of problem, never the token found, so a real identifier that slipped into a file
is not copied into a log.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

MARKER = "SYNTHETIC SAMPLE - NOT A REAL DOCUMENT"

_BOUNDARY_BEFORE = r"(?<![A-Za-z0-9])"
_BOUNDARY_AFTER = r"(?![A-Za-z0-9])"
# Reserved forms: state code 00 does not exist; SYNTH is not a real PAN holder type and entity.
RESERVED_GSTIN = re.compile(r"00SYNTH[0-9]{4}[A-Z]1Z[0-9]")
RESERVED_PAN = re.compile(r"SYNTH[0-9]{4}[A-Z]")
_GSTIN_SHAPE = re.compile(
    _BOUNDARY_BEFORE + r"[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]" + _BOUNDARY_AFTER
)
_PAN_SHAPE = re.compile(_BOUNDARY_BEFORE + r"[A-Z]{5}[0-9]{4}[A-Z]" + _BOUNDARY_AFTER)
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+)")
_IFSC_SHAPE = re.compile(_BOUNDARY_BEFORE + r"[A-Z]{4}0[A-Z0-9]{6}" + _BOUNDARY_AFTER)
_LONG_DIGITS = re.compile(r"(?<![0-9])[0-9]{9,}(?![0-9])")
_SYNTHETIC_DOMAINS = ("example.com", "example.org")


def check_marker_pages(pages: Sequence[str]) -> list[str]:
    """Every page of a text PDF carries the marker line (BR2.1)."""
    if not pages:
        return ["document has no pages"]
    return [
        f"page {number} lacks the synthetic marker"
        for number, page in enumerate(pages, 1)
        if MARKER not in page
    ]


def check_marker_first_line(text: str) -> list[str]:
    """A CSV or text file starts with the marker line (BR2.1)."""
    first = text.splitlines()[0].strip() if text.strip() else ""
    return [] if first == MARKER else ["first line is not the synthetic marker"]


def check_marker_metadata(value: str | None) -> list[str]:
    """A scanned PDF or image carries the marker in its metadata (PDF subject, PNG text, JPEG comment)."""
    return [] if value is not None and MARKER in value else ["metadata lacks the synthetic marker"]


def _gstin_pan_findings(text: str) -> list[str]:
    findings: list[str] = []
    if any(RESERVED_GSTIN.fullmatch(m.group()) is None for m in _GSTIN_SHAPE.finditer(text)):
        findings.append("gstin-shaped value outside the reserved synthetic form")
    if any(RESERVED_PAN.fullmatch(m.group()) is None for m in _PAN_SHAPE.finditer(text)):
        findings.append("pan-shaped value outside the reserved synthetic form")
    return findings


def scan_repo_text(text: str) -> list[str]:
    """Repository-wide token scan: GSTIN-shaped and PAN-shaped tokens that are not the reserved forms."""
    return _gstin_pan_findings(text)


def check_identifiers(text: str) -> list[str]:
    """Identifiers in a document come only from reserved or obviously fake forms (BR2.2)."""
    findings = _gstin_pan_findings(text)
    for match in _EMAIL.finditer(text):
        domain = match.group(1).rstrip(".").lower()
        reserved = any(domain == d or domain.endswith("." + d) for d in _SYNTHETIC_DOMAINS)
        if not (reserved or domain.endswith(".example")):
            findings.append("email address outside example.com, example.org and .example")
            break
    if _IFSC_SHAPE.search(text):
        findings.append("ifsc-shaped value")
    if _LONG_DIGITS.search(text):
        findings.append("phone-like or account-like digit run")
    return findings
