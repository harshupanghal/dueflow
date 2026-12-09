# U14 Fixtures: Functional Specification

## Scope of U14

U14 delivers the golden set: 10 invented invoice packs with person-written ground truth, an index of the packs, the checks that keep them honest, and the written rules for adding redacted real documents. It is a `spec` Unit (files in the repository, no running service). Its only consumer is U15, the evaluation harness; it depends on no other Unit.

In U14: the 10 packs of the catalogue below, `ground-truth.yaml` for each, `data/fixtures/packs/INDEX.yaml`, a generator and a pack-check test (so the documents are reproducible and the rules BR1 to BR4 are enforced in CI), `data/fixtures/permissions.md` (empty register), and `docs/quality/real-documents-procedure.md`.

Out of U14: the evaluation harness and its reports (U15, FR14.3), running extraction or checks on the packs, any real document, the choice of the private storage product (Infrastructure Design or the central controller). The skeleton files in `data/fixtures/u1/` are untouched ([Q1]).

Choices made by the person: location `data/fixtures/packs/<pack-id>/` [Q1]; 10 packs [Q2]; the assistant drafts and a named person signs off [Q3]; real documents in separate private storage with the eight listed requirements [Q4].

## Folder layout

```
data/fixtures/
  u1/                         existing skeleton files, unchanged
  packs/
    INDEX.yaml                the list of packs and their review state
    pk01-clean-match-en/
      po.pdf  invoice.pdf  delivery-challan.pdf  grn.pdf
      ground-truth.yaml
    ...                       one folder per pack
  permissions.md              register of real documents (label, hash, permission date)
docs/quality/real-documents-procedure.md
```

## Field keys and rule names used in ground truth

Field keys follow U1: `<role>.<name>` for header fields and `<role>.line.<lineRef>.<name>` for line fields. `role` is `po`, `invoice`, `delivery` or `receipt`; names are those of C9 (for example `invoice.invoiceTotal`, `po.line.L2.quantity`, `receipt.line.L1.receivedQuantity`). `lineRef` is the string the document prints.

