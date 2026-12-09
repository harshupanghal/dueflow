# Functional Design Questions — u12-web-app-core

Unit: screens S1–S4a and S9–S11 (sign in and sign up, cases list, new case, documents, case actions, timeline, settings, audit log), global states, responsive behaviour, keyboard and WCAG checks. Everything else about these screens is already settled in `mockups.md`, `interaction-spec.md`, `design-system-mapping.md`, `requirements.md` (FR1–FR5, FR11–FR13, FR15, NFR11) and contract C1. These four questions are the points those files leave open.

## Question 1: Building the interface components

`design-system-mapping.md` lists the components needed (tables and cards, tabs, dialogs, drop zone, banners, toasts, form fields) and leaves the library open. The frontend today has React, React Router and a small `Field` component, and no UI library. Dialogs need a focus trap and Escape handling, tabs need arrow-key navigation, both for NFR11.

A. Own small components on plain CSS (with the browser's built-in dialog element for dialogs), no new dependency (Recommended). More code to write and test, but no new package to audit, and the list in `design-system-mapping.md` is short.

B. Add a headless accessible library (for example Radix UI) for dialogs, tabs and menus, styled with own CSS. Less accessibility code to write, one new dependency family to audit.

C. Add a full component library (for example MUI). Fastest screens, largest dependency, theming to fit tokens, heavier bundle.

X. Other (please specify)

[Answer]: C. Full component library (MUI)

## Question 2: How screens load and refresh server data

The existing client has a `useAction` hook for writes. The screens in this unit need lists (cases, users, contacts, audit log, timeline) that must be fresh after a write.

A. Keep the small own hook layer on the existing client: each screen loads its data, shows loading, empty and error states, and loads again after a successful write (Recommended). No new dependency.

B. Add TanStack Query for caching and automatic refresh. Less hand-written loading code, one new dependency, and one more thing to keep within the rule that the interface never decides state.

X. Other (please specify)

[Answer]: A. Own small hook layer on the existing client

## Question 3: Language of the interface

The brief covers Hindi invoice text for extraction, but the interaction spec says nothing about the language of the screens.

A. English only for the MVP; all text written in the components (Recommended).

B. English only, but every user-facing string kept in one string table so a translation can be added later. Small extra effort now.

X. Other (please specify)

[Answer]: A. English only

## Question 4: What an Accounts executive sees of Owner-only screens

Approvals, Settings and the Audit log are Owner-only. The case actions menu already shows Owner-only items disabled with the reason "Owner only".

A. Hide the Approvals, Settings and Audit log entries from the navigation for an Accounts executive; opening the address directly shows a plain "Owner only" page with a link back to Cases (Recommended). The backend still refuses the calls.

B. Show the entries disabled with "Owner only", the same as the case actions menu.

X. Other (please specify)

[Answer]: A. Hide from navigation; direct address shows an 'Owner only' page
