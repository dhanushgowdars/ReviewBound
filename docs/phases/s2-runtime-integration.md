# Stage 1: A0 and N3 runtime (S2)

**Status:** complete and ready. **This is the next implementation task.** It starts after the S0 pull request is merged and the owner says go.
**Owner:** Claude Duet writes the code. The real-file checks run on the owner's computer: [checklist](s2-n3-local-checks.md).
**Authority:** D-012, D-014, D-016, D-019, D-022, D-023. **Covers:** B1.3, FA-03, FA-08, and the script for LC-1. **Size:** 1.5 to 2.5 agent hours.

## 1. Goal

The product can load either A0 or N3 through one small, strict loader. It refuses mixed parts and unsuitable data **before** it loads anything. Then real files prove that both models give their recorded scores.

**N3 is still not active.** No route, screen or replay may use it after this task.

## 2. What exists

| Part | State |
|---|---|
| `api/model_runtime.py`, `FrozenModelRuntime` | A0. Checks its files and code, then loads. Used by `pipeline/prepare_replay.py` |
| `core/n3_features.py` | N3's 38 inputs, one second at a time or as a batch |
| `core/n3_package.py` | `verify_package(folder, approved_n3())` checks every byte, then encodes and scores |
| `scripts/n3_package.py` | The owner's commands for the real files |

So the loader is mostly joining. **Do not write a second check, hash list or feature calculator.**

## 3. Two pull requests

### Part 1: parity script

Branch `duet/s2-parity-script`. It unblocks LC-1 early.

- Add `scripts/n3_parity.py` with one command, `features`, as the [checklist, section 3](s2-n3-local-checks.md#3-b11-lc-1) describes: checks A and B, one second at a time, bounded memory.
- Add tests on invented payments, reusing the fixtures of the N3 package tests. One value changed on purpose must make it fail and name the column.
- It never prints a payment ID, row, amount or score.

### Part 2: loader and compatibility check

Branch `duet/s2-model-loader`, from `main` after part 1 is merged.

| # | Must do |
|---|---|
| 1 | Know exactly two models, A0 and N3, in one fixed table in code. No registry, no plugin, no setting that adds a model |
| 2 | Each entry states: name, version, feature version, accepted data source, currency label, amounts accepted, and how it is verified |
| 3 | The caller says which model it wants, and which source and feature version its data has. **All three must match before any file is opened** |
| 4 | A0 loads through `FrozenModelRuntime`, unchanged. N3 loads only through `verify_package` with `approved_n3()` |
| 5 | Both give the same small interface: names, versions, hashes and `score(vectors)` |
| 6 | Only the historical dataset is accepted. Merchant, synthetic and Test Mode data are refused for both models |
| 7 | A refusal has a fixed code and one plain sentence, such as: "No trained model is available for this payment. It has not been trained on this type of data." It never names a path or a hash |
| 8 | Never fall back. If N3 is refused or fails, nothing is scored |
| 9 | An amount N3 does not accept (D-023) is refused with a code and a count. A0's behaviour stays as it is |
| 10 | Reasons for N3 are B1.4. Until then the loader says N3 has none, instead of giving A0's |
| 11 | Add the command `loader` to `scripts/n3_parity.py` for LC-5: through the loader, A0 and N3 must each give their recorded M4B score digest for the 115,790 payments of days 102 to 140 |

**Suggested place:** one new module, `core/model_catalog.py` for the table and the compatibility check, and a small loader in `api/`. Another layout is fine if A0's file stays unchanged.

## 4. Files

| May change | Must not change |
|---|---|
| New: `core/model_catalog.py`, one loader module in `api/`, `scripts/n3_parity.py`, their tests | `core/features.py`, `core/n3_features.py`, `core/n3_package.py`, `core/review_policy.py` |
| `docs/phases/s2-n3-local-checks.md`, only commands and expected lines | `api/model_runtime.py`, `pipeline/`, `experiments/` |
| `docs/REQUIREMENTS.md`, `PROGRESS.md`, release plan status | Contracts, `DECISIONS.md`, frozen evidence, `api/routes/`, `api/schemas.py`, `web/`, migrations, `requirements.txt` |

If one of the protected files must change, **stop and ask.** Several are checked by hash.

## 5. Not in this task

- Activating N3, a switch, or any route, replay, reason or screen for it (B1.4, B1.5, B1.7: stage 7).
- The final-test command or rehearsal (stage 2).
- Merchant code, TB fixes, frontend.
- Training, dataset download, private files, M4B rerun, or anything after day 140.

## 6. Tests

Write failing tests first. Use invented models and payments.

| Must be shown | How |
|---|---|
| A0 behaves as before | The same invented vectors give identical scores with and without the loader |
| N3 is only the approved package | A synthetic package is accepted only by a test-only entry, and never as N3 |
| Mixed parts are refused | A0 with feature version 2, N3 with version 1, A0's folder as N3, N3's folder as A0 |
| Refused **before** loading | For every wrong source, version and name, no model file is opened and neither `joblib` nor LightGBM is called |
| No fallback | N3 refused or failing gives no score at all |
| Amounts | Missing accepted. Negative, not finite and more than six decimals refused for N3, with a count |
| Not active | No route, replay or script other than `n3_parity.py` imports the loader |
| Messages | No path, hash, ID or amount appears |

```text
python scripts/check_docs.py
python scripts/run_tests.py --public
```

## 7. Accepted when

1. Sections 3 and 6 hold, and CI passes on each final commit.
2. `git diff` shows no protected file.
3. Each pull request has the handoff note, with the exact laptop commands and expected lines.
4. The owner has approved and merged both. Status is then **Merged**.
5. LC-1 to LC-5 pass on the owner's computer. Only then is stage 1 **Verified**, and stage 2 may start.

**If a laptop check fails:** stop stage 2. Report which column or digest differs. Do not change a hash, a contract or a test to make it pass.

## 8. Text to paste into Duet

```text
Task: stage 1, S2, part 1 only: the N3 parity script.
Work in dhanushgowdars/ReviewBound-dev.

1. Fetch main. Report its full commit and its latest CI result. Stop if CI is not green,
   if docs/phases/s2-runtime-integration.md is not on main (S0 is then not merged),
   or if the active-work table in docs/PROGRESS.md shows S2 already started.
2. Read AGENTS.md, docs/DUET_HANDOVER.md section 7, docs/phases/s2-runtime-integration.md
   and docs/phases/s2-n3-local-checks.md in full.
3. Create duet/s2-parity-script from that commit. In the active-work table, close the S0 row
   and fill in the S2 row. In docs/REQUIREMENTS.md, set S0 to Done.
4. Do part 1 as section 3 describes, failing tests first. Change no protected file.
5. Commit as the repository owner, as in the commits already on main. No tool credits.
6. Push the branch by name, open a pull request with the handoff note, and wait for CI.
7. Report the commit, pull request, tests, changed files and the laptop commands. Then stop.

Do not merge. Do not start part 2 or any other step. No dataset, private file, training,
final-period data, N3 activation, Razorpay call, LLM call, secret or deployment.
If a rule and this task disagree, stop and ask.
```

**For part 2,** after part 1 is merged, use the same text with "part 2 only: the loader and compatibility check", the branch `duet/s2-model-loader`, and without closing the S0 row.
