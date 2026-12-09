# Units Generation Questions

Inputs: the 11 components and 9 case states from Domain Design (`components.md`, `decisions.md`), the requirements, and the screens S1-S11 from Refined Mockups. The first Unit follows the walking-skeleton practice: the thinnest working end-to-end slice (sign in, upload a case, extract, one deterministic check, one approval).

## Q1. [Granularity] How many Units (separate pieces of work) should the MVP be split into?

- A. About 15 fine Units, mostly one per component, each one bounded task for one worker (recommended: most parallel, smallest reviews, clearest ownership)
- B. About 9 medium Units, pairing related components (fewer hand-offs, but each Unit is larger and parallel work is limited)
- X. Other (please specify)

[Answer]: A

## Q2. [Deployment] How should the backend components be deployed?

- A. One backend application (modular, components as separate code modules) plus a separate frontend application (recommended: needs one shared transactional store for audit-with-action, ADR-011; simplest to run and test)
- B. Several backend services, one per group of components (more independent, but breaks the shared-transaction rule and adds network failure modes)
- X. Other (please specify)

[Answer]: A

## Q3. [Skeleton] Where does the walking skeleton stop?

- A. It runs the full path with AI extraction of one clean PDF, one deterministic check and an Owner approval, with the send going to a local test mailbox, not a real mail provider (recommended: proves the whole path without sending real email)
- B. It uses manual value entry (AI off) and no email at all (smaller, but does not prove extraction or sending)
- X. Other (please specify)

[Answer]: A
