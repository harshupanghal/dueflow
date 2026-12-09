"""NFR2.4: pdfreader plus pdfpolicy on small booby-trapped PDFs, one per refusal (written after the reader)."""

import io
from pathlib import Path

import pytest
from pypdf import PdfWriter

from fixture_checks import pdfpolicy, pdfreader

from .pdfbuild import build_pdf

U1_PO = Path(__file__).resolve().parents[3] / "data" / "fixtures" / "u1" / "po.pdf"


def judged(data: bytes) -> list[str]:
    return pdfpolicy.check_pdf(pdfreader.describe_pdf(data))


def test_a_plain_pdf_is_accepted_and_its_text_and_subject_are_read():
    data = U1_PO.read_bytes()
    assert judged(data) == []
    assert any(
        "PURCHASE" in page.upper() or page.strip() for page in pdfreader.read_pdf_pages_text(data)
    )
    assert pdfreader.read_pdf_subject(data) is None


def test_open_action_with_javascript_is_refused():
    data = build_pdf(
        "/OpenAction 5 0 R", extra_objects=("<< /S /JavaScript /JS (app.alert\\(1\\)) >>",)
    )
    findings = judged(data)
    assert "pdf holds /OpenAction" in findings
    assert "pdf has a JavaScript action" in findings


def test_page_additional_actions_are_refused():
    data = build_pdf(
        page_extra="/AA << /O 5 0 R >>", extra_objects=("<< /S /Launch /F (cmd.exe) >>",)
    )
    findings = judged(data)
    assert "pdf holds /AA" in findings
    assert "pdf has a Launch action" in findings


def test_acroform_with_xfa_is_refused():
    findings = judged(build_pdf("/AcroForm << /Fields [] /XFA [] >>"))
    assert "pdf holds /AcroForm" in findings and "pdf holds /XFA" in findings


def test_name_tree_javascript_and_embedded_files_are_refused():
    js = judged(
        build_pdf(
            "/Names << /JavaScript << /Names [(x) 5 0 R] >> >>",
            extra_objects=("<< /S /JavaScript /JS (1) >>",),
        )
    )
    assert "pdf holds /JavaScript" in js
    embedded = judged(build_pdf("/Names << /EmbeddedFiles << /Names [] >> >>"))
    assert embedded == ["pdf holds /EmbeddedFiles"]
    rich = judged(build_pdf("/RichMedia << >>"))
    assert rich == ["pdf holds /RichMedia"]


def test_risky_annotations_are_refused():
    data = build_pdf(
        page_extra="/Annots [5 0 R]",
        extra_objects=("<< /Type /Annot /Subtype /FileAttachment /Rect [0 0 1 1] >>",),
    )
    assert judged(data) == ["pdf has a FileAttachment annotation"]
    harmless = build_pdf(
        page_extra="/Annots [5 0 R]",
        extra_objects=("<< /Type /Annot /Subtype /Text /Rect [0 0 1 1] >>",),
    )
    assert judged(harmless) == []


def test_an_action_chain_is_followed_to_its_last_link_and_a_cycle_ends():
    link = "<< /Type /Annot /Subtype /Link /Rect [0 0 1 1] /A 6 0 R >>"
    chain = (
        "<< /S /Named /N /NextPage /Next 7 0 R >>",
        "<< /S /URI /URI (http://example.invalid) /Next 6 0 R >>",
    )
    data = build_pdf(page_extra="/Annots [5 0 R]", extra_objects=(link, *chain))
    assert judged(data) == [
        "pdf has a URI action"
    ]  # reached through /Next; the cycle back to object 6 terminates


def test_named_actions_other_than_page_navigation_are_refused_and_navigation_is_allowed():
    link = "<< /Type /Annot /Subtype /Link /Rect [0 0 1 1] /A 6 0 R >>"
    printing = build_pdf(
        page_extra="/Annots [5 0 R]", extra_objects=(link, "<< /S /Named /N /Print >>")
    )
    assert judged(printing) == ["pdf has a Named action other than page navigation"]
    paging = build_pdf(
        page_extra="/Annots [5 0 R]", extra_objects=(link, "<< /S /Named /N /NextPage >>")
    )
    assert judged(paging) == []


def test_an_encrypted_pdf_is_refused():
    writer = PdfWriter()
    writer.add_blank_page(100, 100)
    writer.encrypt("secret")
    buffer = io.BytesIO()
    writer.write(buffer)
    findings = judged(buffer.getvalue())
    assert "pdf is encrypted" in findings and "pdf holds /Encrypt" in findings


def test_a_pdf_that_cannot_be_fully_walked_is_refused_never_accepted():
    deep = build_pdf("/Deep " + "[" * 150 + "]" * 150)
    assert judged(deep) == ["pdf could not be fully walked"]
    assert judged(b"definitely not a pdf") == ["pdf could not be fully walked"]
    assert judged(b"") == ["pdf could not be fully walked"]


def test_depth_and_node_limits_end_the_walk(monkeypatch):
    nested = build_pdf("/Deep " + "[" * 30 + "]" * 30)
    monkeypatch.setattr(pdfreader, "MAX_DEPTH", 10)
    assert judged(nested) == ["pdf could not be fully walked"]
    monkeypatch.setattr(pdfreader, "MAX_DEPTH", 100)
    monkeypatch.setattr(pdfreader, "MAX_NODES", 3)
    assert judged(build_pdf()) == ["pdf could not be fully walked"]


def test_unreadable_input_raises_a_plain_read_error_without_content():
    with pytest.raises(pdfreader.ReadError) as caught:
        pdfreader.read_pdf_pages_text(b"CANARY not a pdf")
    assert "CANARY" not in str(caught.value)
    with pytest.raises(pdfreader.ReadError):
        pdfreader.read_pdf_subject(b"nope")


def test_a_pdf_whose_text_layer_fails_raises_a_read_error(monkeypatch):
    class Broken:
        @property
        def pages(self):
            raise ValueError("boom CANARY")

    monkeypatch.setattr(pdfreader, "_open", lambda data: Broken())
    with pytest.raises(pdfreader.ReadError) as caught:
        pdfreader.read_pdf_pages_text(b"")
    assert "CANARY" not in str(caught.value)
