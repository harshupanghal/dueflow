# U14 Fixtures: Business Rules

The rules that keep the synthetic test data trustworthy and keep real documents out of the repository. They are checked by tests that run in CI (see `functional-spec.md`, "Pack checks") and by the written procedure for real documents. Each rule names its source in `requirements.md` (FR and NFR ids), `contract-summary.md` (C9, C10) or an answer in `functional-design-questions.md` ([Q1] to [Q4]).

Groups: BR1 pack set, BR2 documents and synthetic data, BR3 ground truth, BR4 review and sign-off, BR5 redacted real documents.

## Business rules (source of truth)

```yaml
rules:
  # BR1 Pack set
  - id: BR1.1
    statement: The golden set has 8 to 12 packs, and this release has exactly the 10 packs of the pack catalogue.
    category: constraint
    applies_to: [FixtureIndex, FixturePack]
    trigger: any change under data/fixtures/packs/ and every CI run
    logic: "IF the index lists fewer than 8 or more than 12 packs, OR lists a pack id that is not in the catalogue of this design, OR a catalogue pack is missing THEN the pack check fails."
    violation: "pack check fails with the pack id and the count; the evaluation harness refuses to start."
    source: FR14.1, [Q2]

  - id: BR1.2
    statement: Every scenario of the C10 list is covered by at least one pack, and each pack has exactly one scenario.
    category: constraint
    applies_to: [FixtureIndex, FixturePack]
    trigger: every CI run
    logic: "The eight scenarios are clean-match, quantity-mismatch, price-mismatch, missing-document, po-reference-or-expiry, partial-delivery-split-or-partial-payment, differing-descriptions-or-units and conflicting-email. IF any scenario has no pack with reviewState reviewed or review-pending THEN fail."
    violation: "pack check fails naming the uncovered scenario."
    source: FR14.1

  - id: BR1.3
    statement: Hindi (Devanagari) text appears in at least 4 packs, so Hindi can be reported separately from English.
    category: constraint
    applies_to: [FixtureIndex, FixturePack]
    trigger: every CI run
    logic: "Count packs whose language is hindi or mixed AND whose documents contain at least one Devanagari character in a description, name or email body. IF the count is below 4 THEN fail. The language value of a pack must equal what its documents show: a pack marked english with a Devanagari character, or marked hindi or mixed without one, fails."
    violation: "pack check fails naming the pack."
    source: FR14.1, FR6.4, NFR4, [Q2]

  - id: BR1.4
    statement: A pack has 3 to 5 documents, each within the upload limits, so it can be uploaded as one case.
    category: constraint
    applies_to: [FixturePack, FixtureDocument]
    trigger: every CI run
    logic: "IF a pack has fewer than 3 or more than 5 documents, OR a document is over 10 MB, OR its format is not text PDF, scanned PDF, PNG, JPEG, CSV or text THEN fail. Together the packs must include at least one scanned PDF, one image file, one CSV of lines and one buyer email text, so every accepted input type is exercised."
    violation: "pack check fails naming the pack and the document."
    source: FR14.1, FR4.2, FR4.3, FR4.4

  - id: BR1.5
    statement: Packs live under data/fixtures/packs/<pack-id>/ and the existing skeleton files in data/fixtures/u1/ are left as they are.
    category: policy
    applies_to: [FixtureIndex, FixturePack]
    trigger: creating or moving a pack
    logic: "IF a pack folder is outside data/fixtures/packs/ THEN it is not a pack. Contract C10's folder fixtures/<pack-id>/ is read as relative to data/fixtures/packs/. The pack id equals the folder name."
    violation: "pack check fails for a folder name that differs from its pack id."
    source: FR14.1, C10, [Q1]

  # BR2 Documents and synthetic data
  - id: BR2.1
    statement: Every document is invented and says so.
    category: policy
    applies_to: [FixtureDocument]
    trigger: creating a document, and every CI run
    logic: "Every page of a PDF or image, and the first line of a CSV or text file, carries the visible line SYNTHETIC SAMPLE - NOT A REAL DOCUMENT. IF a committed document lacks it THEN fail."
    violation: "pack check fails naming the document."
    source: FR14.2, NFR3

  - id: BR2.2
    statement: Identifiers in a pack come only from reserved or obviously fake patterns, so no invented value can be mistaken for a real person or company.
    category: validation
    applies_to: [FixtureDocument]
    trigger: creating a document, and every CI run
    logic: "GSTIN values match 00SYNTH followed by 4 digits, 1 letter, 1Z and 1 digit (state code 00 does not exist). PAN values, where printed, match SYNTH followed by 4 digits and 1 letter. Email addresses end in example.com, example.org or .example. Company and person names are invented and end with the word Sample in the English name or carry the marker in the footer. No bank account number, IFSC code, phone number or postal address of a real place is printed."
    violation: "pack check fails naming the document and the pattern that did not match."
    source: FR14.2, NFR3

  - id: BR2.3
    statement: Money in a document is plain rupees with exact decimals and is internally consistent except where the scenario puts the error on purpose.
    category: calculation
    applies_to: [FixtureDocument, ExpectedValue]
    trigger: authoring a pack, and the arithmetic check on the pack
    logic: "Amounts are written with exactly 2 decimals and quantities as whole numbers or exact decimals; line total = quantity x unit price; tax amount per line = line total x tax rate, rounded half up to 2 decimals; taxable total = sum of line totals; tax total = sum of line tax amounts; invoice total = taxable total + tax total. A test recomputes every document with exact decimal arithmetic. IF a document breaks this arithmetic and its scenario does not name that error THEN fail. The packs contain at least one line whose tax needs rounding (pk01), so the rounding rule is exercised."
    violation: "pack check fails naming the document, the line and the expected and printed amounts."
    source: FR8.3, NFR7, FR14.1

  - id: BR2.4
    statement: Dates in a pack are consistent with the scenario.
    category: constraint
    applies_to: [FixtureDocument]
    trigger: authoring a pack, and the date check on the pack
    logic: "In every pack except the ones that name a date error (pk05), the PO date is not after the PO valid-till date, the invoice date is not before the PO date and the delivery date is not after the invoice date, unless the scenario names that order as the defect; each date is a real calendar date. The payment due date is printed as written with no calculation."
    violation: "pack check fails naming the document and the date."
    source: FR8.4, FR9.5, FR14.1

  - id: BR2.5
    statement: A document is never edited after review without voiding the review.
    category: constraint
    applies_to: [FixtureDocument, FixturePack]
    trigger: any change to a document or to ground-truth.yaml
    logic: "The pack hash is recomputed from the sorted hashes of its files. IF it differs from reviewedHash THEN the pack falls back to review-pending (BR4.3)."
    violation: "the pack stops counting for evaluation until it is reviewed again."
    source: FR14.4, [Q3]

  # BR3 Ground truth
  - id: BR3.1
    statement: Every pack has one ground-truth file in the C10 shape.
    category: validation
    applies_to: [GroundTruth]
    trigger: every CI run
    logic: "ground-truth.yaml parses against the C10 shape: packId equal to the folder, language and scenario equal to the index row, values, expectedExceptions, abstentionExpected and writtenBy: person. Unknown keys fail the check."
    violation: "pack check fails naming the key."
    source: FR14.1, C10

  - id: BR3.2
    statement: Ground truth lists every value the documents print for the fields of the extraction schema, not only a sample.
    category: constraint
    applies_to: [GroundTruth, ExpectedValue]
    trigger: authoring ground truth, and every CI run
    logic: "For each document, the values list contains every printed header field of C9 (invoiceNumber, invoiceDate, poReference, poDate, poValidTill, supplierGstin, buyerGstin, currency, paymentDueDate), every printed line field (lineRef, description, unit, quantity, unitPrice, lineTotal, taxRate, taxAmount), every printed total (taxableTotal, taxTotal, invoiceTotal), and every delivery and receipt line field. Each value has documentId and page, and the document exists in the pack. fieldKeys follow <role>.<name> and <role>.line.<lineRef>.<name> with role po, invoice, delivery or receipt. Amounts and quantities are decimal strings; dates are ISO 8601; text is as printed. The set of values is what accuracy is measured against, so a field left out cannot be scored."
    violation: "pack check fails naming the missing or malformed key."
    source: FR14.1, FR6.1, FR6.2, C9, NFR4

  - id: BR3.3
    statement: Money-affecting values and critical fields are marked so that the 95% clean-field gate is computed over the right set.
    category: policy
    applies_to: [ExpectedValue]
    trigger: harness run
    logic: "A value is critical when its field is money-affecting by C9 (quantity, unitPrice, lineTotal, taxRate, taxAmount, totals, currency, paymentDueDate) or is poReference, invoiceNumber, invoiceDate or a date used by a date rule. The list is derived from the fieldKey name by one table kept with the harness; ground truth does not repeat it."
    violation: "not applicable: derived, not entered."
    source: FR7.1, NFR4

  - id: BR3.4
    statement: Each expected exception names the rule, the outcome and the sources that prove it, using rule names of the rule set.
    category: constraint
    applies_to: [ExpectedException, CitedSource]
    trigger: authoring ground truth, and every CI run
    logic: "Each entry has ruleId, outcome of fail, review or cannot-determine, optional lineRef, and at least one cited source that exists in the pack (document and page). A pass is never listed; every result that is not listed is expected to pass, so an exception the system raises that is not listed counts against precision. A clean-match pack lists none. Rule names are the provisional names in functional-spec.md; when U7 fixes its rule set, a name that U7 changes is renamed here by the central controller and the packs are reviewed again (BR2.5)."
    violation: "pack check fails for an unknown rule name, a missing source or a source that does not exist."
    source: FR14.1, FR9.1, FR9.3, FR8.7, NFR4

  - id: BR3.5
    statement: Abstention is stated, not implied.
    category: constraint
    applies_to: [GroundTruth]
    trigger: authoring ground truth, and every CI run
    logic: "A field a person cannot read on the document (stained, cut off, illegible) is listed in abstentionExpected and has no entry in values. IF a fieldKey is in both THEN fail. A value that is readable but unusual (Hindi text, mixed units) is not an abstention."
    violation: "pack check fails naming the fieldKey."
    source: FR6.3, NFR4

  - id: BR3.6
    statement: Ground truth is written by a person and is never produced by the model under test or checked against its output.
    category: policy
    applies_to: [GroundTruth]
    trigger: authoring and review
    logic: "writtenBy is person. The expected values come from reading the documents, not from running extraction. IF a draft is prepared with help from an AI assistant that is not the extraction model under test, the person still checks every value against the document before sign-off (BR4.1). The ground-truth file is never uploaded to a case and never passed to the extraction or diagnosis steps; the harness reads it only after the run, to score it."
    violation: "a pack whose ground truth is not signed off is not used (BR4.2)."
    source: FR14.4, [Q3]

  # BR4 Review and sign-off
  - id: BR4.1
    statement: A named person signs off every pack's ground truth after checking each expected value and each expected exception against the documents.
    category: authorization
    applies_to: [FixturePack, GroundTruth]
    trigger: moving a pack to reviewed
    logic: "IF the person who signs is not named (reviewedBy empty) OR reviewedOn is missing THEN the pack cannot become reviewed. The reviewer records reviewedBy, reviewedOn and reviewedHash in INDEX.yaml. Drafting the documents and ground truth is not a review."
    violation: "the pack stays review-pending."
    source: FR14.4, [Q3]

  - id: BR4.2
    statement: Only reviewed packs whose files are unchanged count for evaluation.
    category: constraint
    applies_to: [FixtureIndex, FixturePack]
    trigger: harness start and every CI run
    logic: "A pack is usable when reviewState is reviewed AND reviewedHash equals the hash computed from the files now on disk. The harness runs usable packs only and reports how many packs were skipped and why. IF fewer than 8 packs are usable THEN the NFR4 gate result is reported as not measurable, never as passed."
    violation: "gate not measurable; the report says which packs are not usable."
    source: FR14.4, NFR4, [Q3]

  - id: BR4.3
    statement: A change to a reviewed pack voids its review and needs a new review.
    category: policy
    applies_to: [FixturePack]
    trigger: any change to a file of a reviewed pack
    logic: "The pack returns to review-pending and reviewedBy, reviewedOn and reviewedHash are cleared when the new review is recorded. A pack that is no longer wanted is set to retired, not deleted from history; a retired pack does not count towards the 8 to 12 (BR1.1)."
    violation: "pack check reports the stale review."
    source: FR14.4

  - id: BR4.4
    statement: Changing the pack set, the catalogue or the scenario list is a change to a shared contract and goes through the central controller.
    category: authorization
    applies_to: [FixtureIndex]
    trigger: adding, removing or re-scoping a pack
    logic: "The central controller approves the change, because the evaluation harness, NFR4 and the report format depend on it. Workers do not edit INDEX.yaml or another pack's folder from a Unit branch."
    violation: "the change is not merged."
    source: FR14.1, project rules (contracts owned by the central controller), [Q1]

  # BR5 Redacted real documents
  - id: BR5.1
    statement: A redacted real document is used only with the design partner's written permission, and is stored only in private storage outside the repository and outside developer working directories.
    category: authorization
    applies_to: [PermissionRecord]
    trigger: any proposal to use a real document
    logic: "Before ingestion the central controller holds the partner's written permission naming the document set and its purpose. Without it the document is not accepted, copied or opened. The document is held only in access-controlled private storage owned by the central controller. It is never in the Git repository, a developer's working directory, an issue, a chat, a CI artifact, a log or a backup that unauthorized people can read."
    violation: "the document is refused; if one is found in any such place it is treated as a data incident: removed, reported to the central controller and recorded in the incident log."
    source: FR14.2, NFR3, [Q4]

  - id: BR5.2
    statement: A real document is redacted before it enters private storage, and the redaction is checked by a second person.
    category: validation
    applies_to: [PermissionRecord]
    trigger: ingestion
    logic: "GSTIN, PAN, contact details (names of people, phone numbers, email addresses) and bank details are removed or replaced in the document image or text itself, not only hidden. A person other than the redactor confirms that none remains. IF either step is missing THEN the document is not stored."
    violation: "the document stays out of storage."
    source: FR14.2, NFR3, [Q4]

  - id: BR5.3
    statement: The repository holds a permission register with a label, a content hash and a permission date for each real document, and nothing else.
    category: constraint
    applies_to: [PermissionRecord]
    trigger: ingestion, deletion, and every CI run
    logic: "data/fixtures/permissions.md has one row per real document: label, content hash of the redacted document, permission date, and for a deleted one the deletion date and reason. IF a row has any other field, a partner name, a file name from the document, an amount, an excerpt or a storage path THEN the register check fails. A test also fails if a file in the repository matches a hash of a stored real document, or has a name or extension of a document type under a path outside data/fixtures/packs/."
    violation: "register check fails; the change is not merged."
    source: FR14.2, NFR3, [Q4]

  - id: BR5.4
    statement: Access to the private storage is limited to named people, encrypted and recorded.
    category: authorization
    applies_to: [PermissionRecord]
    trigger: any read of a real document
    logic: "The central controller keeps the list of people with access, each approved for the work they do (least privilege: read only, no export). Documents are encrypted at rest and every transfer is encrypted in transit. Every access is recorded with who, when and why; the record holds no document content. The access record is reviewed by the central controller at least monthly."
    violation: "access without an approved entry is refused; the attempt is reported to the central controller."
    source: FR14.2, NFR2, NFR3, [Q4]

  - id: BR5.5
    statement: Real documents are never used for routine development or automated tests; synthetic packs are.
    category: policy
    applies_to: [FixturePack, PermissionRecord]
    trigger: any development, CI or evaluation run
    logic: "CI, unit tests, contract tests and local development read only data/fixtures/. An evaluation on real documents is a separate, manual run inside the private environment, started by an approved person; it reads documents from the private storage in place and writes only aggregate scores (counts and percentages, no values, no excerpts, no file names). The harness is told the location of a pack folder by a setting, so private packs are never copied into the working directory. Results on real documents are kept apart from the golden-set results and never replace them."
    violation: "a run that copies documents out of private storage, or a log or report that contains document contents, is a data incident."
    source: FR14.2, NFR3, NFR4, [Q4]

  - id: BR5.6
    statement: Real documents are kept for a limited time and deleted securely when the time or the permission ends.
    category: policy
    applies_to: [PermissionRecord]
    trigger: end of retention, withdrawal of permission, redaction defect found, end of project
    logic: "Working retention period: until the earliest of the partner withdrawing permission, 12 months after the permission date, or 90 days after MVP acceptance. Within 5 working days of any trigger the document and every copy are deleted by secure deletion (the storage object and its versions are removed and the encryption key for it is destroyed where the storage supports per-object keys), the central controller confirms it, and the register row becomes deleted with the date and reason. Backups that hold the document are expired or purged on the same schedule."
    violation: "an overdue deletion is escalated to the central controller and recorded."
    source: FR14.2, NFR3, [Q4]

  - id: BR5.7
    statement: Ground truth for a real document is also written and signed off by a person, and is held with the document.
    category: constraint
    applies_to: [GroundTruth, PermissionRecord]
    trigger: ingestion
    logic: "A real-document pack has the same ground-truth shape and sign-off as a synthetic one (BR3.1, BR3.6, BR4.1), but its ground-truth file is stored in the private storage with the document, because the expected values are taken from the real document. Only its label, hash and permission date appear in the repository."
    violation: "the pack is not used."
    source: FR14.2, FR14.4, [Q4]

  - id: BR5.8
    statement: Storage ownership and compliance responsibilities are written down and known to the people who use real documents.
    category: policy
    applies_to: [PermissionRecord]
    trigger: before the first real document is accepted
    logic: "docs/quality/real-documents-procedure.md states: the owner of the storage (central controller); who may approve access; the design partner's contact for permission and withdrawal; the redaction and second-check steps; the retention and deletion steps of BR5.6; what to do on a suspected leak (stop use, tell the central controller the same day, remove the item, record it); and who answers to the design partner. No real document is accepted before this file exists and has been approved by the central controller."
    violation: "the first ingestion is refused."
    source: FR14.2, NFR3, [Q4]
```

