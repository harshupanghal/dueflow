"""BR3.1 to BR3.5: ground-truth shape, completeness, cited pages, rule names, abstention."""

import copy

import pytest

from fixture_checks import groundtruth

DOCS = {"po.pdf": 1, "invoice.pdf": 2}


def good(scenario="quantity-mismatch"):
    return {
        "packId": "pk02-quantity-mismatch-en",
        "language": "english",
        "scenario": scenario,
        "values": [
            {
                "fieldKey": "po.line.L1.quantity",
                "expected": "100",
                "documentId": "po.pdf",
                "page": 1,
            },
            {
                "fieldKey": "invoice.invoiceTotal",
                "expected": "14809.00",
                "documentId": "invoice.pdf",
                "page": 2,
            },
        ],
        "expectedExceptions": [
            {
                "ruleId": "PO_INVOICE_QUANTITY",
                "outcome": "fail",
                "lineRef": "L1",
                "citedSources": [
                    {"documentId": "po.pdf", "page": 1},
                    {"documentId": "invoice.pdf", "page": 1},
                ],
            }
        ],
        "abstentionExpected": ["receipt.grnNumber"],
        "writtenBy": "person",
    }


def check(gt, **over):
    args = {
        "pack_id": "pk02-quantity-mismatch-en",
        "language": "english",
        "scenario": "quantity-mismatch",
        "documents": DOCS,
    }
    args.update(over)
    return groundtruth.check_ground_truth(gt, **args)


def test_a_correct_ground_truth_has_no_findings():
    assert check(good()) == []


def test_clean_match_lists_no_exceptions_and_others_list_at_least_one():
    clean = good("clean-match")
    clean["expectedExceptions"] = []
    assert check(clean, scenario="clean-match") == []
    assert check(good("clean-match"), scenario="clean-match") == [
        "clean-match pack lists exceptions"
    ]
    empty = good()
    empty["expectedExceptions"] = []
    assert check(empty) == ["pack without exceptions is not a clean-match pack"]


def test_shape_unknown_missing_and_wrong_types_fail():
    gt = good()
    gt["extra"] = 1
    del gt["abstentionExpected"]
    gt["writtenBy"] = "model"
    findings = check(gt)
    assert "unknown key: extra" in findings
    assert "missing key: abstentionExpected" in findings
    assert "writtenBy must be person" in findings
    assert check("not a mapping") == ["ground truth is not a mapping"]
    bad = good()
    bad["values"] = "x"
    bad["expectedExceptions"] = {}
    bad["abstentionExpected"] = "x"
    assert {
        "values is not a list",
        "expectedExceptions is not a list",
        "abstentionExpected is not a list",
    } <= set(check(bad))


def test_identity_must_equal_the_index_row():
    gt = good()
    assert "packId differs from the folder" in check(gt, pack_id="pk03-other")
    assert "language differs from the index" in check(gt, language="hindi")
    assert "scenario differs from the index" in check(gt, scenario="clean-match")


def test_value_entries_are_validated_and_cited_pages_must_exist():
    gt = good()
    gt["values"] = [
        {"fieldKey": "bad key", "expected": "1", "documentId": "po.pdf", "page": 1},
        {"fieldKey": "po.line.L1.quantity", "expected": 100, "documentId": "po.pdf", "page": 1},
        {"fieldKey": "po.poDate", "expected": "2026-03-01", "documentId": "nope.pdf", "page": 1},
        {
            "fieldKey": "invoice.invoiceTotal",
            "expected": "1",
            "documentId": "invoice.pdf",
            "page": 3,
        },
        {
            "fieldKey": "invoice.invoiceTotal",
            "expected": "1",
            "documentId": "invoice.pdf",
            "page": 2,
        },
        {"fieldKey": "invoice.notAName", "expected": "1", "documentId": "invoice.pdf", "page": 1},
        {
            "fieldKey": "delivery.line.L1.deliveredQuantity",
            "expected": "1",
            "documentId": "po.pdf",
            "page": 0,
        },
        "not a mapping",
        {"fieldKey": "po.poDate"},
        {"expected": "x", "documentId": "po.pdf", "page": 1},
    ]
    findings = check(gt)
    assert "value 1: fieldKey is malformed" in findings
    assert "value 2: expected is not text" in findings
    assert "value 3: document not in the pack" in findings
    assert "value 4: cited page does not exist" in findings
    assert "value 5: duplicate fieldKey" in findings
    assert "value 6: field name is not in the extraction schema" in findings
    assert "value 7: cited page does not exist" in findings
    assert "value 8: not a mapping" in findings
    assert "value 9: missing key: documentId" in findings
    assert "value 10: missing key: fieldKey" in findings


