"""NFR2.6: the upload list comes from the index's document list only and never holds ground truth."""

import pytest

from fixture_checks import uploads

GT_HASH = "9" * 64


def entry(**over):
    value = {
        "packId": "pk01-clean-match-en",
        "documents": [
            {"documentId": "po.pdf", "contentHash": "1" * 64},
            {"documentId": "invoice.pdf", "contentHash": "2" * 64},
            {"documentId": "grn.pdf", "contentHash": "3" * 64},
        ],
        "groundTruthHash": GT_HASH,
    }
    value.update(over)
    return value


def test_the_list_is_the_documents_of_the_index_in_order():
    assert uploads.upload_list(entry()) == ["po.pdf", "invoice.pdf", "grn.pdf"]


def test_ground_truth_is_refused_under_any_name_case_or_hash():
    for bad in ("ground-truth.yaml", "GROUND-TRUTH.YAML", "Ground-Truth.yml", "ground-truth.json"):
        docs = [*entry()["documents"], {"documentId": bad, "contentHash": "4" * 64}]
        with pytest.raises(uploads.UploadError):
            uploads.upload_list(entry(documents=docs))
    renamed = [*entry()["documents"], {"documentId": "notes.txt", "contentHash": GT_HASH}]
    with pytest.raises(uploads.UploadError):
        uploads.upload_list(entry(documents=renamed))


def test_a_malformed_entry_is_refused_instead_of_guessed():
    for bad in (
        entry(documents="po.pdf"),
        entry(documents=[]),
        entry(documents=["po.pdf"]),
        entry(documents=[{"documentId": "po.pdf"}]),
        entry(documents=[{"documentId": "../po.pdf", "contentHash": "1" * 64}]),
        entry(documents=[{"documentId": "a/po.pdf", "contentHash": "1" * 64}]),
        entry(documents=[{"documentId": "po.pdf", "contentHash": "xyz"}]),
        entry(documents=[{"documentId": "po.pdf", "contentHash": "1" * 64}] * 2),
        entry(groundTruthHash="xyz"),
        entry(groundTruthHash=None),
    ):
        with pytest.raises(uploads.UploadError):
            uploads.upload_list(bad)


def test_check_upload_list_finds_extra_missing_and_ground_truth_names():
    good = ["po.pdf", "invoice.pdf", "grn.pdf"]
    assert uploads.check_upload_list(entry(), good) == []
    assert uploads.check_upload_list(entry(), [*good, "ground-truth.yaml"]) == [
        "upload list holds a name that is not an indexed document",
        "upload list holds ground truth",
    ]
    assert uploads.check_upload_list(entry(), good[:2]) == [
        "upload list differs from the indexed documents"
    ]
    assert uploads.check_upload_list(entry(documents=[]), good) == [
        "index entry cannot give an upload list"
    ]


def test_error_text_does_not_echo_file_names():
    with pytest.raises(uploads.UploadError) as caught:
        uploads.upload_list(entry(documents=[{"documentId": "CANARY/x", "contentHash": "1" * 64}]))
    assert "CANARY" not in str(caught.value)
