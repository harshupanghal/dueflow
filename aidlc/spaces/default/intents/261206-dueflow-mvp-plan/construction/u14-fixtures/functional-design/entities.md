# U14 Fixtures: Entity Model

The records of the synthetic test data (the "golden set") and of the register for redacted real documents. U14 is a `spec` Unit: it produces files in the repository, not a running service, so the entities below describe the shape of those files, not database tables. Shapes come from contract `C10 Fixture pack format` and `C9 Extraction schema` in `contract-summary.md`; field keys follow the pattern fixed by U1 (`functional-spec.md` of U1, "Field keys"). Refinements that go beyond C10 are marked `added` and listed under "Refinements to confirm".

Logical types: `string`, `date` (ISO 8601), `decimal-string` (exact decimal as text, never floating point), `integer`, `boolean`, `enum`, `hash` (SHA-256, 64 lower-case hex characters), `list<T>`.

## Entity model (source of truth)

```yaml
entities:
  - name: FixtureIndex
    owner: U14 (file data/fixtures/packs/INDEX.yaml)
    description: The one list of all packs, so a reader or the evaluation harness never has to scan folders. It records each pack's scenario, language, file hashes and review state. added (not in C10).
    identifier: indexVersion
    attributes:
      - { name: indexVersion, type: integer, required: true, min: 1, constraints: "increases by one with every change to the index" }
      - { name: packs, type: list<FixturePack>, required: true, constraints: "8 to 12 entries (BR1.1)" }
    constraints:
      - "every scenario of the C10 list has at least one pack (BR1.2)"
      - "a folder under data/fixtures/packs/ that is not in the index is not a pack and is ignored by the harness, and a test reports it"

  - name: FixturePack
    owner: U14
    description: One synthetic invoice case: 3 to 5 documents and one ground-truth file, in one folder.
    identifier: packId
    attributes:
      - { name: packId, type: string, required: true, unique: true, constraints: "pattern pkNN-<scenario-words>-<lang>, for example pk02-quantity-mismatch-en; equals the folder name" }
      - { name: scenario, type: enum, required: true, allowed: [clean-match, quantity-mismatch, price-mismatch, missing-document, po-reference-or-expiry, partial-delivery-split-or-partial-payment, differing-descriptions-or-units, conflicting-email], constraints: "one value per pack; the C10 list" }
      - { name: language, type: enum, required: true, allowed: [english, hindi, mixed] }
      - { name: documents, type: list<FixtureDocument>, required: true, min: 3, max: 5 }
      - { name: reviewState, type: enum, required: true, allowed: [draft, review-pending, reviewed, retired], default: draft }
      - { name: reviewedBy, type: string, required: false, constraints: "a person's name; required when reviewState is reviewed; added" }
      - { name: reviewedOn, type: date, required: false, constraints: "required together with reviewedBy; added" }
      - { name: reviewedHash, type: hash, required: false, constraints: "hash over the sorted file hashes of the pack (documents and ground-truth.yaml) at the time of review; added" }
    constraints:
      - "a pack counts for evaluation only when reviewState is reviewed and reviewedHash equals the current pack hash (BR4.2)"
      - "the folder holds only its documents and ground-truth.yaml (C10)"
    relationships:
      - { to: FixtureDocument, cardinality: "1 to 3..5", direction: owns }
      - { to: GroundTruth, cardinality: "1 to 1", direction: owns }

  - name: FixtureDocument
    owner: U14
    description: One invented file of a pack: a PO, an invoice, delivery evidence, a buyer receipt (GRN), a CSV of lines, or buyer email text.
    identifier: "packId + documentId"
    attributes:
      - { name: documentId, type: string, required: true, constraints: "the file name inside the pack folder; unique in the pack; this is the documentId used in ground truth" }
      - { name: documentType, type: enum, required: true, allowed: [po, invoice, delivery-evidence, buyer-receipt, buyer-email, lines-csv] }
      - { name: format, type: enum, required: true, allowed: [text-pdf, scanned-pdf, image-png, image-jpeg, csv, text] }
      - { name: pages, type: integer, required: true, min: 1, max: 5 }
      - { name: language, type: enum, required: true, allowed: [english, hindi, mixed] }
      - { name: contentHash, type: hash, required: true }
      - { name: syntheticMarker, type: boolean, required: true, default: true, constraints: "true for every committed document: the visible line SYNTHETIC SAMPLE - NOT A REAL DOCUMENT is printed on every page, and for csv and text files is the first line" }
    constraints:
      - "size at most 10 MB and at most 10 files per pack, the upload limits of FR4.4, so every pack can be uploaded as one case"
      - "formats are among those FR4.2 and FR4.3 accept"
    relationships:
      - { to: FixturePack, cardinality: "many to 1", direction: belongs-to }

  - name: GroundTruth
    owner: U14
    description: The human-written statement of what the system must read from the pack and which exceptions it must raise. File ground-truth.yaml in the pack folder. The model under test never receives it.
    identifier: packId
    attributes:
      - { name: packId, type: string, required: true, references: FixturePack.packId }
      - { name: language, type: enum, required: true, allowed: [english, hindi, mixed], constraints: "equals the pack's language" }
      - { name: scenario, type: enum, required: true, constraints: "equals the pack's scenario" }
      - { name: values, type: list<ExpectedValue>, required: true }
      - { name: expectedExceptions, type: list<ExpectedException>, required: true, constraints: "empty only for a clean-match pack" }
      - { name: abstentionExpected, type: list<string>, required: true, constraints: "fieldKeys the system must mark unresolved; may be empty; none of them appears in values" }
      - { name: writtenBy, type: enum, required: true, allowed: [person], constraints: "the only allowed value (FR14.4)" }
    constraints:
      - "the file contains no text copied from a model output (BR3.6)"

  - name: ExpectedValue
    owner: U14
    description: One value a person reads on a document and expects the extraction to return.
    identifier: "packId + fieldKey"
    attributes:
      - { name: fieldKey, type: string, required: true, constraints: "<role>.<name> for header fields and <role>.line.<lineRef>.<name> for line fields; role is po, invoice, delivery or receipt; names are those of C9" }
      - { name: expected, type: string, required: true, constraints: "the value as C9 stores it: amounts and quantities as decimal strings, dates ISO 8601, text exactly as printed (Devanagari kept as Devanagari)" }
      - { name: documentId, type: string, required: true, references: FixtureDocument.documentId }
      - { name: page, type: integer, required: true, min: 1, constraints: "1-based page where the value is printed" }
    constraints:
      - "unique by fieldKey within a pack"

  - name: ExpectedException
    owner: U14
    description: One non-passing check result the system must produce for the pack, with the evidence that proves it.
    identifier: "packId + ruleId + (lineRef when the rule is per line)"
    attributes:
      - { name: ruleId, type: string, required: true, constraints: "a rule name of the rule set, for example PO_INVOICE_QUANTITY; the names used are listed in functional-spec.md and are provisional until U7 fixes them (BR3.4)" }
      - { name: outcome, type: enum, required: true, allowed: [fail, review, cannot-determine], constraints: "a passing result is never listed; every result not listed is expected to pass" }
      - { name: lineRef, type: string, required: false, constraints: "the line the result is about when the rule is per line; added" }
      - { name: citedSources, type: list<CitedSource>, required: true, min: 1 }
    relationships:
      - { to: CitedSource, cardinality: "1 to 1..n", direction: owns }

  - name: CitedSource
    owner: U14
    description: A document and page that a correct explanation of an exception must cite.
    identifier: "documentId + page"
    attributes:
      - { name: documentId, type: string, required: true, references: FixtureDocument.documentId }
      - { name: page, type: integer, required: true, min: 1 }

  - name: PermissionRecord
    owner: U14 (file data/fixtures/permissions.md, committed)
    description: One line per redacted real document, proving written permission exists without holding anything from the document. The document itself lives only in the private storage (BR5.1).
    identifier: label
    attributes:
      - { name: label, type: string, required: true, unique: true, constraints: "a neutral label such as real-001; never a customer name, buyer name or file name taken from the document" }
      - { name: contentHash, type: hash, required: true, constraints: "hash of the redacted document as stored" }
      - { name: permissionDate, type: date, required: true, constraints: "the date of the design partner's written permission" }
      - { name: state, type: enum, required: true, allowed: [active, deleted], default: active }
      - { name: deletedOn, type: date, required: false, constraints: "required when state is deleted" }
      - { name: deletionReason, type: enum, required: false, allowed: [permission-withdrawn, retention-ended, redaction-defect, project-ended], constraints: "required when state is deleted" }
    constraints:
      - "no other attribute is allowed: no partner name, no file name, no sender, no amounts, no excerpts, no storage path (BR5.4)"
      - "the written permission itself is kept by the central controller outside the repository; this record only states its date"
```

