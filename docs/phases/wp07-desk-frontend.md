# Step 5: investigation frontend

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](../README.md).


**Status: the lab contract is frozen at `a29c3de` (confirmed by the project owner, 28 December 2026). The [design addendum](../FRONTEND_DESIGN_ADDENDUM.md) was accepted by the owner on 29 December 2026 (D-029). Part 5.0 is merged. Part 5.1 is accepted and merged (`a9889de`). Part 5.2 is accepted and merged (`2fcbf63`). Parts 5.3, 5.4 and 5.5 are merged (pull requests 40 to 42), and the owner accepted the complete frontend on 30 December 2026 (D-030). This task is closed. The owner allowed 5.3, 5.4, 5.5 and step 6 to follow each other without a stop between them (29 December 2026);** the entry gates are listed in [PROGRESS](../PROGRESS.md). **Authority:** D-028, [release plan 11.10](../V1_RELEASE_PLAN.md#1110-correction-of-27-december-2026-d-028), and the [T1 audit](../research/2026-12-23-t1-frontend-audit.md#findings-tracker) for the 22 findings. Prepared API answers in tests.

| | |
|---|---|
| **Task ID** | WP-7, in parts 5.0 to 5.5 |
| **Branches, owners** | One `duet/s5-…` branch for each part, one at a time. The cloud AI agent, or the local AI agent (Claude Code) when the owner asks for it (D-029). Browser checks: the owner or the local AI agent, recorded on `local/s5-browser-checks` (documents only) |
| **Starts from** | Private `main` after the freeze. Each part starts after the part before it is merged |
| **Step** | 5 of D-028 |
| **Rows** | FA-21, FA-04, FA-14, FA-27, FA-28, FA-29, the screens of S1, S6, S11 and S12, findings B1 to B12 and P1 to P10 |
| **Needs first** | Steps 1 to 4. The freeze. The design addendum, accepted by the owner |

## 1. Before any part: the design addendum

The frontend specification of 4 December 2026 is the starting point again. A short addendum, accepted by the owner before part 5.0, covers what it lacks: the shell, the Evidence screen, the three data labels of release plan 11.10, and the four screen sizes. It is a document, not a screen.

**Accepted 29 December 2026:** [FRONTEND_DESIGN_ADDENDUM.md](../FRONTEND_DESIGN_ADDENDUM.md). It holds the owner's eight refinements and the part each belongs to. **Every part also updates the [coverage register](../FRONTEND_COVERAGE.md)** and records its hours there.

## 2. Parts, in order

The existing components are kept and improved: `ReplayQueue`, `CasePanel`, `ContributionList`, `DecisionForm`, `OutcomePanel`, `MissedCases`, `RunSummary`, `PolicyLab`. None is rewritten from scratch.

| Part | Branch | Screen | Done when |
|---|---|---|---|
| 5.0 | `duet/s5-shell` | Shell: addresses, navigation, design tokens, the two sources, the data label | One stylesheet system replaces the stacked palettes. Every existing screen still works |
| 5.1 | `duet/s5-entry` | Lab entry | The S1 findings stay closed in the new look |
| 5.2 | `duet/s5-practice` | Practice: queue, case, reasons, evidence brief, decision, reveal | Reasons come before raw facts. The decision form needs little scrolling. Findings B7 (case), B11 (reveal), B12, P1 to P5 for this screen |
| 5.3 | `duet/s5-debrief` | Debrief and missed cases | A few examples and totals, and the four-budget comparison. Findings B2, B4, B5, B6, B7, P3, P4, P5 for this screen |
| 5.4 | `duet/s5-policy` | Policy Lab with the cost calculator | One chart and one calculator. Findings B3, B7, B8, B9, P5, P6, P10 |
| 5.5 | `duet/s5-evidence` | Evidence | Built from committed result files only. The held-out table shows both failures. A0 is the historical research baseline. N3 is evaluated and not adopted |

## 3. For every part

- Unit tests and a browser test with prepared answers, added to the CI browser run.
- Keyboard use throughout, visible focus, and labels that say what a control does.
- **The data label on every view:** historical, synthetic, or Razorpay Test Mode. A synthetic view never says IEEE-CIS, LightGBM or fraud. A historical view names A0 as a research baseline that did not meet the acceptance limits.
- No chat box, no chance of fraud, no claim of savings.
- **A finding is closed only after it is seen in a real browser.** The owner or the local AI agent checks each part at all four sizes and by keyboard. Screens with real dataset rows stay out of Git.

## 4. Allowed files

`web/` only, plus the CI browser-test line in `.github/workflows/ci.yml` when a part adds a test file. **Added for 5.1 (owner's message of 29 December 2026, labelled examples):** `scripts/entry_examples.py` and `tests/test_entry_examples.py`, which make and check the example payments; and the name of the start button in `README.md` and `scripts/local_app.py`. Last: `docs/PROGRESS.md`, `docs/REQUIREMENTS.md` and `docs/FRONTEND_COVERAGE.md`. **New packages, approved in D-029:** the three of addendum section 13, at those exact versions.

## 5. Out of scope

Any change to an API answer: after the freeze that is its own pull request (release plan 11.4). Desk screens: sign in, queue, case, decision, refund, orders, results. N3 screens (B1.4, B1.5). Hosting.

## 6. Checks

```text
npm run typecheck
npm test
npm run build
npx playwright test
```

run in `web/`, and `python scripts/check_docs.py` at the top.

## 7. Completion records

Each part: its findings marked "Closed in a real browser" with the date, only after the browser check.

---

## Superseded specification (D-027)

**Superseded by the text above.** The original scope and acceptance criteria are retained so that deferred work can be reopened without being specified again. Names and wording were edited for publication; where the two texts differ, the text above applies.

**Package 7: the desk and lab screens**

**Status: waits for the contract freeze and the design specification.** **Authority:** D-024 point 4, D-027, [release plan 11.9](../V1_RELEASE_PLAN.md#119-amendment-of-27-december-2026-d-027), and the [T1 audit](../research/2026-12-23-t1-frontend-audit.md#findings-tracker) for the 22 findings. Synthetic API answers in tests.

| | |
|---|---|
| **Task ID** | WP-7, in parts WP-7.0 to WP-7.8 |
| **Branches, owners** | One `duet/s9-…` branch for each part, the cloud AI agent, one at a time. Browser checks: the owner with the local AI agent, recorded on `local/s9-browser-checks` (documents only) |
| **Starts from** | Private `main` after the freeze. Each part starts after the part before it is merged |
| **Stage** | 9 |
| **Rows** | FA-21, FA-04, FA-14, FA-27, FA-28, FA-29, S1, S6, S11 (on A0), S12, findings B1 to B12 and P1 to P10 |
| **Needs first** | Package 5 and the freeze. The design specification, accepted by the owner |

### 1. Before any screen: the design specification

Written by the local AI agent while packages 2 to 5 run. It replaces the frontend specification of 4 December 2026 for the desk. It fixes the layout, typeface, colours, spacing, table and form patterns, the wording rules of `docs/MERCHANT_API.md` section 3, and the four screen sizes. It is a document, not a screen.

### 2. Parts, in order

| Part | Branch | Screen | Done when |
|---|---|---|---|
| 7.0 | `duet/s9-shell` | Shell: addresses, left rail, design tokens, API client, session handling. Screen 1, sign in | Any 401 leads to sign in. One stylesheet system replaces the stacked palettes. The old screens still work |
| 7.1 | `duet/s9-queue` | Screen 2, queue | The four lists, the capacity line, and "not checked today" shown apart. No polling that keeps a session alive |
| 7.2 | `duet/s9-case` | Screen 3, case | Evidence with source and age, the lock timer, lock lost, order changed, the brief as a labelled draft, notes shown as quotes |
| 7.3 | `duet/s9-decision-refund` | Screen 4, decision and refund | A reason is required. A refusal on old facts is explained. The refund dialog needs the amount typed again and shows every state, with "not sent" unless sending is on |
| 7.4 | `duet/s9-orders` | Screen 5, orders and history | Versions, payment events, decisions, outcomes. The old Test Mode page is removed |
| 7.5 | `duet/s9-results` | Screen 6, results | "Your results" and "Your assumptions" kept apart. No savings |
| 7.6 | `duet/s9-evidence` | Screen 7, evidence | Built from committed result files only. The held-out table shows both failures. A0 is the baseline, N3 is "evaluated, not adopted" |
| 7.7 | `duet/s9-lab-entry-practice` | Screens 8 and 9 | The S1 and S6 findings closed |
| 7.8 | `duet/s9-lab-debrief-policy` | Screens 10 and 11 | The S11 (on A0) and S12 findings closed. One chart and one calculator |

### 3. For every part

- Unit tests and a browser test with synthetic API answers, added to the CI browser run.
- Keyboard use throughout, visible focus, and labels that say what a control does.
- The data label on every page: historical research, synthetic, Test Mode, or your assumptions.
- No chat box, no fraud score, no probability, no claim of savings.
- **A finding is closed only after it is seen in a real browser.** The owner or the local AI agent checks each part at all four sizes and by keyboard, and records it with screenshots.

### 4. Allowed files

`web/` only, plus the CI browser-test line in `.github/workflows/ci.yml` when a part adds a test file. Last: `docs/PROGRESS.md` and `docs/REQUIREMENTS.md`.

### 5. Out of scope

Any change to an API answer: that is a contract change with its own pull request (release plan 11.4). N3 screens (B1.4, B1.5). Hosting.

### 6. Checks

```text
npm run typecheck
npm test
npm run build
npx playwright test
```

run in `web/`, and `python scripts/check_docs.py` at the top.

### 7. Completion records

Each part: its findings marked "Closed in a real browser" with the date, only after the browser check.
