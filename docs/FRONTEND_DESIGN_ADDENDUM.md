# Frontend design addendum: Concept D

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](README.md).

**Status: accepted by the project owner, 29 December 2026** ([D-029](DECISIONS.md#d-029-concept-d-and-the-frontend-acceptance-contract)). It extends the frontend specification of 4 December 2026 and changes no API contract. The task is [WP-7](phases/wp07-desk-frontend.md). What each screen must cover is in the [coverage register](FRONTEND_COVERAGE.md).

The pictures below show the accepted design prototypes, which ran on an isolated stand-in server. No part of that server is in the product, which uses the real API only.

| Entry | Workspace | Debrief | Policy Lab | Research |
|---|---|---|---|---|
| ![Entry](design/concept-d-1-product-entry.webp) | ![Workspace](design/concept-d-2-investigation-workspace.webp) | ![Debrief](design/concept-d-3-debrief.webp) | ![Policy Lab](design/concept-d-4-policy-lab.webp) | ![Research](design/concept-d-5-research-evidence.webp) |

## 1. Identity

One idea carries every screen: many payments come in, few can be reviewed, and each selected one shows its evidence.

| Part | Rule |
|---|---|
| Ink | `#0b1230`, `#111b42`, `#1a2658`, `#2b3a78`. The entry, the menu and the decision panel |
| Surfaces | `#e9edf6` page, `#f4f6fb` quiet block, white sheet, `#e0e5f0` line |
| Coral | Raised the score, or needs attention. Text `#c03a1c`, fill `#f2694a` |
| Teal | Lowered the score, or passed. Text `#0a7180`, fill `#1d9fac` |
| Research colours | N3 coral, A0 ink, amount rule grey. Always with a direct label |
| Gradient | Only on line-work: the stream, the seal, the outcome slip |
| Type | Mona Sans Variable, one family. Numbers in tables are aligned |
| Logo | A solid R with a round lens and a coral handle ([file](design/logo-mark.svg)) |
| Icons | Phosphor, imported one by one |
| Motion | Motion, for a change the person caused or a first drawing of a chart. Nothing loops |

## 2. Shell

- **Entry** (`/lab`): its own dark page with a top menu. Built in part 5.1. It has its own footer menu with all five screens.
- **All other screens**: a narrow menu at the left with Start, Review, Debrief, Policy Lab and Research. Five equal items at the top on a phone.
- A data label sits above every sheet.
- A long sheet has a sticky section menu that follows the scroll position. On a phone it shows that more sections follow.

## 3. Screens

| Screen | Address | Parts |
|---|---|---|
| Entry | `/lab` | Stream with Intake, Ranking, Review capacity and Selected cases. Preview. How a decision is locked. Research, with achievements and both failed limits side by side |
| Workspace | `/lab/practice` | Queue, investigation, decision panel. Both side panels collapse. Sections: Overview, Score analysis, Behaviour, Transaction facts, Audit |
| Debrief | `/lab/debrief` | Four capacities, reviewed and missed cases, decision history, audit evidence, start again |
| Policy Lab | `/lab/policy` | Four capacities for A0 and the amount rule with intervals. Review economics from the user's own numbers |
| Research | `/evidence` | Held-out result, N3 against A0, development results, behaviour rules, methodology, what it does not show, sources |

## 4. Rules for what is shown

1. **Selected is not reviewed.** Selected, Decided and Revealed are three separate counts.
2. **Order is not a score.** Where height or position shows order, the screen says so.
3. **Charts are exact.** Flow width, bar length and circle area follow the values, with no minimum size.
4. **Missing or never recorded.** "Missing": this source keeps the field, but it is empty for this payment. "Never recorded": this source does not keep the field for any payment. They have different icons, colours and words.
5. **A decision is only a record.** The panel says it does not contact anyone or change the payment.
6. **Decision before outcome.** The server refuses the outcome, the debrief and the missed cases until they are due. The page neither holds nor requests an outcome before that.
7. **Both failures stay visible**, on the entry and on Research, with the limit and the interval end that missed it.
8. **Amount rule wording:** "The amount rule ranks a payment higher the larger it is compared with the earlier average for the same card group. Without earlier payments it uses the amount alone. It is a fixed comparison, not a trained model." Source: `core/rules.py`, `amount-relative-v1`.
9. **Held-out and development figures never share a table.**
10. Transactions, research figures, outcomes, receipts and success messages come from API answers. None is typed into a screen.

## 5. Refinements added on acceptance

| # | Refinement | Part |
|---:|---|---|
| 1 | Slightly smaller headings on the internal analytics screens | 5.0 sets the sizes. Each part checks its screen |
| 2 | A visible on and off switch for keyboard shortcuts | 5.2, where the shortcuts act |
| 3 | Better section navigation on a phone, and controls that are easy to find | 5.0 builds the shared section menu. Each part uses it |
| 4 | Check typography, spacing, alignment, contrast, focus and motion | Every part |
| 5 | Changing the capacity in a preview is clearly not the practice session, which is fixed at 1% | 5.1 and 5.2 |
| 6 | Research improvements are counts of labelled fraud cases found. Never money, never savings | 5.1 and 5.5 |
| 7 | Every quantitative visual uses data the API really gives. Where only totals or examples exist, no single payment's position is invented | Every part. See section 6 |
| 8 | A short visual methodology on Research: dataset, time order, point-in-time features, model experiments, review policy, evaluation. Approved publishable facts only. No new backend service | 5.5 |

## 6. Differences between the prototype and the API data

| Visual | What the API gives | Rule for the product |
|---|---|---|
| Entry stream of 200 payments, with the selected amounts and points | No list of the 200 payments. The selected cases only after the demo starts | The lines are an illustration and say so. **Changed 29 December 2026 by the owner:** approved publishable examples may be used "for illustrative graphics where necessary, with explicit labels". The product draws the demo's own invented payments, made by `scripts/entry_examples.py`, labelled "Example", with no outcome in the file. Research figures still come only from the API |
| Debrief grid at the other three capacities | Totals for each capacity, at most three examples for each group, and the missed cases with rank | A square is marked only when its rank is in an answer. Otherwise the counts are shown, not positions |

## 7. Data labels

| Source | Words |
|---|---|
| Synthetic | The `context` the API sends ("Synthetic demo: invented payments"), then "Every payment and outcome is invented" |
| Historical review | "Historical replay", then that A0 ranks it, a research baseline that did not meet the acceptance limits |
| Policy Lab | "Historical research and your assumptions", then "Kept in separate sections" |
| Research | "Historical research", then "A public, anonymised dataset. Not the demo" |
| Test Mode | "Razorpay Test Mode", then "No real money" |

A synthetic view never says IEEE-CIS, LightGBM, historical or fraud.

## 8. Motion

| Moment | Does |
|---|---|
| Stream, on load and on a new capacity | Payments find their rank |
| Score flow, when first seen | Each part joins the total |
| Menu | The marker moves to the chosen screen |
| Record | Progress moves, and the receipt appears |
| Reveal | The seal opens into the outcome slip |
| Next payment | The case changes. The sheet returns to the top, and focus goes to the amount |

With reduced motion, every state changes at once and nothing is lost.

## 9. Sizes

1440 x 900, 390 x 844, 320 px wide, and 200% zoom. Also looked at: 1280 x 720. Wide tables scroll inside their own frame on a phone.

## 10. Accepted design decisions

| # | Design question | Decision |
|---:|---|---|
| 1 | Menu at the top or left? | **Left**, narrow. On top on a phone |
| 2 | Does "Evidence" mean research, with Test Mode renamed? | **Yes.** The menu says "Research", and the address stays `/evidence`. The other page is "Test Mode" |
| 3 | Where does Test Mode go? | **Outside the main menu**, as a small link, only when its route answers. Its own redesign is step 7, which has the lowest priority |
| 4 | Does one chart and one calculator replace all four tabs? | **Yes, in public.** In the private set-up the old release and cost scenario stay reachable in a closed "Full release" block |
| 5 | Words for P10? | **"False positives per 1,000"**. In the demo: "unnecessary reviews" |
| 6 | Run Summary: own page or part of the Debrief? | **Part of the Debrief** |
| 7 | Are the addresses right? | **Yes.** The old address `/` leads to `/lab` |
| 8 | One pull request for each part? | **One for each part,** 5.0 to 5.5 |
| 9 | Does `GET /replays/{id}/events` stay unused? | **Yes.** No screen needs it |

## 11. The historical run

The prototypes did not draw it. Each part builds its share on the real API.

| # | Rule | Part |
|---:|---|---|
| 1 | Open a prepared run. Hidden, or explained, where the demo set-up answers 404 | 5.1 |
| 2 | Play the run forward, with the safe recovery of an unknown result | 5.2 |
| 3 | The queue shows places and pages. Not one square for each of thousands of payments | 5.2 |
| 4 | The score is a "ranking score" with at most three decimals. Never points, never a percent sign. If `explanation` is null: "No saved explanation for this run" | 5.2 |
| 5 | "This masked card group", not "this card" | 5.2 |
| 6 | "Recorded in the dataset as fraud" or "not fraud" | 5.2 |
| 7 | The summary of an unfinished run, and missed cases in pages of 20. A full run has 4,009 | 5.3 |

## 12. Unchanged behaviour

The design changes none of the following: every backend contract, the reveal lock on the server, one key for each write, the "Not sure it was saved" check before any repeat, session isolation and page limits. There is no merchant screen: the merchant desk stays frozen.

## 13. Packages

Checked on 29 December 2026. None has an install script, and `npm audit` reports no known problem in them.

| Package | Version | Licence | Use |
|---|---|---|---|
| `motion` | 15.0.3 | MIT | Transitions |
| `@fontsource-variable/mona-sans` | 6.0.1 | OFL-1.1 | The typeface, served by the site itself |
| `@phosphor-icons/react` | 2.1.10 | MIT | Icons |
