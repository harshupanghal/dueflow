# DueFlow MVP: Accessibility Checklist

Target: WCAG 2.1 AA; all core flows operable by keyboard alone [Q3]. Core flows: sign in, create case, upload, review and confirm values, run checks, create draft, request and give approval.

| # | Check | How verified |
|---|---|---|
| A1 | Every interactive element reachable and operable by keyboard; no keyboard traps except dialogs that return focus | automated test plus manual keyboard pass of each core flow |
| A2 | Visible focus indicator on every focusable element | automated and visual check |
| A3 | Text contrast 4.5:1; large text and UI components 3:1 | automated contrast check on tokens |
| A4 | Status is never conveyed by color alone (chips carry text and icon) | manual review of every chip |
| A5 | All form fields have visible labels, errors are text tied to the field and announced | automated and manual |
| A6 | Headings, landmarks and tab roles are correct; one h1 per page | automated |
| A7 | Dialogs: role, label, focus trap, Esc closes, focus returns | component test |
| A8 | Toasts and warnings use live regions at the right politeness | component test |
| A9 | Two-pane review: documented keys to move between values and panes; source highlight has a text equivalent | manual |
| A10 | Content reflows at 320 px width without horizontal scroll (except source document pages, which can scroll) | manual at phone width |
| A11 | Design goal (not an AA gate): touch targets about 44 px on phone | visual check |
| A12 | Time limits: session timeout warns before expiry and lets the user extend within the absolute session limit (NFR2) | manual |
| A13 | Images and file previews have text alternatives or a text-only fallback | manual |

Screen-reader testing is not a gate for the MVP (Q3 A); it is recommended as a later check.

## Sources

- [Q3], `requirements.md` NFR11, `interaction-spec.md`.

## Assumptions & Open Questions

None.