def test_exceptions_need_known_rule_outcome_and_existing_sources():
    gt = good()
    gt["expectedExceptions"] = [
        {"ruleId": "MADE_UP", "outcome": "pass", "citedSources": []},
        {
            "ruleId": "PO_INVOICE_QUANTITY",
            "outcome": "fail",
            "citedSources": [{"documentId": "x.pdf", "page": 1}],
        },
        {
            "ruleId": "PO_INVOICE_QUANTITY",
            "outcome": "review",
            "citedSources": [{"documentId": "po.pdf", "page": 9}],
        },
        {"ruleId": "PO_INVOICE_QUANTITY", "outcome": "fail", "lineRef": 5, "citedSources": "x"},
        {
            "ruleId": "PO_INVOICE_QUANTITY",
            "outcome": "fail",
            "unknown": 1,
            "citedSources": ["x", {"documentId": "po.pdf"}],
        },
        "x",
        {"ruleId": "PO_INVOICE_QUANTITY", "outcome": "fail"},
        {"ruleId": ["x"], "outcome": ["y"]},
    ]
    findings = check(gt)
    assert "exception 7: missing key: citedSources" in findings
    assert "exception 8: rule name is not in the rule set" in findings
    assert "exception 1: rule name is not in the rule set" in findings
    assert "exception 1: outcome is not fail, review or cannot-determine" in findings
    assert "exception 1: no cited source" in findings
    assert "exception 2: cited document not in the pack" in findings
    assert "exception 3: cited page does not exist" in findings
    assert "exception 4: lineRef is not text" in findings
    assert "exception 4: citedSources is not a list" in findings
    assert "exception 5: unknown key: unknown" in findings
    assert "exception 5: cited source 1 is not a mapping" in findings
    assert "exception 5: cited source 2: missing key: page" in findings
    assert "exception 6: not a mapping" in findings


def test_a_field_is_never_both_a_value_and_an_abstention():
    gt = good()
    gt["abstentionExpected"] = ["po.line.L1.quantity", "bad key", 7]
    findings = check(gt)
    assert "abstention 1: also a value" in findings
    assert "abstention 2: fieldKey is malformed" in findings
    assert "abstention 3: not text" in findings


def test_completeness_every_printed_field_is_a_value_or_an_abstention():
    gt = good()
    printed = ["po.line.L1.quantity", "invoice.invoiceTotal", "receipt.grnNumber"]
    assert groundtruth.check_completeness(printed, gt) == []
    findings = groundtruth.check_completeness(printed + ["invoice.invoiceNumber"], gt)
    assert findings == ["printed field has no value or abstention: invoice.invoiceNumber"]
    extra = groundtruth.check_completeness(["po.line.L1.quantity"], gt)
    assert extra == ["value for a field no document prints: invoice.invoiceTotal"]


def test_findings_never_echo_text_taken_from_a_document():
    gt = good()
    gt["values"][0]["expected"] = "CANARY-secret"
    gt["values"][1]["fieldKey"] = "CANARY secret"
    gt["expectedExceptions"][0]["ruleId"] = "CANARY"
    gt["abstentionExpected"] = ["CANARY"]
    assert not any("CANARY" in f for f in check(gt))
    assert not any(
        "CANARY" in f for f in groundtruth.check_completeness(["CANARY"], copy.deepcopy(gt))
    )


@pytest.mark.parametrize("rule", sorted(groundtruth.RULE_NAMES))
def test_every_provisional_rule_name_is_accepted(rule):
    gt = good()
    gt["expectedExceptions"][0]["ruleId"] = rule
    assert check(gt) == []
