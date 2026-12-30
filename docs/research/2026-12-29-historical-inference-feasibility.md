# Can the product score historical payments itself? A read-only assessment

**29 December 2026.** Asked for by the owner. Only code and documents at `d761a09` were read. Nothing was run, opened or built: no model file, no dataset, no protected label. It proposes; it decides nothing.

## Short answer

Yes, on the private set-up. Most of it is already built and proven. For the public product it is not recommended. For the frontend, the honest and cheap step is to say clearly that A0 scored these payments offline, and with which version.

## How a historical score is made today

1. `pipeline/prepare_replay.py` reads the dataset files and checks their hashes before it opens any model file.
2. `core/features.py` builds 16 inputs in time order: 12 fields of the payment and 4 history values of its masked groups.
3. The checked loader (`api/model_loader.py`, `core/model_catalog.py`) loads exactly A0, or refuses.
4. The scores, the daily 1% list and the explanations are saved in PostgreSQL.
5. The web API reads saved scores only. It never opens a model file. That was a design choice of phase 3, and tests hold it.

So a historical case shows a real model result. It was computed before the run was opened, not at the click.

## What limits it

| Limit | Meaning |
|---|---|
| D-016 | A0 and N3 score only the historical dataset. Never demo, merchant or Test Mode payments |
| Acceptance | A0 missed the acceptance limits. A new score is research, not an approved live prediction |
| Saved inputs | A payment's row keeps the 12 fields. All 16 inputs are kept only for a selected case with a saved explanation. Read from the code, not tested |
| Two encoding files | D-011 accepts two recorded preprocessor files. A new scoring run must say which one it used |
| Private files | The dataset and the model are not in Git and may not be published (`docs/DATA_ACCESS.md`) |

## Options

| | Option | Size | Needs | View |
|---|---|---|---|---|
| a | Show the saved score with its source: "Scored offline by A0", version, "ranking score" | Small | Nothing new | **Recommended, in part 5.2** |
| b | A read-only script that scores a prepared run again and prints only how many scores agree | Small | A task, and a rule for the preprocessor hash | Only if wanted. `scripts/a0_replay_check.py full` already gave 115,790 of 115,790 equal scores |
| c | A private API route that scores one saved historical payment | Medium | A contract change and the owner's approval | Not before the release |
| d | Public scoring in the hosted product | Large | Publishing a restricted model or data | Not recommended |

**Time already measured:** a short replay is prepared in about 21 seconds, a full one in about 74 to 84 seconds, and 62 explanations in about 20 seconds ([PROGRESS](../PROGRESS.md)).

## Not checked

Memory and time of one single score in the API process, and whether the saved explanation inputs alone give the same score again.