Rule names (provisional, same style as U1's `PO_INVOICE_QUANTITY`; U7 fixes the final list, BR3.4):

| Rule name | What it compares | Requirement |
|---|---|---|
| PO_INVOICE_REFERENCE | PO reference on the PO against the invoice | FR8.1 |
| PO_INVOICE_QUANTITY | PO line quantity against invoice line quantity | FR8.1 |
| PO_INVOICE_UNIT_PRICE | PO unit price against invoice unit price | FR8.1 |
| PO_INVOICE_LINE_TOTAL | PO line total against invoice line total | FR8.1 |
| PO_INVOICE_TOTAL | PO total against invoice total | FR8.1 |
| INVOICE_DELIVERY_QUANTITY | invoiced against delivered quantity | FR8.2 |
| INVOICE_RECEIPT_QUANTITY | invoiced against buyer-received quantity | FR8.2 |
| ARITHMETIC_LINE_TOTAL, ARITHMETIC_TAX, ARITHMETIC_INVOICE_TOTAL | arithmetic inside the invoice | FR8.3 |
| DATE_PO_VALIDITY | invoice or delivery date inside the PO validity | FR8.4 |
| DATE_INVOICE_DELIVERY_ORDER | invoice date against delivery date | FR8.4 |
| REVIEW_PARTIAL_DELIVERY, REVIEW_SPLIT_INVOICE, REVIEW_PARTIAL_PAYMENT, REVIEW_CREDIT_NOTE | needs human review | FR8.6 |

## Pack catalogue (10 packs)

All amounts are rupees with 2 decimals. Every document carries the synthetic marker (BR2.1). "Hindi" means Devanagari text in descriptions, names or the email body; digits stay Latin so amounts and dates read the same in both languages. The exact numbers below are fixed in ground truth at Code Generation; the defect in each pack is fixed here.

| Pack id | Scenario | Language | Documents (format) | What the documents show | Expected exceptions (rule, outcome, cited documents) | Abstention |
|---|---|---|---|---|---|---|
| pk01-clean-match-en | clean-match | english | po.pdf, invoice.pdf, delivery-challan.pdf, grn.pdf (text PDF) | 3 lines: 100 x 125.50 = 12,550.00; 500 x 4.75 = 2,375.00; 333 x 0.35 = 116.55. Tax 18% per line: 2,259.00; 427.50; 20.98 (20.979 rounded half up). Taxable 15,041.55, tax 2,707.48, total 17,749.03. Delivered and received equal invoiced. PO valid until after the invoice date. | none | none |
| pk02-quantity-mismatch-en | quantity-mismatch | english | po.pdf, invoice.pdf, delivery-challan.pdf, grn.pdf (text PDF) | PO line L1: 100. Invoice L1: 120. Delivered 100, received 100. | PO_INVOICE_QUANTITY fail (L1; po.pdf p1, invoice.pdf p1); INVOICE_DELIVERY_QUANTITY fail (L1; invoice.pdf p1, delivery-challan.pdf p1); INVOICE_RECEIPT_QUANTITY fail (L1; invoice.pdf p1, grn.pdf p1) | none |
| pk03-price-mismatch-en | price-mismatch | english | po.pdf, invoice.pdf, delivery-challan.pdf (text PDF), grn.png (image) | 40 units. PO 250.00 each (10,000.00, total with 18% tax 11,800.00). Invoice 262.50 each (10,500.00, tax 1,890.00, total 12,390.00). Quantities agree. The GRN image has a stain over the GRN number. | PO_INVOICE_UNIT_PRICE fail (L1; po.pdf p1, invoice.pdf p1); PO_INVOICE_LINE_TOTAL fail (L1; same); PO_INVOICE_TOTAL fail (po.pdf p1, invoice.pdf p1) | receipt.grnNumber |
| pk04-missing-document-en | missing-document | english | po.pdf, invoice.pdf, grn.pdf (text PDF), buyer-email.txt | No delivery evidence in the case. The buyer email asks for proof of delivery. The GRN matches the invoice. | INVOICE_DELIVERY_QUANTITY cannot-determine (invoice.pdf p1, buyer-email.txt p1) | none |
| pk05-po-reference-or-expiry-en | po-reference-or-expiry | english | po.pdf, invoice.pdf, delivery-challan.pdf, grn.pdf (text PDF) | PO reference PO-2026-0517, valid till 2026-03-31. The invoice (dated 2026-04-12) cites PO-2026-0571 (digits swapped). Quantities and prices agree. | PO_INVOICE_REFERENCE fail (po.pdf p1, invoice.pdf p1); DATE_PO_VALIDITY fail (po.pdf p1, invoice.pdf p1) | none |
| pk06-partial-delivery-en | partial-delivery-split-or-partial-payment | english | po.pdf, invoice.pdf, delivery-challan.pdf, grn.pdf (text PDF), buyer-email.txt | PO and invoice 200 units. Delivery challan and GRN 120 units, with the remaining 80 noted as "to follow". The email says half the invoice has been paid and the rest follows full delivery. | REVIEW_PARTIAL_DELIVERY review (invoice.pdf p1, delivery-challan.pdf p1, grn.pdf p1); REVIEW_PARTIAL_PAYMENT review (buyer-email.txt p1) | none |
| pk07-differing-descriptions-mixed | differing-descriptions-or-units | mixed | po.pdf (text PDF), invoice.pdf (scanned PDF, image only), delivery-challan.pdf, grn.pdf (text PDF) | L1: the PO says "Hex bolt M8x40 zinc plated", unit box, 10; the invoice says it in Hindi and English, unit box, 10 (a match a person confirms). L2: the PO says washers M8, unit pcs, 1000; the invoice says "Washer M8, packet of 1000", unit packet, 1. | PO_INVOICE_QUANTITY cannot-determine (L2; po.pdf p1, invoice.pdf p1) because the units differ | none |
| pk08-conflicting-email-mixed | conflicting-email | mixed | po.pdf, invoice.pdf, delivery-challan.pdf, grn.pdf (text PDF), buyer-email.txt (Hindi and English) | PO, invoice, challan and GRN all show 100. The buyer email says only 80 pieces arrived. | INVOICE_RECEIPT_QUANTITY cannot-determine (grn.pdf p1, buyer-email.txt p1) | none |
| pk09-clean-match-hi | clean-match | hindi | po.pdf, invoice.pdf, delivery-challan.pdf, grn.pdf (text PDF) | Same logic as pk01 with 2 lines, all descriptions, units and party names in Devanagari. Tax needs no extra rounding. | none | none |
| pk10-quantity-mismatch-mixed | quantity-mismatch | mixed | po.pdf, invoice.pdf, delivery-challan.pdf, grn.pdf (text PDF), po-lines.csv | 3 lines with Hindi and English descriptions. L2: PO 50, invoice 55; delivered 50, received 50. The CSV repeats the PO lines. | PO_INVOICE_QUANTITY fail (L2; po.pdf p1, invoice.pdf p1); INVOICE_DELIVERY_QUANTITY fail (L2; invoice.pdf p1, delivery-challan.pdf p1) | none |

Coverage of the C10 scenarios: clean-match (pk01, pk09), quantity-mismatch (pk02, pk10), price-mismatch (pk03), missing-document (pk04), po-reference-or-expiry (pk05), partial-delivery-split-or-partial-payment (pk06), differing-descriptions-or-units (pk07), conflicting-email (pk08). Hindi text appears in pk07, pk08, pk09 and pk10 (BR1.3). Input types: text PDF (all), scanned PDF (pk07), image (pk03), CSV (pk10), email text (pk04, pk06, pk08) (BR1.4). A rounding case is in pk01 (BR2.3). An unreadable non-money field is in pk03 (BR3.5).

## Workflows

Workflows are numbered steps. Actors: the central controller, the author (the assistant drafting under the controller's direction), the reviewer (a named person), and the harness (U15).

### W1 Author a pack

1. The author takes the pack's row in the catalogue and invents the parties, dates, lines and amounts so that the defect of the scenario appears and nothing else is wrong (BR2.3, BR2.4).
2. The author writes the documents with the generator, in the formats of the catalogue, with the synthetic marker and fake identifiers (BR2.1, BR2.2).
3. The author drafts `ground-truth.yaml` by reading the documents: every printed field as an `ExpectedValue`, each non-passing result as an `ExpectedException` with cited sources, unreadable fields as abstentions (BR3.1 to BR3.5).
4. The pack check runs (see "Pack checks"). The pack enters INDEX.yaml as `draft`, then `review-pending`.

### W2 Review and sign off a pack

1. The reviewer opens the documents and the ground truth side by side, checks each expected value, each exception and each cited page (BR4.1).
2. If a value or exception is wrong, the reviewer returns the pack to the author (back to W1 step 3) and nothing is recorded.
3. If all are right, the reviewer records `reviewedBy`, `reviewedOn` and the pack hash in INDEX.yaml and the pack becomes `reviewed` (BR4.1, BR3.6).
4. Any later change to a file makes the hash differ; the pack falls back to `review-pending` (BR2.5, BR4.3).

### W3 Use the packs in an evaluation (U15)

1. The harness reads INDEX.yaml and computes each pack's current hash (BR4.2).
2. It runs usable packs only, uploading documents without ground truth (BR3.6), and compares the result with the ground truth afterwards.
3. It reports how many packs were skipped and why. With fewer than 8 usable packs the gate result is "not measurable" (BR4.2).
4. Hindi results (packs with language hindi or mixed) are reported separately (BR1.3).

### W4 Change the pack set

1. A request to add, remove or re-scope a pack goes to the central controller (BR4.4).
2. The controller approves it and updates this catalogue and INDEX.yaml; affected packs go through W1 and W2.

### W5 Add a redacted real document

1. The central controller obtains the design partner's written permission and keeps it outside the repository (BR5.1).
2. The document is redacted and a second person checks the redaction (BR5.2).
3. The document and its person-written, signed-off ground truth go into the private storage (BR5.1, BR5.7); access is granted only to named people (BR5.4).
4. The repository gets one register row: label, content hash, permission date (BR5.3).
5. Real-document evaluation runs only as a manual run inside the private environment and writes aggregate scores only (BR5.5).

### W6 Remove a real document

1. A trigger occurs: permission withdrawn, retention period ended, redaction defect found, or project ended (BR5.6).
2. Within 5 working days the document, its ground truth and every copy are securely deleted; backups are expired on the same schedule.
3. The controller confirms deletion and the register row becomes `deleted` with the date and reason (BR5.3, BR5.6).

## State machines

### Pack review state

| From | Event | Guard | To |
|---|---|---|---|
| (new) | pack created from catalogue | BR1.5 | draft |
| draft | documents and ground truth complete, pack check passes | BR3.1 to BR3.5 | review-pending |
| review-pending | reviewer signs off | BR4.1 | reviewed |
| review-pending | reviewer finds an error | none | draft |
| reviewed | any file changes (hash differs) | BR2.5 | review-pending |
| reviewed or review-pending | controller retires the pack | BR4.4 | retired |

Refused: `draft` to `reviewed` (a pack cannot be signed off before the pack check passes); `retired` to any other state (create a new pack id instead).

### Real document record state

| From | Event | Guard | To |
|---|---|---|---|
| (new) | permission held, redaction checked, document stored, register row added | BR5.1 to BR5.3 | active |
| active | trigger of BR5.6 and deletion confirmed | BR5.6 | deleted |

Refused: `deleted` to `active` (a document removed is re-ingested only as a new record with a new label and new permission).

## Derived views

Entity relationships (derived from `entities.md`, which is the source of truth):

```mermaid
erDiagram
  FixtureIndex ||--o{ FixturePack : lists
  FixturePack ||--|{ FixtureDocument : owns
  FixturePack ||--|| GroundTruth : owns
  GroundTruth ||--o{ ExpectedValue : holds
  GroundTruth ||--o{ ExpectedException : holds
  ExpectedException ||--|{ CitedSource : cites
  ExpectedValue }o--|| FixtureDocument : "read from"
  CitedSource }o--|| FixtureDocument : "points to"
```

Text fallback: the index lists packs; a pack owns 3 to 5 documents and one ground truth; the ground truth holds expected values and expected exceptions; each exception cites one or more documents; values and citations point to documents of the same pack. PermissionRecord stands alone (one row per real document).

Pack review state (derived from the table above):

```mermaid
stateDiagram-v2
  [*] --> draft
  draft --> review_pending: pack check passes
  review_pending --> reviewed: person signs off
  review_pending --> draft: error found
  reviewed --> review_pending: file changed
  reviewed --> retired: controller retires
  review_pending --> retired: controller retires
```

Text fallback: draft, review-pending, reviewed, retired as in the table.

Rules summary (derived from `rules.md`): BR1 the right packs (count, scenarios, Hindi, formats, location); BR2 invented, consistent documents; BR3 complete, cited, person-written ground truth; BR4 signed off and hash-bound; BR5 real documents only with permission, redacted, private, registered, time-limited.

## Pack checks

A pack-check test in the repository (run in CI, no AI, no network) enforces: BR1.1 to BR1.5 (counts, scenarios, Hindi count by Devanagari characters, formats, folder and id), BR2.1 and BR2.2 (marker and identifier patterns), BR2.3 and BR2.4 (exact decimal arithmetic and dates recomputed from the documents' own text layer; for the scanned PDF and image, from the source definition the generator holds), BR3.1 to BR3.5 (ground truth shape, every cited page exists, rule names are in the list, no fieldKey in both values and abstentions), BR4.2 (index hashes equal files on disk), BR5.3 (register shape, no document or hash of a stored real document in the repository). Following the project's testing posture, the date, money, ground-truth and register checks are written first, and 100% of the lines of those checks are covered because they decide whether the golden set can be trusted.

## Integration points

| With | How | Direction |
|---|---|---|
| U15 evaluation harness | reads `INDEX.yaml`, pack folders and ground truth from a pack root setting (default `data/fixtures/packs/`); skips packs that are not usable; writes nothing here | U15 reads U14 |
| U5 extraction | the schema (C9) and field-key pattern define what ground truth lists; documents are the inputs the harness uploads | shared schema |
| U7 validation rules | final rule names; U7 tells the central controller if a name in the table above changes | U7 informs U14 |
| Private storage | holds real documents and their ground truth; U14 supplies the procedure and the register only | outside the repository |

## Error handling and corner conditions

| Condition | Behaviour |
|---|---|
| A document in a pack is edited after review | pack hash differs; pack not used until reviewed again (BR2.5, BR4.2) |
| Fewer than 8 usable packs | gate not measurable, never "passed" (BR4.2) |
| A fieldKey is both a value and an abstention | pack check fails (BR3.5) |
| A cited page does not exist | pack check fails (BR3.4) |
| A pack folder is not in INDEX.yaml | ignored by the harness, reported by the pack check (BR1.1) |
| A scanned PDF or image is slightly unreadable | the unreadable field goes in abstentionExpected; a readable but odd value (Hindi, mixed units) does not (BR3.5) |
| Devanagari digits in a document | not used in this release; all digits are Latin [assumption] |
| A real document, a hash of one, or a partner name is found in the repository | data incident: remove, report to the central controller the same day, record (BR5.1, BR5.3) |
| A real-document run writes a value or file name into a log or report | data incident (BR5.5) |
| Permission withdrawn | deletion within 5 working days (BR5.6) |
| Generated PDFs differ in bytes between runs | the committed files are the evaluated ones; the pack hash is of the committed bytes, so regeneration never changes a reviewed pack unless a person commits it (BR2.5) |

## Requirement coverage

| Requirement | What U14 does | Rules |
|---|---|---|
| FR14.1 | 10 synthetic packs of 3 to 5 files with a ground-truth file each, covering the scenarios and Hindi | BR1.1 to BR1.5, BR2.1 to BR2.4, BR3.1 to BR3.5 |
| FR14.2 | rules and register for redacted real documents: permission, redaction, private storage, outside the repository history | BR5.1 to BR5.8 |
| FR14.4 | ground truth written and signed off by a person, never by the model under test | BR3.6, BR4.1 to BR4.4, BR2.5, BR5.7 |
| FR14.3 | not U14: the harness is U15 | n/a |

Stories: no `stories.md` was produced in this plan; coverage is traced by FR id through `unit-of-work-story-map.md`.

## Sources

- `unit-of-work.md` (U14), `unit-of-work-story-map.md` (FR14.1, FR14.2, FR14.4 on U14), `requirements.md` (FR14, FR4, FR6 to FR9, NFR2 to NFR4, NFR7), `components.md` (ValidationRules behaviour), `contract-summary.md` (C9, C10), `unit-of-work-dependency.md` (U14 to U15).
- U1 `functional-spec.md` (field key pattern, rule name style) and `data/fixtures/u1/` (existing skeleton fixtures).
- `functional-design-questions.md`: [Q1] location, [Q2] pack set, [Q3] sign-off, [Q4] real-document storage and its eight requirements.
- Project rules in `aidlc/spaces/default/memory/project.md`.

## Assumptions & Open Questions

- [assumption] Rule names in the table above are provisional. U7 fixes its rule set; if a name changes, the central controller renames it in the packs and the packs are reviewed again.
- [assumption] How U7 reports the cases flagged for people to decide: a unit difference (pk07) is expected as `cannot-determine`, and partial delivery (pk06) as `review` without a separate quantity `fail`. If U7 decides otherwise, the expected exceptions of pk06 and pk07 change.
- [assumption] The invoice-against-PO total in pk03 uses a PO that prints its own total; a PO without a total would drop the PO_INVOICE_TOTAL row.
- [assumption] All digits are Latin, including in Hindi packs; Devanagari numerals are not in scope for this release.
- [assumption] `INDEX.yaml`, `reviewedBy`, `reviewedOn`, `reviewedHash` and `lineRef` on exceptions are additive refinements of C10; the central controller approves them (see `entities.md`).
- Open: C10 has no field for expected line matches (FR8.5), so the harness cannot score AI line-match suggestions; add an optional `expectedLineMatches` to C10 if wanted.
- Open: the private storage product, its location, and who the first approved readers are (central controller, Infrastructure Design).
- Open: retention working values in BR5.6 await the controller's confirmation before the first real document.
