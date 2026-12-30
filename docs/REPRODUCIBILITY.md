# Checking and repeating the work

27 December 2026, updated 30 December 2026. Three levels, from easiest to hardest.

| You have | You can |
|---|---|
| **This repository only** | Run the public tests, redraw the charts, read all evidence |
| **The dataset too** | Rebuild the inputs. Training again needs the owner's approval |
| **The private files too** | Check every saved model and score against its hash |

## 1. Setup

Python 3.14.7 and the exact versions in [`requirements.txt`](../requirements.txt): LightGBM 4.6.0, scikit-learn 1.9.1, numpy 2.5.5, scipy 1.18.1. Setup steps are in the [README](../README.md#run-it).

## 2. With the repository only

**Run the app.** One command, from a clean copy with no private files and no keys, after installing Python packages (`pip install -r requirements.txt`) with Node.js 24 and Docker present:

```powershell
.venv\Scripts\python.exe scripts/local_app.py demo
```

It starts PostgreSQL in Docker, creates and fills the `reviewbound_demo` database with 200 invented payments, installs the website's locked packages if they are missing, starts the API and website, checks the demo through the website, and prints the address to open. Press Start reviewing there.

- **Safe to repeat.** A second run finds the database, data and packages already there and changes nothing.
- **Touches only `reviewbound_demo`.** Both of the API's databases point at it, so no other database is created or changed, and historical routes answer 404 by design.
- **Without Docker,** set `REVIEWBOUND_LOCAL_POSTGRES_URL` to an admin connection string for a PostgreSQL you already run. CI does this with its throwaway server and then runs the whole demo in a browser (`demo-browser` job).
- **If Docker is not running,** the command says so and changes nothing. Open Docker Desktop, wait until it is running, and run the same command again.
- **A second copy on one computer** shares the first copy's Docker database but writes its own password. The command says so at once. Copy the first copy's `.env.local`, or use `REVIEWBOUND_LOCAL_POSTGRES_URL`. Never commit that file.
- **To start over,** `scripts/local_app.py setup-demo --replace` rebuilds the demo database and removes every saved demo record.

**Check the work.**

```powershell
.venv\Scripts\python.exe scripts/run_tests.py --public
```

```powershell
.venv\Scripts\python.exe docs/research/evidence/charts.py
```

```powershell
.venv\Scripts\python.exe -m experiments rehearse
```

The first needs PostgreSQL. The last one follows the experiment plan with invented payments.

### Browser tests on the demo

The tests start about ten demos, more than one visitor may start in a minute. So raise the limits in the terminal **before** starting the demo:

```powershell
$env:REVIEWBOUND_DEMO_MAX_STARTS_PER_ADDRESS_PER_MINUTE = "60"; $env:REVIEWBOUND_DEMO_MAX_STARTS_PER_ADDRESS_PER_HOUR = "200"
```

They use Microsoft Edge. Without Edge, run `npx playwright install chromium` in `web/` and set `REVIEWBOUND_BROWSER_CHANNEL` to `chromium`.

## Replay history with the trained model

**Optional, and never needed for the demo.** It shows the real historical journey: A0's saved scores on days 102 and 103, 6,267 payments. They are **development days**. Nothing seen in it is a held-out result.

**On the owner's computer,** the replays are already prepared, in the private container `reviewbound-p3-postgres`, which must be running:

```powershell
.venv\Scripts\python.exe scripts/local_app.py setup
.venv\Scripts\python.exe scripts/local_app.py import-historical
.venv\Scripts\python.exe scripts/local_app.py run
```

The command prints each replay ID. Open it on the first page, under **Open a prepared historical run**.

**With only the dataset,** the inputs and the model must be rebuilt first:

1. Accept the competition's rules in your own Kaggle account, and put `train_transaction.csv` and `train_identity.csv` in `data/raw/` ([data access](DATA_ACCESS.md)). Do not share them or anything made from single rows.
2. Check them: `python scripts/inspect_dataset.py --transactions data/raw/train_transaction.csv --identity data/raw/train_identity.csv --output data/processed/inventory.json`. The hashes must equal the [data inventory](DATA_INVENTORY.md).
3. Train the phase 1 and phase 2 models, each at its own commit ([section 4](#4-training-again)). This makes the `artifacts/` folder.
4. Run `scripts/local_app.py setup`. It makes an empty, ready database called `reviewbound_app`. Then prepare a replay in it:

```powershell
.venv\Scripts\python.exe -m pipeline.prepare_replay --database-url YOUR_DATABASE_URL --replay-key my-replay --kind smoke --start-day 102 --end-day 103 --expected-events 6267 --transactions data/raw/train_transaction.csv --identity data/raw/train_identity.csv --artifacts artifacts/p2_t2_lightgbm_full
```

**Expect strict checks.** The loader accepts A0 only if every file has its recorded hash. On another computer the same training may give other bytes, and then the loader refuses. That is on purpose. **This path was never tried from a public copy on another computer.**

## 3. With the private files

These train nothing and do not open the final period.

| Command | Checks |
|---|---|
| `python docs/research/evidence/inventory.py` | 377 fits, every file hash, and the published totals |
| `python docs/research/m4-model-selection/p010.py` | The old preprocessor, byte for byte |
| `python docs/research/m4-model-selection/evidence.py` | The table used to choose N3 |
| `python docs/research/m3c1-seed-stability/analyse.py` | The five-seed tables |
| `python scripts/a0_replay_check.py full` | The product's own replay with A0, days 102 to 140: 115,790 scores, time order, the daily queues and the 1% list, against M4B's frozen record. It needs PostgreSQL, about 1 GB of free temporary space and about 80 seconds |
| `python scripts/a0_replay_check.py smoke` | Days 102 and 103: later payments change nothing, an interrupted run leaves nothing, a repeat changes nothing, and the saved reasons |
| `python scripts/investigation_check.py --database reviewbound_app` | Every released case of the saved replays: its explanation, score, facts and missing fields agree. Read-only. The first line names the database that answered. Also `--database reviewbound_acceptance` |
| `python scripts/browser_acceptance.py` | The real historical journey in a browser, with restarts. It rebuilds only `reviewbound_acceptance`. Last run: [29 December 2026](results/journeys/2026-12-29-journeys.md) |
| `python docs/research/m3c1-seed-stability/verify.py` | The rows each tree really used |

`analyse.py` in the M3a, M3b and M3b-2 folders does the same for those phases.

## 4. Training again

**Not authorised in this project:** model research is closed. Kept for the record, and for someone who rebuilds A0 from their own copy of the dataset:

| Phase | Commit | Command |
|---|---|---|
| Phase 1 | `f5c18a1` | `python -m pipeline.evaluate_validation --mode full` |
| Phase 2, trees | `086c6b2` | `python -m pipeline.evaluate_tree --mode full` |
| Phase 2, LightGBM | `437b9c4` | `python -m pipeline.evaluate_lightgbm --mode full` |
| Phase 2, stability | `a5b2984` | `python -m pipeline.evaluate_stability --mode full` |
| Phase 2, selection, no fits | `10c026b` | `python -m pipeline.select_policy` |
| M3a | `41c299c` | `python -m experiments run --name m3a --through C --confirm-plan 8f304c1d…` |
| M3b | `e926e4a` | `python -m experiments run-m3b --name m3b --confirm-plan 1635a9e6…` |
| M3b-2 | `d386db6` | `python -m experiments run-m3b2 --name m3b2 --confirm-plan 2efc5969…` |
| M3c-1 | `7f3f025` | `python -m experiments run-m3c1 --name m3c1 --confirm-plan a0d25282…` |
| M4B | `4945350` | **Closed.** One run only. Every real stage refuses |

**In the public repository** only the commits of phases 1 and 2 exist. The M3 and M4 commits are in the private working repository. Their code is in `experiments/`, in its final state, and their plans and results are in `docs/research/`.

Full plan hashes are in each phase's protocol.

- **M4B** refuses even if its private files are missing. Someone who checks out the old commit **and** removes all its output could still start it, so keep the private copy and do not do that.
- **The M3 commands are not locked.** With the right hash and a new run name they would train again. They only reach training days. Locking them would change code that is part of the saved evidence, so this is left to a rule: no training without approval.
- **Results may differ** on another computer or with other package versions. Only this laptop was tested.

