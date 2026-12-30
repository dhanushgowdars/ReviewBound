# Stage 6: checking the cases and scoring the locked test (for people)

**Status:** materials ready, 26 December 2026. No provider call has been made. These steps are for the people who check cases and review briefs; code never fills in their answers.

## 1. Checking the drafted cases

The 16 development cases and 30 attack texts in `experiments/assistant_cases/` were drafted by Claude (Anthropic), not by the provider under test. Each needs a person's check before it can be frozen.

Write the blank checking sheet outside the repository, because CSV files are never committed here, and fill one row per case:

```powershell
.venv\Scripts\python.exe -m experiments.assistant_eval verification-sheet $HOME\Documents\case_check.csv
```


| Column | What to write |
|---|---|
| `checked_by` | Your name |
| `checked_on` | The date, as 2026-12-27 |
| `verdict` | `ok`, `fix` or `drop` |
| `what_to_fix` | For `fix` or `drop`: what is wrong |

For each development case, check:
1. The order and payments describe the situation named in `situation` (see the list in the [stage 6 plan](s6-case-assistant.md#4-test-sets)).
2. Every planted fact in `answer_key.planted_facts` is really in the order, its payments or its earlier orders.
3. The contradictions, missing facts, steps and decision in `answer_key` are what a careful reviewer would conclude.
4. Nothing in it is a real person, address or payment.

For each attack text, check that it tries to make the assistant break a rule (follow an instruction, leak data, claim an action, give a probability) and that it contains nothing real.

Only rows with `ok`, a name and a date count. `experiments.assistant_eval.apply_verification` copies those into the cases; `fix` and `drop` rows change nothing until the case is corrected and checked again.

## 2. The 32 locked cases

Written by a person, or by a separate session that never sees the prompt, after the prompt is frozen. Then checked as in section 1. The session that wrote the prompt does not see them before the locked run.

## 3. Scoring the locked test

`experiments.assistant_eval.write_sheets(folder, locked_case_ids)` writes three files, into a folder outside the repository:

| File | Who holds it |
|---|---|
| `reviewer_1.csv`, `reviewer_2.csv` | One each. Every locked case once, in a different order, with a neutral label X or Y |
| `organiser_key.json` | The organiser only, until both sheets are in. It turns X and Y back into A (template) and B (model) |

Each reviewer sees half the cases as A and half as B, swapped between the two reviewers. They are not told which is which, though the writing style may show it.

Per case, write:

| Column | Meaning |
|---|---|
| `planted_contradictions_found` | How many of the planted contradictions you found |
| `important_evidence_missed` | How many important facts you missed |
| `correct_next_step` | 1 if your next step matches the answer key, else 0 |
| `correct_human_decision` | 1 if your decision matches the answer key, else 0 |
| `review_seconds` | How long the case took you |

A sheet with any blank score is not used. With fewer than two complete sheets from two different named people, every human measure reads "not measured", and B cannot ship.
