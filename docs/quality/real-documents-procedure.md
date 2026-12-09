# Procedure for redacted real documents

Status: written by the Code Generation stage of U14 for approval by the central controller. No real
document may be accepted before the central controller has approved this file (BR5.8) and has completed the
open items in "Before the first real document".

This procedure covers the rare case where a design partner allows a redacted real invoice document to be used
to test DueFlow. The golden set of invented packs in `data/fixtures/packs/` stays the default for development,
CI and every automated test (BR5.5). Real documents never replace it.

## 1. Ownership and approvals

- Owner of the storage, the register and this procedure: the central controller.
- Who may approve access to the private storage: the central controller only.
- Design partner contact for permission and withdrawal: recorded by the central controller in the private
  storage, never in the repository.
- Who answers to the design partner for any problem with a real document: the central controller.

## 2. Written permission (before anything is copied or opened)

The central controller holds the design partner's written permission outside the repository. The permission
must name:

1. the document set it covers, and its purpose (evaluating DueFlow's extraction and checks);
2. that evaluation uses a hosted AI provider, and which provider;
3. the retention period (section 6);
4. who may withdraw the permission and how.

Without a permission that names all four, the document is not accepted, copied or opened. A register row is
added only after the permission is held (BR5.1, NFR3.5).

## 3. Redaction and the second-person check

1. Remove or replace, in the document image or text itself and not only by covering it: GSTIN, PAN, names of
   people, phone numbers, email addresses and bank details (BR5.2, NFR3.4).
2. A second named person, who did not do the redaction, checks that none remains.
3. Both names and the date are recorded in the private storage record, not in the repository.
4. If either step is missing, the document is not stored.

## 4. Private storage

The storage product and location are chosen by the central controller. It must provide all of the following
(BR5.4, NFR3.3):

- access only for named people approved by the central controller, read only, with no export;
- encryption at rest and in transit for every transfer;
- an access record of who, when and why, which holds no document content;
- review of the access record by the central controller at least monthly;
- no copy in the Git repository, a developer's working directory, an issue, a chat, a CI artifact, a log or a
  backup that unauthorized people can read.

The document's ground truth is written and signed off by a person like any other pack (BR5.7) and is held in
the private storage with the document. Only the label, content hash and permission date reach the repository.

## 5. Using a real document

Evaluation on real documents is a separate, manual run started by an approved person inside the private
environment (BR5.5, NFR3.6). It reads documents from the private storage in place, through the harness
setting for the pack folder, and writes only aggregate scores: counts and percentages, with no field value,
excerpt or file name. Results are kept apart from the golden-set results and never replace them. CI has no
credentials for the private storage and no CI job names its location (NFR3.7).

The CI test `test_ci_configuration_pins_the_pack_root_and_never_names_the_private_storage` fails if a CI
configuration sets a pack-root setting to anything other than `data/fixtures/packs`, or mentions the storage
location variable. Until the central controller chooses the storage, the variable name is the placeholder
`REAL_DOCUMENTS_STORAGE_LOCATION`; it is replaced by the real name before the first real document.

## 6. Register (`data/fixtures/permissions.md`)

One row per real document, with exactly these columns and nothing else: `label` (`real-001`, `real-002`, ...,
never a customer, buyer or file name), `content hash` (SHA-256 of the redacted document as stored),
`permission date`, `state` (`active` or `deleted`), `deletion date`, `deletion reason`. A test fails on any
other column, text or value, and on any tracked file whose hash equals a registered hash (BR5.3).

## 7. Retention and deletion

Working retention period (to be confirmed by the central controller): until the earliest of the partner
withdrawing permission, 12 months after the permission date, or 90 days after MVP acceptance (BR5.6).

- Event-driven triggers (permission withdrawn, redaction defect found, project ended, 90 days after MVP
  acceptance) are acted on when they happen. On receiving one, the controller opens a deletion entry in the
  private storage's access record with its due date (trigger date plus 5 working days) and starts deletion
  at once (NFR13.1).
- Securely delete: remove the storage object and all its versions; destroy the per-object encryption key where
  the storage supports it; expire or purge backups that hold it on the same schedule; the controller confirms
  in writing (NFR13.2).
- Set the register row to `deleted` with the deletion date and one reason: `permission-withdrawn`,
  `retention-ended`, `redaction-defect` or `project-ended`. A `deleted` row never goes back to `active`; a
  document that returns is a new record with a new label and a new permission.
- Backstop: the controller reviews the access record and the register at least monthly. The review lists
  rows past 12 months, past a stated trigger, or past a due date, and records the review date and result. Each
  overdue row is escalated to the controller and noted in the access record, never silently extended (NFR13.3).
- The test run also checks the register against today's date: it warns for a row within 30 days of its 12-month
  date and fails for a row past it.

## 8. Suspected leak (NFR3.8)

If a real document, a hash of one, or a partner name is found anywhere it should not be:

1. Stop using the item.
2. Tell the central controller the same working day.
3. Remove it from the place it was found. If it was committed, the central controller rewrites history; a
   worker never does.
4. Also remove it from forks, local clones, open pull request diffs and branches, CI caches and artifacts,
   and any log or chat where it was pasted, and ask each holder to confirm.
5. Record a `deleted` register row if it was a registered document, or an incident entry in the access record
   if it was not.
6. Inform the design partner as the permission requires.
7. Add a check that would have caught it.

## Before the first real document

The central controller completes these first (they are open items, not decided here):

- approve this procedure;
- choose the private storage product and location, and replace the placeholder variable name;
- confirm the retention values in section 7 (12 months, 90 days after MVP acceptance, 5 working days);
- name the first approved readers.

## Sources

`functional-design/rules.md` BR5.1 to BR5.8, `nfr-design/security-design.md` (layers 1 to 8, retention,
deletion and incidents), `nfr-requirements/security-requirements.md` NFR3.3 to NFR3.8 and NFR13.1 to NFR13.3.
