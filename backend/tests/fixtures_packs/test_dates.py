"""BR2.4: dates in a pack are real calendar dates and in the order the scenario needs."""

from datetime import date

import pytest

from fixture_checks import dates

GOOD = {
    "poDate": "2026-03-01",
    "poValidTill": "2026-06-30",
    "invoiceDate": "2026-04-12",
    "deliveryDate": "2026-04-10",
}


def test_parse_date_accepts_iso_calendar_dates_only():
    assert dates.parse_date("2026-02-28") == date(2026, 2, 28)
    assert dates.parse_date("2028-02-29") == date(2028, 2, 29)  # leap day


@pytest.mark.parametrize(
    "bad", ["2026-02-29", "2026-13-01", "20260412", "12/04/2026", "2026-4-12", "", "२०२६-04-12"]
)
def test_parse_date_rejects_everything_else(bad):
    with pytest.raises(dates.DateError):
        dates.parse_date(bad)


def test_a_consistent_pack_has_no_findings():
    assert dates.check_pack_dates(GOOD) == []


def test_each_order_rule_fires_on_its_own():
    assert dates.check_pack_dates({**GOOD, "poValidTill": "2026-02-01"}) == [
        "po date is after its valid-till date",
        "invoice date is after the PO valid-till date",
    ]
    early = {**GOOD, "invoiceDate": "2026-02-01", "deliveryDate": "2026-01-15"}
    assert dates.check_pack_dates(early) == ["invoice date is before the PO date"]
    assert dates.check_pack_dates({**GOOD, "deliveryDate": "2026-05-01"}) == [
        "delivery date is after the invoice date"
    ]


def test_the_named_defect_of_pk05_is_allowed_but_nothing_else():
    expired = {
        **GOOD,
        "poValidTill": "2026-03-31",
        "invoiceDate": "2026-04-12",
        "deliveryDate": "2026-04-10",
    }
    assert dates.check_pack_dates(expired) == ["invoice date is after the PO valid-till date"]
    assert (
        dates.check_pack_dates(expired, allowed_defects=frozenset({dates.INVOICE_AFTER_VALIDITY}))
        == []
    )
    still_bad = {**expired, "deliveryDate": "2026-05-01"}
    assert dates.check_pack_dates(
        still_bad, allowed_defects=frozenset({dates.INVOICE_AFTER_VALIDITY})
    ) == ["delivery date is after the invoice date"]


def test_missing_and_invalid_dates_are_findings_and_never_echoed():
    findings = dates.check_pack_dates({"poDate": "CANARY-text", "invoiceDate": "2026-04-12"})
    assert "poDate is not a real calendar date" in findings
    assert "poValidTill missing" in findings
    assert "deliveryDate missing" in findings
    assert not any("CANARY" in f for f in findings)


def test_optional_dates_may_be_absent_when_the_pack_has_no_such_document():
    no_delivery = {k: v for k, v in GOOD.items() if k != "deliveryDate"}
    assert dates.check_pack_dates(no_delivery, optional=frozenset({"deliveryDate"})) == []
    bad = {**no_delivery, "deliveryDate": "nonsense"}
    assert dates.check_pack_dates(bad, optional=frozenset({"deliveryDate"})) == [
        "deliveryDate is not a real calendar date"
    ]
