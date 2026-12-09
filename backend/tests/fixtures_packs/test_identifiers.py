"""BR2.1, BR2.2, NFR3.1, NFR3.2: marker and reserved identifier patterns (written after the module)."""

from fixture_checks import identifiers as ids

GOOD_GSTIN = "00SYNTH1234A1Z5"
GOOD_PAN = "SYNTH1234A"
REAL_GSTIN_SHAPE = (
    "27ABCDE" + "1234F1Z5"
)  # the shape of a real GSTIN; an invented value, still refused
REAL_PAN_SHAPE = "ABCDE" + "1234F"


def test_marker_must_be_on_every_page_of_a_text_pdf():
    page = f"{ids.MARKER}\nTAX INVOICE"
    assert ids.check_marker_pages([page, page]) == []
    assert ids.check_marker_pages([page, "no marker here"]) == ["page 2 lacks the synthetic marker"]
    assert ids.check_marker_pages([]) == ["document has no pages"]


def test_marker_must_be_the_first_line_of_csv_and_text_files():
    assert ids.check_marker_first_line(f"{ids.MARKER}\nlineRef,qty\n") == []
    assert ids.check_marker_first_line(f"  {ids.MARKER}  \nbody") == []
    assert ids.check_marker_first_line(f"lineRef,qty\n{ids.MARKER}\n") == [
        "first line is not the synthetic marker"
    ]
    assert ids.check_marker_first_line("") == ["first line is not the synthetic marker"]
    assert ids.check_marker_first_line("   \n") == ["first line is not the synthetic marker"]


def test_marker_in_metadata_for_scans_and_images():
    assert ids.check_marker_metadata(ids.MARKER) == []
    assert ids.check_marker_metadata(f"x {ids.MARKER} y") == []
    assert ids.check_marker_metadata("other") == ["metadata lacks the synthetic marker"]
    assert ids.check_marker_metadata(None) == ["metadata lacks the synthetic marker"]


def test_reserved_gstin_and_pan_forms_pass_and_real_shapes_fail():
    assert ids.check_identifiers(f"GSTIN {GOOD_GSTIN} PAN {GOOD_PAN}") == []
    assert ids.check_identifiers(f"GSTIN {REAL_GSTIN_SHAPE}") == [
        "gstin-shaped value outside the reserved synthetic form"
    ]
    assert ids.check_identifiers(f"PAN {REAL_PAN_SHAPE}") == [
        "pan-shaped value outside the reserved synthetic form"
    ]
    # a state code other than 00 with the SYNTH body is not the reserved form either
    assert ids.check_identifiers("27SYNTH" + "1234A1Z5") == [
        "gstin-shaped value outside the reserved synthetic form"
    ]


def test_email_domains_must_be_reserved():
    ok = "a@example.com b@mail.example.org c@buyer.example d@Example.COM."
    assert ids.check_identifiers(ok) == []
    assert ids.check_identifiers("a@gmail.com") == [
        "email address outside example.com, example.org and .example"
    ]
    assert ids.check_identifiers("a@notexample.com") == [
        "email address outside example.com, example.org and .example"
    ]


def test_bank_phone_and_account_shapes_fail():
    assert ids.check_identifiers("IFSC HDFC0001234") == ["ifsc-shaped value"]
    assert ids.check_identifiers("call 9876543210") == ["phone-like or account-like digit run"]
    assert ids.check_identifiers("acct 123456789012") == ["phone-like or account-like digit run"]
    assert ids.check_identifiers("INV-2026-0412 total 17749.03 qty 1000") == []


def test_repo_scan_flags_unreserved_tokens_only_and_never_echoes_them():
    assert ids.scan_repo_text(f"{GOOD_GSTIN} {GOOD_PAN} and ordinary text 12345") == []
    findings = ids.scan_repo_text(f"{REAL_GSTIN_SHAPE} {REAL_PAN_SHAPE}")
    assert findings == [
        "gstin-shaped value outside the reserved synthetic form",
        "pan-shaped value outside the reserved synthetic form",
    ]
    assert not any(REAL_PAN_SHAPE in f for f in findings)
    assert (
        ids.scan_repo_text("a@gmail.com 9876543210") == []
    )  # the repo scan is for GSTIN and PAN shapes only


def test_tokens_inside_longer_words_are_not_identifiers():
    assert ids.scan_repo_text("xABCDE" + "1234Fx") == []
    assert ids.scan_repo_text("abcde1234f lower case") == []
