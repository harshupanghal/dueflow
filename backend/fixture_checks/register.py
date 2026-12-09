"""The permission register for redacted real documents (BR5.3, NFR3.2, NFR13.1, NFR13.2). Pure.

``data/fixtures/permissions.md`` holds one markdown table with fixed columns and nothing else but an
optional heading. Any other text, any extra column, any unknown value fails (fail closed), and findings
never repeat what a cell contained.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from fixture_checks.dates import DateError, parse_date

COLUMNS = ("label", "content hash", "permission date", "state", "deletion date", "deletion reason")
REASONS = ("permission-withdrawn", "retention-ended", "redaction-defect", "project-ended")
STATES = ("active", "deleted")
WARN_DAYS = 30
_LABEL = re.compile(r"real-[0-9]{3}")
_SHA256 = re.compile(r"[0-9a-f]{64}")
_SEPARATOR_CELL = re.compile(r"-{3,}")


@dataclass(frozen=True)
class Row:
    label: str
    content_hash: str
    permission_date: str
    state: str
    deletion_date: str
    deletion_reason: str


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip()[1:-1].split("|")]


def parse_register(text: str) -> tuple[list[Row], list[str]]:
    """Read the register text into rows and a list of structural problems."""
    problems: list[str] = []
    table_lines: list[str] = []
    runs = 0
    in_run = False
    for number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if stripped.startswith("|") and stripped.endswith("|") and len(stripped) > 1:
            if not in_run:
                runs += 1
                in_run = True
            table_lines.append(stripped)
            continue
        in_run = False
        if stripped and not stripped.startswith("#"):
            problems.append(f"register has text outside the table (line {number})")
    if runs == 0:
        return [], [*problems, "register has no table"]
    if runs > 1:
        return [], [*problems, "register has more than one table"]
    if tuple(_cells(table_lines[0])) != COLUMNS:
        return [], [*problems, "register columns differ from the fixed columns"]
    if len(table_lines) < 2 or not all(
        _SEPARATOR_CELL.fullmatch(c) for c in _cells(table_lines[1])
    ):
        return [], [*problems, "register table has no separator row"]
    rows: list[Row] = []
    for number, line in enumerate(table_lines[2:], start=1):
        cells = _cells(line)
        if len(cells) != len(COLUMNS):
            problems.append(f"row {number}: wrong number of columns")
            continue
        rows.append(Row(*cells))
    return rows, problems


def _iso(text: str) -> bool:
    try:
        parse_date(text)
    except DateError:
        return False
    return True


def check_rows(rows: Sequence[Row]) -> list[str]:
    """Value rules and state rules of every row (BR5.3, NFR13.2)."""
    findings: list[str] = []
    seen: set[str] = set()
    for number, row in enumerate(rows, start=1):
        where = f"row {number}: "
        if _LABEL.fullmatch(row.label) is None:
            findings.append(f"{where}label is not real-NNN")
        elif row.label in seen:
            findings.append(f"{where}duplicate label")
        seen.add(row.label)
        if _SHA256.fullmatch(row.content_hash) is None:
            findings.append(f"{where}content hash is not a lower-case SHA-256")
        if not _iso(row.permission_date):
            findings.append(f"{where}permission date is not a real ISO date")
        if row.state not in STATES:
            findings.append(f"{where}state is not active or deleted")
        elif row.state == "active":
            if row.deletion_date or row.deletion_reason:
                findings.append(f"{where}active row has deletion fields")
        else:
            if not row.deletion_date:
                findings.append(f"{where}deleted row has no deletion date")
            elif not _iso(row.deletion_date):
                findings.append(f"{where}deletion date is not a real ISO date")
            if not row.deletion_reason:
                findings.append(f"{where}deleted row has no deletion reason")
            elif row.deletion_reason not in REASONS:
                findings.append(f"{where}deletion reason is not one of the four")
    return findings


def check_register_text(text: str) -> list[str]:
    rows, problems = parse_register(text)
    return problems + check_rows(rows)


def _retention_date(permission_date: str) -> date:
    start = parse_date(permission_date)
    try:
        return start.replace(year=start.year + 1)
    except ValueError:  # 29 February
        return date(start.year + 1, 2, 28)


def rows_past_retention(rows: Sequence[Row], today: date) -> list[str]:
    """Labels of active rows whose permission date plus 12 months is before ``today`` (NFR13.1)."""
    return [
        r.label for r in rows if r.state == "active" and _retention_date(r.permission_date) < today
    ]


def rows_near_retention(
    rows: Sequence[Row], today: date, within_days: int = WARN_DAYS
) -> list[str]:
    """Labels of active rows whose 12-month date is not past and falls within ``within_days``."""
    limit = today + timedelta(days=within_days)
    return [
        r.label
        for r in rows
        if r.state == "active" and today <= _retention_date(r.permission_date) <= limit
    ]


def register_change_ok(old: Sequence[Row], new: Sequence[Row]) -> list[str]:
    """No label removed or reused, a deleted row unchanged, nothing back from deleted to active (NFR13.2)."""
    findings: list[str] = []
    by_label = {r.label: r for r in new}
    for before in old:
        after = by_label.get(before.label)
        if after is None:
            findings.append(f"label {before.label} was removed")
        elif before.state == "deleted":
            if after.state == "active":
                findings.append(f"label {before.label} went from deleted to active")
            elif after != before:
                findings.append(f"label {before.label} is deleted and must not change")
        elif (after.content_hash, after.permission_date) != (
            before.content_hash,
            before.permission_date,
        ):
            findings.append(f"label {before.label} was reused with different content")
    return findings
