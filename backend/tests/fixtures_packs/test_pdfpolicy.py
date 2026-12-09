"""NFR2.4: the PDF deny-list over a plain feature description (written before the module)."""

import pytest

from fixture_checks import pdfpolicy


def clean(**over):
    description = {
        "keys": ["Type", "Pages", "Kids", "Font", "Contents", "Info"],
        "annotation_subtypes": [],
        "action_types": [],
        "named_actions": [],
        "encrypted": False,
        "walk_complete": True,
    }
    description.update(over)
    return description


def test_a_plain_pdf_description_is_accepted():
    assert pdfpolicy.check_pdf(clean()) == []
    assert (
        pdfpolicy.check_pdf(clean(annotation_subtypes=["Link", "Text"])) == []
    )  # harmless subtypes
    assert (
        pdfpolicy.check_pdf(clean(action_types=["GoTo"], named_actions=["NextPage", "LastPage"]))
        == []
    )


@pytest.mark.parametrize(
    "key",
    [
        "OpenAction",
        "AA",
        "AcroForm",
        "XFA",
        "JavaScript",
        "JS",
        "EmbeddedFiles",
        "EF",
        "RichMedia",
        "Encrypt",
    ],
)
def test_each_denied_name_is_refused(key):
    assert pdfpolicy.check_pdf(clean(keys=["Type", key])) == [f"pdf holds /{key}"]


@pytest.mark.parametrize("subtype", ["FileAttachment", "RichMedia", "Movie", "Sound", "Screen"])
def test_each_denied_annotation_is_refused(subtype):
    assert pdfpolicy.check_pdf(clean(annotation_subtypes=["Link", subtype])) == [
        f"pdf has a {subtype} annotation"
    ]


@pytest.mark.parametrize(
    "action",
    ["JavaScript", "Launch", "URI", "SubmitForm", "ImportData", "GoToR", "GoToE", "Rendition"],
)
def test_each_denied_action_is_refused(action):
    assert pdfpolicy.check_pdf(clean(action_types=["GoTo", action])) == [
        f"pdf has a {action} action"
    ]


def test_named_actions_other_than_page_navigation_are_refused():
    findings = pdfpolicy.check_pdf(
        clean(action_types=["Named"], named_actions=["NextPage", "Print", "SaveAs"])
    )
    assert findings == ["pdf has a Named action other than page navigation"]
    assert pdfpolicy.check_pdf(clean(action_types=["Named"], named_actions=[])) == []


def test_encrypted_and_not_fully_walked_files_are_refused():
    assert pdfpolicy.check_pdf(clean(encrypted=True)) == ["pdf is encrypted"]
    assert pdfpolicy.check_pdf(clean(walk_complete=False)) == ["pdf could not be fully walked"]


def test_several_refusals_are_all_reported():
    findings = pdfpolicy.check_pdf(
        clean(keys=["OpenAction", "AA"], action_types=["Launch"], encrypted=True)
    )
    assert findings == [
        "pdf holds /OpenAction",
        "pdf holds /AA",
        "pdf has a Launch action",
        "pdf is encrypted",
    ]


def test_an_incomplete_or_malformed_description_fails_closed():
    assert pdfpolicy.check_pdf({}) == ["pdf description is incomplete"]
    broken = clean()
    del broken["walk_complete"]
    assert pdfpolicy.check_pdf(broken) == ["pdf description is incomplete"]
    assert pdfpolicy.check_pdf(clean(keys="OpenAction")) == ["pdf description is incomplete"]
    assert pdfpolicy.check_pdf(clean(encrypted="no")) == ["pdf description is incomplete"]
