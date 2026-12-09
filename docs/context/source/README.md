# Source document: DueFlow project brief

The original proposal, `DueFlow_FDE_Project_Brief.docx`, is **intentionally not stored in Git**.

| Item | Value |
|---|---|
| File name | `DueFlow_FDE_Project_Brief.docx` |
| SHA-256 | `0b991e0609444828abb24f3f77d58f138ccfdc33f7e619ff236463a2e1d7cd92` |
| Size | 65,605 bytes |
| Expected locations | `docs/context/source/` and `aidlc/spaces/default/knowledge/documents/` (identical copies) |

## Why it is excluded

It is the original business proposal in a binary format. The project owner decided on 2026-12-09 to keep binary originals out of the repository.

## What is committed instead

- `docs/context/PROJECT_BRIEF.md`: the brief converted to Markdown. This is the context the project instructions point to.
- `aidlc/spaces/default/knowledge/documentkb/01a24bf8-5858-7140-a1c7-a90043f8ce6d/content.md`: the text extracted from the original, which AI-DLC agents cite.

## If you need the original

Ask the project owner for the file and check it against the SHA-256 above before relying on it. Place it at both paths above. Do not commit it.

## Effect on the AI-DLC document catalog

The catalog records in `aidlc/spaces/default/knowledge/documentkb/` still name the original by path and SHA-256. On a fresh checkout the original is absent, so AI-DLC's `knowledge sync` is expected to report that source as missing. The extracted text stays usable. The catalog files are not edited because they are AI-DLC records.
