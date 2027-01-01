# T1 frontend audit

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](../README.md).

**Date:** 23 December 2026. **Scope:** the four screens with real saved replays, before any redesign. No interface code was changed in T1.

**How it was checked:** every screen was captured at 1440×900, 390×844, 320×800 and 720×450 (the layout a 1440×900 window has at 200% zoom). Images were inspected visually. A script measured overflow, text size, contrast and control size. Keyboard order was tested at 1440×900.

**Images:** screens with totals only are in `t1-2026-12-23/`. Screens that show individual dataset rows stay in the ignored local folder `artifacts/t1_screenshots/`, because this repository is public. Recreate all of them with `web/scripts/capture_screens.mjs`.

## Verified behaviour

- The decision, reveal, refresh, restart and completion flows work with real data.
- Every control tested by keyboard has a visible 3px focus outline. Arrow keys and Enter open cases.
- No page scrolls sideways at any tested size.
- The white and blue look, frame, navigation and four screens are consistent.
- No page errors. The only console message was the expected 404 for an unknown replay ID.

## Findings tracker

This table is the single place where these findings are tracked. **Status** may change to "Verified" only after the listed check has been seen in a real browser, with the date and screenshot added. A passing unit test is not enough. At T2a, which changed no screen, every finding was **Open**. The Status column gives the later state.

Unless a row says otherwise, "checked at all sizes" means 1440×900, 390×844, 320 px wide and 200% zoom.

**Severity:** High blocks or misleads a user. Medium is a visible defect. Low is polish.

### Bugs

| ID | Severity | Screen | Finding and evidence | Task | Done when | Status |
| --- | --- | --- | --- | --- | --- | --- |
| B1 | High | Investigations | On a phone, opening a case appears to do nothing. At 390 px the user stays near 1,070 px and the case starts at 2,349 px. | T2c | Opening a case at 390 and 320 px brings its heading into view and moves focus to it. Going back returns to the same queue item. | **Closed, 30 December 2026.** Seen in a real browser (part 5.2, and again in step 6), then accepted by the owner (D-030). |
| B2 | High | Missed cases | 100 cases are listed, each repeating model details and hashes: 28,754 px on desktop, 79,497 px on a phone. | T4 | Shared details appear once. A page holds at most 20 compact rows and stays under 3,000 px on desktop and 6,000 px at 390 px. | **Open in one part.** Met: shared details once, 20 rows for each page (part 5.3). Not met as written: the finished debrief of the real run, which now holds the missed cases with every other section, is 4,145 px on desktop and 7,986 px at 390 px. Its section menu leads straight to them. Known limit of this release (D-030) |
| B3 | High | Policy Lab, Evaluation details | Text, intervals and columns run past the edge on a phone and cannot be reached. | T5 | At 390 and 320 px no text or control is cut off. Wide tables scroll inside their own frame and can be scrolled by keyboard. | **Closed, 30 December 2026.** Seen in a real browser (part 5.4, and again in step 6), then accepted by the owner (D-030). |
| B4 | Medium | Investigations, completed run | "Released cases" shows "Loading…" forever, because the queue is never requested. | T4 | A completed run shows its real count, or an error with a retry. | **Closed, 30 December 2026.** Seen in a real browser (part 5.3, and again in step 6), then accepted by the owner (D-030). |
| B5 | Medium | Run Summary | A completed run still offers "Continue reviewing". | T4 | The button for a completed run names what it opens. | **Closed, 30 December 2026.** Seen in a real browser (part 5.3, and again in step 6), then accepted by the owner (D-030). |
| B6 | Medium | Missed cases | The score badge stretches into a large empty circle. | T4 | The badge keeps its text height at all sizes. | **Closed, 30 December 2026.** Seen in a real browser (part 5.3, and again in step 6), then accepted by the owner (D-030). |
| B7 | High | Case, Missed cases, Methodology | Hashes and IDs are almost invisible: contrast 1.47 to 1.62. | T3a (case), T4 (missed cases), T5 (Methodology) | Measured contrast is at least 4.5 on each screen. | **Closed, 30 December 2026.** Seen in a real browser (part 5.2 to 5.4, and again in step 6), then accepted by the owner (D-030). |
| B8 | High | Policy Lab, Evaluation details | "Historical amount coverage" is almost invisible: contrast 1.56. | T5 | Measured contrast is at least 4.5. | **Closed, 30 December 2026.** Seen in a real browser (part 5.4, and again in step 6), then accepted by the owner (D-030). |
| B9 | Medium | Entry, Policy Lab | The "Resume" step and "Methodology" tab are clipped at 320 px. | T2c (entry), T5 (tab) | Both are fully visible, or clearly scrollable, at 320 px. | **Closed, 30 December 2026.** Seen in a real browser (part 5.1, 5.4, and again in step 6), then accepted by the owner (D-030). |
| B10 | Medium | All four | Muted labels are slightly too light: contrast 4.24 to 4.47. | T2c (shared colours), rechecked in T7 | No text below 4.5 in `layout-report.json` on any screen. | **Closed, 30 December 2026.** Seen in a real browser (part 5.1 to 5.5, and again in step 6), then accepted by the owner (D-030). |
| B11 | High | Entry, Case | Two buttons are announced differently from what they show. "Open prepared run" and "Change run" are announced as "Open replay". "Reveal recorded outcome" is announced as "Reveal historical outcome". Voice-control users cannot say what they see. **Missed by the first audit; added in T2a from the code.** | T2c (open), T3a (reveal) | The accessible name contains the visible text of every button, checked in the browser's accessibility tree. Tests use the new names. | **Closed, 30 December 2026.** Seen in a real browser (part 5.1, 5.2, and again in step 6), then accepted by the owner (D-030). |
| B12 | High | Case | The decision form needs far too much scrolling. "Save decision" is at 5,459 px at 390 px, about 3,100 px below the case heading, and at 4,225 px at 200% zoom. | T3a | At 390 px the form is reachable in one action from the case heading. On desktop it stays in view while the evidence scrolls. | **Closed, 30 December 2026.** Seen in a real browser (part 5.2, and again in step 6), then accepted by the owner (D-030). |