## Human-readable summary

| Entity | What it is | Where it lives |
|---|---|---|
| FixtureIndex | list of all packs with review state | `data/fixtures/packs/INDEX.yaml` |
| FixturePack | one invented invoice case (3 to 5 files plus ground truth) | `data/fixtures/packs/<packId>/` |
| FixtureDocument | one invented file | inside its pack folder |
| GroundTruth | the person's statement of expected values, exceptions and abstentions | `ground-truth.yaml` in the pack folder |
| ExpectedValue, ExpectedException, CitedSource | parts of the ground truth | inside `ground-truth.yaml` |
| PermissionRecord | proof-of-permission line for a redacted real document | `data/fixtures/permissions.md` (the documents are not in the repository) |

Ownership: every entity is owned by U14. U15 (evaluation harness) reads packs and ground truth and owns nothing here. No entity is owned by a backend component, so no tenant data or workspace identifier appears (NFR1 does not apply to these files).

## Refinements to confirm

These go beyond C10 and are additive; the central controller approves them because C10 is a shared contract.

- `reviewState`, `reviewedBy`, `reviewedOn`, `reviewedHash` on the pack (recorded in `INDEX.yaml`, not in `ground-truth.yaml`, so C10's ground-truth shape is unchanged). Origin: [Q3].
- `lineRef` on an expected exception for per-line rules. Without it two line-level exceptions of one rule cannot be told apart.
- `INDEX.yaml` itself: C10 lists no index file.

## Sources

- `contract-summary.md` C9 (extraction schema, money-affecting fields) and C10 (fixture pack format); `requirements.md` FR14.1, FR14.2, FR14.4, FR4.2 to FR4.5, FR6.2 to FR6.4, FR8.6; `unit-of-work.md` U14 definition.
- [Q1] pack location, [Q2] pack set, [Q3] sign-off by a person with a `reviewedBy` field, [Q4] private storage and permission register, all in `functional-design-questions.md`.
- U1 `functional-spec.md` "Field keys" for the fieldKey pattern.

## Assumptions & Open Questions

- [assumption] The review state and hash live in `INDEX.yaml` so that a ground-truth file stays exactly as C10 defines it; if the controller prefers them inside `ground-truth.yaml`, the shape changes additively.
- [assumption] `documentId` is the file name inside the pack folder, so ground truth and harness agree without a database id.
- Open: the exact C9 field names for delivery and receipt line fields (`deliveredQuantity`, `receivedQuantity`) are used here as C9 lists them; U5 confirms how it names the `role` part of the key for delivery and receipt documents.
