# Performance Requirements — u12-web-app-core

**Collaborator:** aidlc-architect-agent

Scope: the browser screens S1–S4a and S9–S11. Every requirement inherits an inception NFR ID and adds a sub-number. Scalability, reliability and observability documents are not produced for a screen unit.

## Targets

| ID | Requirement | Pass/fail check |
|----|-------------|-----------------|
| NFR5.3 | First load of the sign-in page and the cases list downloads at most 300 KB of JavaScript after compression. Each screen group (Documents, Timeline, Settings, Audit log, Case actions dialogs) is loaded on demand by route, not in the first load ([Q1] A). | A build step measures the compressed size of the entry chunk and the chunks for those two screens and fails above 300 KB. The budget is not raised to make a build pass; a miss is surfaced to the central controller. |
| NFR5.4 | Showing the cases list or a case page: the screen shows its loading state within 100 ms of navigation and the data within the 2-second 95th-percentile target of NFR5 for a case with 10 files, when the API answers within its own target (U1 NFR5.2). | Component test with a mock server that delays: loading state present at first paint; data shown when the mock answers. The full browser time is measured with the finished app and reported, not asserted in unit tests. |
| NFR5.5 | The interface sends one request per user action. Status polling (extraction job, reply classification) runs every 2 seconds, stops when the status is final or the person leaves the tab, and never runs more than one poll per job at a time. | Test with fake timers: polling stops at a final status and on leaving the tab; no overlapping requests. |
| NFR5.6 | Lists load a page at a time with the API cursor; a list screen never loads more than one page before the person asks for more. | Test: Load more is the only trigger for a second request. |
| NFR5.7 | Upload does not block the screen: files go in one multipart request, the page stays usable, and each file's result shows when the response arrives; the interface adds no file-size limit of its own beyond showing the stated limits. | Test: controls other than the upload stay enabled while the request is pending. |

## What cannot be proved by unit tests

Real network time, the effect of MUI on first paint on a slow phone, and the 2-second page time with a real backend can only be measured on the finished app. U12 reports them from a manual run at Build and Test and does not assert them in unit tests.

## Sources

- `requirements.md` NFR5; `functional-spec.md` W6, W8, W10; `nfr-requirements-questions.md` [Q1] A.
- U1 `performance-requirements.md` NFR5.2 for the API-side target.

## Assumptions & Open Questions

- [Q1] The 300 KB budget was chosen by the person, with MUI as the component library.
- [assumption] Compressed size is measured as gzip size of the built chunks.
- [assumption] The 2-second polling interval is set here; it may change in Code Generation only with a note to the central controller.
