# ReviewBound

An evidence-first, capacity-bounded fraud review desk for the Razorpay AI Buildathon Track 02. ReviewBound ranks a limited daily queue, shows the available evidence, records human decisions, and measures mistakes on a later held-out period.

**Current status:** Phase 0. No model, verified local dataset, reported metrics, or Razorpay integration has been implemented.

## Start here

1. Read `docs/ROADMAP.md`, `docs/blueprint.md`, and `docs/DECISIONS.md`. The blueprint preserves its original working name; the approved project name is ReviewBound.
2. Read `docs/PROGRESS.md` and the current task in `docs/phases/phase-0.md`.
3. Complete one task at a time and use its acceptance checks.
4. Obtain IEEE-CIS competition data under its rules; never commit raw data, secrets, or downloaded models.

The benchmark, any synthetic demonstration, and Razorpay Test Mode are separate evidence sources. Claims about fraud detection will come from the labeled historical benchmark and a frozen time-based holdout.
