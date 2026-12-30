# Package 8: assistant evaluation and reviewer study

**Status: deferred by D-028, 27 December 2026.** The merchant-specific assistant test is frozen. No reviewer result is ever invented. Nothing here is to be built until the owner reopens it. The text below is kept as approved under D-027. Before: waits for package 4, named people and the owner's provider approval. Runs beside package 7, on one plain page, as release plan 11.2 allows. **Authority:** D-017, D-027, [the stage 6 plan](s6-case-assistant.md), [steps for people](s6-human-verification.md). **Every provider call needs the owner's separate yes. Only synthetic cases are sent.**

| | |
|---|---|
| **Task ID** | WP-8 |
| **Branch, owner** | `local/s10-assistant-test`, the owner with local Claude Code. Results and records only; no application code |
| **Starts from** | Private `main` after package 4 is merged |
| **Stage** | 6 |
| **Rows** | S10, FA-23, FA-44, LC-11 |
| **Needs first** | Package 4. The names of the case author, the checker and two reviewers. Provider approval, with the tier and zero data retention chosen |

## 1. Work, in order

| # | Item | Done when |
|---|---|---|
| 1 | **Check the drafted material.** A person checks the 16 development cases and 30 attack texts | The checking sheet is complete and signed with a name and date |
| 2 | **Write the 32 locked cases,** apart from the prompt. By a person, or by a separate session that never sees the prompt or the model's answers. Not by a model from the same maker as the one under test | The set is complete, checked by a person, and frozen with its hash |
| 3 | **Freeze the pass rules** before any locked call | Their hash is recorded. No rule changes afterwards |
| 4 | **LC-11, first call,** on development cases only, after the owner's yes | The request is accepted by the provider. `system_fingerprint` is saved. Spending stays inside the approved limit |
| 5 | **Development runs** | Prompt changes happen here only. The free tier allows about 40 to 50 cases a day, by estimate |
| 6 | **The locked run, once** | All 32 cases and the attack set. Never repeated, whatever it shows |
| 7 | **FA-44, the reviewer study.** Two named reviewers, blind to which version they see | Two complete sheets. Time to decide, agreement, wrongly held orders, missed orders |
| 8 | **Publish** | The result is published, pass or fail, as a signal from two people and not as proof. The assistant ships only if every frozen rule passed, and only on the owner's decision |

## 2. If people cannot be found

The model test is cut, as release plan 11.6 allows. The brief route keeps serving the template (FA-43). FA-23 stays Conditional with that reason. Nothing is invented in place of a reviewer.

## 3. Allowed files

`experiments/assistant_cases/` (cases and sheets), new result files under `docs/results/`, `docs/phases/s6-case-assistant.md`, `docs/phases/s6-human-verification.md`, and, last, `docs/PROGRESS.md` and `docs/REQUIREMENTS.md`.

## 4. Out of scope

Any case that is not synthetic. Test Mode payment facts, unless the owner has allowed them. Tuning after the locked run. Tools, chat or an agent. Turning the assistant on in the desk.

## 5. Checks

```text
python scripts/check_docs.py
python scripts/run_tests.py --public
```

No key, case answer or reviewer's private detail is committed.

## 6. Hand-back

`docs/REQUIREMENTS.md`: S10 and FA-44 to "Done", with the result named plainly. LC-11 passed or failed. Edit it and `docs/PROGRESS.md` last.
