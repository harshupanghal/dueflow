# DueFlow MVP: Design System Mapping

No brand assets or existing design system exist. The component library is chosen with the stack in the ADRs; this file defines the needed components and tokens so any accessible library can be mapped to them.

## Tokens (initial)

| Token | Value | Use |
|---|---|---|
| Font | system sans-serif; 16 px base | all text |
| Spacing scale | 4, 8, 12, 16, 24, 32 px | layout |
| Color roles | neutral surface, primary action, success, warning, danger, info | roles only; hex values set with the library |
| Status chips | Unconfirmed (warning), Confirmed (success), Corrected (info), Unresolved (danger), Stale (warning) | always text plus icon, never color alone |
| Contrast | text 4.5:1, large text and UI parts 3:1 | WCAG 2.1 AA |
| Breakpoints | 600 and 1024 px | responsive rules |

## Components

| Component | Used on | Notes |
|---|---|---|
| App shell with nav | all | top bar on phone, side nav on desktop |
| Data table / card list | Cases, Approvals, Audit log, Users | table on desktop, cards on phone |
| Tabs | Case page, Settings | scrollable on phone |
| File drop zone with per-file rows | Documents | shows progress and reasons |
| Value row with status chip and confidence | Review values | selectable |
| Source viewer (PDF page, image, text) with highlight | Review values | keyboard page navigation, text fallback |
| Rich-text-free text editor | Drafts | plain text only in the MVP |
| Warning banner | Checks, Approvals | role alert, persistent until resolved |
| Dialog (confirm, destructive) | delete, remove user, send | focus trap |
| Toast | success feedback | also in a live region |
| Form fields with inline errors | sign in, case, contacts | labels always visible |

## Mapping rule

Every screen element in `mockups.md` maps to a component above; a new component needs a note here before it is built.

## Sources

- `mockups.md`, `interaction-spec.md`, `requirements.md` NFR11.

## Assumptions & Open Questions

- Open: library and theming approach (ADR). Candidate families only; none approved.
- Open: brand name, logo and colors (none exist; "DueFlow" is a working name per the brief).
