"""BR5.3, NFR3.2, NFR13.1, NFR13.2: the permission register (written before the module)."""

from datetime import date

from fixture_checks import register

H1 = "1" * 64
H2 = "2" * 64
HEADER = (
    "| label | content hash | permission date | state | deletion date | deletion reason |\n"
    "|---|---|---|---|---|---|\n"
)


def table(*rows):
    return "# Real-document permission register\n\n" + HEADER + "".join(rows)


def row(label="real-001", digest=H1, permitted="2026-01-15", state="active", deleted="", reason=""):
    return f"| {label} | {digest} | {permitted} | {state} | {deleted} | {reason} |\n"


def parsed(*rows):
    found, problems = register.parse_register(table(*rows))
    assert problems == []
    return found


def test_the_empty_register_with_its_fixed_columns_is_valid():
    assert register.check_register_text(table()) == []
    assert register.parse_register(table()) == ([], [])


def test_valid_active_and_deleted_rows_parse_and_pass():
    text = table(
        row(), row("real-002", H2, "2026-02-01", "deleted", "2026-03-01", "permission-withdrawn")
    )
    assert register.check_register_text(text) == []
    first, second = parsed(
        row(), row("real-002", H2, "2026-02-01", "deleted", "2026-03-01", "redaction-defect")
    )
    assert (first.label, first.state, first.deletion_reason) == ("real-001", "active", "")
    assert (second.deletion_date, second.deletion_reason) == ("2026-03-01", "redaction-defect")


def test_a_title_is_optional():
    assert register.check_register_text(HEADER) == []


def test_shape_is_strict_columns_lines_and_extra_text():
    wrong_columns = table().replace("deletion reason", "partner name")
    assert "register columns differ from the fixed columns" in register.check_register_text(
        wrong_columns
    )
    extra_column = table(row().replace(" |\n", " | extra |\n"))
    assert "row 1: wrong number of columns" in register.check_register_text(extra_column)
    prose = table(row()) + "\nSome prose naming a partner\n"
    assert "register has text outside the table (line 7)" in register.check_register_text(prose)
    assert "register has no table" in register.check_register_text("# only a title\n")
    assert "register has more than one table" in register.check_register_text(
        table() + "\n" + HEADER
    )
    bad_separator = table().replace("|---|---|---|---|---|---|", "|a|b|c|d|e|f|")
    assert "register table has no separator row" in register.check_register_text(bad_separator)
    assert "register has no table" in register.check_register_text("")


def test_row_values_are_checked_and_never_echoed():
    findings = register.check_register_text(table(row("Acme Corp", "xyz", "15/01/2026", "maybe")))
    assert "row 1: label is not real-NNN" in findings
    assert "row 1: content hash is not a lower-case SHA-256" in findings
    assert "row 1: permission date is not a real ISO date" in findings
    assert "row 1: state is not active or deleted" in findings
    assert not any("Acme" in f for f in findings)
    assert "row 2: duplicate label" in register.check_register_text(table(row(), row()))


def test_state_rules_active_has_no_deletion_fields_and_deleted_has_both():
    active = register.check_register_text(table(row(deleted="2026-03-01", reason="project-ended")))
    assert active == ["row 1: active row has deletion fields"]
    deleted = register.check_register_text(table(row(state="deleted")))
    assert deleted == [
        "row 1: deleted row has no deletion date",
        "row 1: deleted row has no deletion reason",
    ]
    bad = register.check_register_text(
        table(row(state="deleted", deleted="soon", reason="because"))
    )
    assert bad == [
        "row 1: deletion date is not a real ISO date",
        "row 1: deletion reason is not one of the four",
    ]
    assert register.REASONS == (
        "permission-withdrawn",
        "retention-ended",
        "redaction-defect",
        "project-ended",
    )


def test_rows_past_retention_use_the_clock_parameter_and_twelve_months():
    rows = parsed(
        row("real-001", H1, "2026-01-15"), row("real-002", H2, "2026-06-30", state="active")
    )
    assert (
        register.rows_past_retention(rows, date(2027, 1, 15)) == []
    )  # the 12-month date itself is not past
    assert register.rows_past_retention(rows, date(2027, 1, 16)) == ["real-001"]
    assert register.rows_past_retention(rows, date(2028, 1, 1)) == ["real-001", "real-002"]
    gone = parsed(row(state="deleted", deleted="2026-02-01", reason="retention-ended"))
    assert (
        register.rows_past_retention(gone, date(2030, 1, 1)) == []
    )  # deleted rows are never overdue
    leap = parsed(row(permitted="2028-02-29"))
    assert register.rows_past_retention(leap, date(2029, 2, 28)) == []
    assert register.rows_past_retention(leap, date(2029, 3, 1)) == ["real-001"]


def test_rows_near_retention_warn_within_thirty_days():
    rows = parsed(row(permitted="2026-01-15"))
    assert register.rows_near_retention(rows, date(2026, 12, 16)) == ["real-001"]
    assert register.rows_near_retention(rows, date(2026, 12, 15)) == []
    assert register.rows_near_retention(rows, date(2027, 1, 16)) == []  # already past: not "near"


def test_change_rule_between_two_versions():
    old = parsed(row(), row("real-002", H2, "2026-02-01"))
    assert register.register_change_ok(old, old) == []
    appended = parsed(
        row(), row("real-002", H2, "2026-02-01"), row("real-003", "3" * 64, "2026-03-01")
    )
    assert register.register_change_ok(old, appended) == []
    removed = parsed(row())
    assert register.register_change_ok(old, removed) == ["label real-002 was removed"]
    reused = parsed(row(digest="9" * 64), row("real-002", H2, "2026-02-01"))
    assert register.register_change_ok(old, reused) == [
        "label real-001 was reused with different content"
    ]
    deleted = parsed(
        row(state="deleted", deleted="2026-03-01", reason="project-ended"),
        row("real-002", H2, "2026-02-01"),
    )
    assert register.register_change_ok(old, deleted) == []
    revived = register.register_change_ok(deleted, old)
    assert "label real-001 went from deleted to active" in revived
    assert register.register_change_ok(deleted, deleted) == []  # a deleted row that stays as it is
    edited = parsed(
        row(state="deleted", deleted="2026-04-01", reason="retention-ended"),
        row("real-002", H2, "2026-02-01"),
    )
    assert register.register_change_ok(deleted, edited) == [
        "label real-001 is deleted and must not change"
    ]
