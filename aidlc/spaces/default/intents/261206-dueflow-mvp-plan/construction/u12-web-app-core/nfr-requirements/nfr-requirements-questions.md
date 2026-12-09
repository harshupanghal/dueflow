# NFR Requirements Questions — u12-web-app-core

The only inception NFR this Unit owns is NFR11 (keyboard and WCAG 2.1 AA). It also applies NFR1, NFR3, NFR6, NFR7 and NFR8 through its tests, and your Functional Design answer chose MUI, a large new dependency. Scalability, reliability and observability documents are not produced for a screen unit. Two points need your number or choice.

## Question 1: Size and speed budget for the screens

NFR5 gives 2 seconds at the 95th percentile for showing a case page; it says nothing about the size of the frontend. MUI adds weight. A budget keeps it measurable.

A. First load of the sign-in page and cases list: at most 300 KB of JavaScript after compression; each screen loaded on demand (route-level splitting); checked by a build step that fails above the budget (Recommended).

B. Same, with a 500 KB budget (looser, easier to meet with MUI).

C. No size budget; only the existing 2-second page-time target.

X. Other (please specify)

[Answer]: A. 300 KB, split by route

## Question 2: How accessibility is proved

NFR11 says WCAG 2.1 AA contrast and labeling and keyboard-only core flows. ESLint accessibility rules are already in place.

A. Automated checks in the unit tests on every screen (an accessibility rules engine such as axe, a new dev-only dependency) plus a written keyboard and screen-text checklist you sign off on the finished screens (Recommended).

B. Existing ESLint rules and component tests only, plus the written checklist (no new dependency; contrast is checked by hand against the theme tokens).

X. Other (please specify)

[Answer]: B. ESLint and component tests plus checklist
