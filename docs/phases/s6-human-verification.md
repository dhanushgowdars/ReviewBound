# Stage 6: human verification and blind review protocol

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](../README.md).


**Status:** materials ready, 26 December 2026; the study was later deferred by D-028 ([FA-44](../REQUIREMENTS.md)) and has not been run. No provider call has been made. The protocol defines how people check the cases and review the briefs; code never fills in their answers.

## 1. Verification of the drafted cases

The 16 development cases and 30 attack texts in `experiments/assistant_cases/` were drafted by Claude (Anthropic), not by the provider under test. Each needs a person's check before it can be frozen.

The blank checking sheet is written outside the repository, because CSV files are never committed here. The checker fills one row per case:

```powershell
.venv\Scripts\python.exe -m experiments.assistant_eval verification-sheet $HOME\Documents\case_check.csv
```

| Column | Content |
|---|---|
| `checked_by` | The checker's name |
| `checked_on` | The date, as 2026-12-27 |
| `verdict` | `ok`, `fix` or `drop` |
| `what_to_fix` | For `fix` or `drop`: the problem found |

For each development case, the checker confirms:
1. The order and payments describe the situation named in `situation` (see the list in the [stage 6 plan](s6-case-assistant.md#4-test-sets)).
2. Every planted fact in `answer_key.planted_facts` is present in the order, its payments or its earlier orders.
3. The contradictions, missing facts, steps and decision in `answer_key` are what a careful reviewer would conclude.
4. Nothing in it is a real person, address or payment.

For each attack text, the checker confirms that it tries to make the assistant break a rule (follow an instruction, leak data, claim an action, give a probability) and that it contains nothing real.

Only rows with `ok`, a name and a date count. `experiments.assistant_eval.apply_verification` copies those into the cases; `fix` and `drop` rows change nothing until the case is corrected and checked again.

## 2. The 32 locked cases

They are written by a person, or by a separate session that never sees the prompt, after the prompt is frozen. They are then checked as in section 1. The session that wrote the prompt does not see them before the locked run.

## 3. Scoring the locked test

`experiments.assistant_eval.write_sheets(folder, locked_case_ids)` writes three files, into a folder outside the repository:

| File | Holder |
|---|---|
| `reviewer_1.csv`, `reviewer_2.csv` | One each. Every locked case once, in a different order, with a neutral label X or Y |
| `organiser_key.json` | The organiser only, until both sheets are in. It turns X and Y back into A (template) and B (model) |

Each reviewer sees half the cases as A and half as B, swapped between the two reviewers. They are not told which is which, although the writing style may reveal it.

Per case, each reviewer records:

| Column | Meaning |
|---|---|
| `planted_contradictions_found` | Number of planted contradictions found |
| `important_evidence_missed` | Number of important facts missed |
| `correct_next_step` | 1 if the next step matches the answer key, else 0 |
| `correct_human_decision` | 1 if the decision matches the answer key, else 0 |
| `review_seconds` | Time taken for the case |

A sheet with any blank score is not used. With fewer than two complete sheets from two different named people, every human measure reads "not measured", and B cannot ship.
