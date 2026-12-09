# Golden set: invented invoice packs (U14)

Ten invented packs, each with 3 to 5 synthetic documents and a `ground-truth.yaml`. Every document says
`SYNTHETIC SAMPLE - NOT A REAL DOCUMENT`; every identifier is a reserved fake form. No real document,
customer, bank detail or personal data is here, and none may be added (see
`docs/quality/real-documents-procedure.md`).

## State of the packs

Every pack is `review-pending` in `INDEX.yaml`, with no `reviewedBy`. The documents and ground truth were
drafted by the generator from the pack definitions; a named person must check each expected value, each
expected exception and each cited page against the documents and then record `reviewedBy`, `reviewedOn` and
`reviewedHash` (the pack hash, see `backend/fixture_checks/review.py`). Until then the evaluation harness
(U15) counts no pack as usable. `writtenBy: person` in a ground-truth file is the value contract C10 allows;
it becomes true when that person signs off.

## Regenerate

```bash
backend/.venv/bin/python data/fixtures/packs/tools/generate.py --out data/fixtures/packs
```

Needs the backend environment with the `fixtures` extra (`bash scripts/verify.sh` stage 3 installs it). The
output is byte-identical on one machine with the pinned packages. A reviewed pack is bound to the committed
bytes: regenerating changes nothing unless a person commits the new files and reviews them again.

## Files

- `INDEX.yaml`: the list of packs, each with its documents and their hashes, the ground-truth hash and its
  review state. Harness uploads come from the document list only, never from the ground truth.
- `<pack-id>/`: the documents and `ground-truth.yaml`.
- `tools/`: the generator (not part of the running application).

## Notes for the reviewer

- Hindi means Devanagari text (shaped with HarfBuzz) in descriptions, names and email text; all digits are Latin.
  Latin text uses the PDF built-in Helvetica (the committed Noto Sans Devanagari file has no Latin letters).
- `pk07/invoice.pdf` is a scanned (image-only) PDF; `pk03/grn.png` is an image whose GRN number is stained
  out on purpose (`receipt.grnNumber` is an expected abstention).
- `pk10/po-lines.csv` repeats the PO lines; its values are not separate ground-truth fields.
- Where a quantity or price differs between PO and invoice, the line total and the totals differ too; those
  consequences are listed as expected exceptions (pk02, pk10), beyond the rows of the catalogue table.