### Polish

| ID | Severity | Screen | Finding | Task | Done when | Status |
| --- | --- | --- | --- | --- | --- | --- |
| P1 | Medium | Case | Raw facts come before reasons, and reasons use names such as "masked-attribute history proxy: prior_count". | T3a | Plain reasons come first. Raw names are one level down. | **Closed, 30 December 2026.** Seen in a real browser (part 5.2, and again in step 6), then accepted by the owner (D-030). |
| P2 | Low | Case | Empty cells in the facts grid show as a grey block. | T3a | No empty block at any size. | **Closed, 30 December 2026.** Seen in a real browser (part 5.2, and again in step 6), then accepted by the owner (D-030). |
| P3 | Medium | Case, queue, missed cases | Times are raw seconds, such as "88,89,193", and number grouping depends on the computer's region. | T3a (case, queue), T4 (missed cases) | Times read as day and clock time. Every number uses one fixed format. | **Closed, 30 December 2026.** Seen in a real browser (part 5.2, 5.3, and again in step 6), then accepted by the owner (D-030). |
| P4 | Low | Case, Run Summary | Saved times are raw, such as `2026-11-29T13:54:53.960870Z`. | T3a (case), T4 (summary) | Times are readable and do not break mid-value. | **Closed, 30 December 2026.** Seen in a real browser (part 5.2, 5.3, and again in step 6), then accepted by the owner (D-030). |
| P5 | Medium | All four | System wording: "events persisted", "durable cursor", "smoke", "trusted scope". | T2c (entry, queue), T3a (case), T4 (summary), T5 (Policy Lab, Evidence) | Each screen's text can be understood without project knowledge. | **Closed, 30 December 2026.** Seen in a real browser (part 5.1 to 5.5, and again in step 6), then accepted by the owner (D-030). |
| P6 | Low | Policy Lab | "95% interval -4.528–-3.696" is hard to read. | T5 | Intervals use "to". | **Closed, 30 December 2026.** Seen in a real browser (part 5.4, and again in step 6), then accepted by the owner (D-030). |
| P7 | Low | All four | A pale strip shows above and below the grey background. | T2c | The background fills the page at all sizes. | **Closed, 30 December 2026.** Seen in a real browser (part 5.1, and again in step 6), then accepted by the owner (D-030). |
| P8 | Medium | Investigations | "Advance one event" and "Review next released case" compete as equal buttons. | T2c | One primary action is visible at a time. | **Closed, 30 December 2026.** Seen in a real browser (part 5.2, and again in step 6), then accepted by the owner (D-030). |
| P9 | Low | All four | Some text is 11.2 to 11.8 px. The specification's minimum is 12. | T2c (shared sizes), rechecked in T7 | No text below 12 px in `layout-report.json`. | **Closed, 30 December 2026.** Seen in a real browser (part 5.5, and again in step 6), then accepted by the owner (D-030). The smallest size in the styles is 12 px; the browser check allowed 11.5. |
| P10 | Medium | Policy Lab | "477 fewer unnecessary reviews" claims more than a 0 label proves. | T5 | It says "false positives". | **Closed, 30 December 2026.** Seen in a real browser (part 5.4, and again in step 6), then accepted by the owner (D-030). |

### By task

| Task | Findings |
| --- | --- |
| T2a, T2b | None. No interface work. T2b added the API these fixes will use: [DEMO_API.md](../DEMO_API.md). |
| T2c | B1, B9 (entry), B10, B11 (open), P5 (entry, queue), P7, P8, P9 |
| T3a | B7 (case), B11 (reveal), B12, P1, P2, P3 (case, queue), P4 (case), P5 (case) |
| T4 | B2, B4, B5, B6, B7 (missed cases), P3 (missed cases), P4 (summary), P5 (summary) |
| T5 | B3, B7 (Methodology), B8, B9 (tab), P5 (Policy Lab, Evidence), P6, P10 |
| T7 | Final recheck of all, including B10 and P9 |

## Planned features not yet present

- One-click demo instead of a pasted ID: T2c.
- Outcome of each decision, and missed cases at other budgets: T4.
- Best simple model (384) in Policy Lab: T5.
- Next undecided case across pages: T3b.
- Evidence has no real receipts, because their temporary database no longer exists. The empty message is accurate but does not say what would appear there.

## Not covered

Screen readers, other browsers than Edge, real phones, and Policy Lab scenario errors beyond the existing tests.