## Rules summary

| Group | Rules | What they protect |
|---|---|---|
| BR1 Pack set | BR1.1 to BR1.5 | the right number, scenarios, languages, formats and location of packs |
| BR2 Documents | BR2.1 to BR2.5 | invented data only, exact decimal arithmetic, consistent dates, no silent edits |
| BR3 Ground truth | BR3.1 to BR3.6 | complete, typed, cited, person-written expected results |
| BR4 Review | BR4.1 to BR4.4 | named sign-off, hash-bound review, controller owns the pack set |
| BR5 Real documents | BR5.1 to BR5.8 | permission, redaction, private storage, register, access, retention, deletion, ownership |

## Sources

- `requirements.md` FR14.1, FR14.2, FR14.4 and the related FR4, FR6, FR7, FR8, FR9 items and NFR2, NFR3, NFR4, NFR7; `contract-summary.md` C9 and C10; `unit-of-work.md` (U14); project rules in `aidlc/spaces/default/memory/project.md` (no real customer documents or unredacted personal or bank information in the repository, deterministic money and dates, central controller owns contracts).
- [Q1] to [Q4] in `functional-design-questions.md`. [Q4] eight requirements are in the person's words there and are implemented as BR5.1 to BR5.8.

## Assumptions & Open Questions

- [assumption] The retention period in BR5.6 (12 months from permission, or 90 days after MVP acceptance, whichever is earlier, and 5 working days to delete) is a working value proposed here because [Q4] asked for a retention period without giving one. The central controller confirms or changes it before the first real document is accepted.
- [assumption] The monthly review of the access record (BR5.4) and the second-person redaction check (BR5.2) are proposed here as the way to meet "auditable access" and the redaction rule of FR14.2; they are not stated in the requirements.
- [assumption] The 12-month and 90-day periods count calendar time; they are not legal retention advice.
- Open: the private storage product and its location are chosen in Infrastructure Design or by the central controller; this design states only what it must provide (BR5.4, BR5.6).
- Open: the rule names used in ground truth (functional-spec.md, "Rule names used in ground truth") are provisional until U7 fixes its rule set (BR3.4).
