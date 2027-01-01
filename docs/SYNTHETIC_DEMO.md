# Synthetic demo

The synthetic demo is an invented day of 200 payments that illustrates review under a small, fixed review capacity. It needs no dataset, model or private file.

**Evidence boundary.** Every payment is invented, and the three positive labels were placed by hand. The demo does not measure the LightGBM model or any other model.

**Status, 30 December 2026:** complete. Start it with one command, `scripts/local_app.py demo` ([README](../README.md)), and press Start reviewing. Authority: D-010.

## Setup

```powershell
.venv\Scripts\python.exe scripts/local_app.py setup
.venv\Scripts\python.exe scripts/local_app.py setup-demo
```

- Running it again changes nothing. If it stopped halfway, running it again finishes the job.
- `setup-demo --replace` drops and rebuilds the demo database, including decisions saved in it.
- `run --database reviewbound_demo` is refused by design. The demo has its own command.

## Components

| Part | File |
| --- | --- |
| Payments and labels | `pipeline/demo_fixture.py` |
| Points formula | `core/demo_scorer.py` |
| Daily selection, shared with real runs and unchanged | `core/review_policy.py` |
| Stores one run in the demo database | `pipeline/prepare_demo.py` |
| Database rules | `api/migrations/0005_synthetic_demo_replay.sql` |
| Wording the API uses for each source | `api/evidence_source.py` |
| Tests | `tests/test_synthetic_demo.py`, `tests/test_synthetic_demo_database.py` |

## The 200 payments

- 200 payments on one day, plus 768 earlier payments that give cards a past. Earlier payments are never scored.
- 60 invented cards. Some have never been used before and some have more than 30 earlier payments.
- Payments cover 23 of the 24 hours, are busiest in the evening, and have 175 different amounts, in invented rupees.
- Missing by design: 6 amounts, 8 cards, 9 regions and 18 receiver emails.
- Seven pairs of payments share the same second, as happens in real systems.
- Names look like `DEMO-CARD-138` and `DEMO-REGION-3`. Emails use the reserved `.example` domain. IDs start above 9,000,000,000 and follow time order only.
- Values come from fixed rules and a repeatable hash, not from random numbers. The payments' SHA-256 is `5d3addd8b1440fe78ee0dcc84a4084e8d033f85ed98dfa6188ea94da9adbcc30`. A test fails if one value changes.
- The day is numbered 120. That is inside the range the replay tables already accept, so no historical rule was relaxed. It has no link to day 120 of IEEE-CIS.

## The points formula

`demo-points-v1`. **Score = 40 + the points from every row below.** All points are whole numbers, so the reasons always add up exactly. A higher score means "look at this sooner". It is not a chance of fraud.

| Question | Points |
| --- | --- |
| How many times this card's usual amount? | 8 or more: **+35**. 4 or more: **+25**. 2 or more: **+12**. Under 2: **−8** |
| How large is the payment? | 50,000 or more: **+15**. 20,000 or more: **+10**. 5,000 or more: **+5**. Less: **0** |
| How many earlier payments on this card? | None: **+15**. 1 to 4: **+6**. 5 to 19: **−5**. 20 or more: **−15** |
| How many payments on this card in the last hour? | 5 or more: **+22**. 3 or 4: **+16**. 2: **+9**. 0 or 1: **0** |
| Has this card used this region before? | First time: **+12**. Used before: **−6** |
| Do payer and receiver use the same email provider? | Different: **+6**. Same: **−4** |
| Is it between 00:00 and 04:59? | Yes: **+8**. No: **0** |

- **Usual amount** is the average of the card's earlier known amounts.
- **Only the past counts.** "Earlier" means a strictly earlier time. Payments in the same second cannot see each other. The last hour is 3,600 seconds and includes a payment exactly 3,600 seconds ago.
- **Missing values** add 0 points and are marked missing. Without a card, the four card questions are all missing. A new card has no usual amount and no known region, so those two are missing.
- **Ties** go to the earlier payment, then the lower ID. This is the shared selection rule. The top 12 scores are all different, so no result depends on a tie.
- **Labels cannot reach it.** The scorer's input has no field for them.

## The two cases at 1%

| | Case 1, score 104 | Case 2, score 92 |
| --- | --- | --- |
| Payment | 24,999 on electronics at 19:12 | 68,500 on travel at 01:47 |
| Raised the score | 11.7 times the usual amount (+35), 3 payments in the last hour (+16), first time from this region (+12), large (+10), different email provider (+6) | 5 times the usual amount (+25), very large (+15), 2 payments in the last hour (+9), night (+8), different email provider (+6) |
| Lowered the score | 26 earlier payments on the card (−15) | Region used before (−6), 10 earlier payments (−5) |
| Invented outcome | Positive | Not positive |

Both cases carry several risk signals, and case 2 is the larger payment, made at night. No single field settles either case, so a person decides before the outcome is shown.

## What each budget finds

| Budget | Reviewed | Positives found | Missed |
| ---: | ---: | ---: | ---: |
| 0.5% | 1 | 1 | 2 |
| **1% (active)** | **2** | **1** | **2** |
| 2% | 4 | 2 | 1 |
| 5% | 10 | 2 | 1 |

The labels were placed at ranks 1, 3 and 11 by hand. The table illustrates that doubling the capacity can find more, that further reviews do not always add a find, and that some cases remain missed. Precision or recall computed from it says nothing about a real system.

The rank 3 payment is a card's first ever payment, so two questions have no answer. The rank 11 payment is only slightly unusual.

## Separation from historical data

- **Its own database.** `setup-demo` writes only to `reviewbound_demo`. Before writing anything it refuses a different name, a database with historical runs, or one with unknown tables.
- **Database enforcement.** Migration 0005 lets a database hold historical runs or demo runs, never both. Demo points can score only demo runs, and nothing else can score them. A demo run must have one day and exactly 200 payments.
- **Same protections as real runs.** Sealing, permanent records and decision before reveal are the existing code.
- **API marker.** Replay, summary, event, case, reveal, completion and missed-case responses carry `evidence_source`: `historical` or `synthetic`. Context and score wording change with it.
- **Answers stay hidden.** Before a reveal, no ordinary response contains an outcome. The stored fixture hash leaves labels out. The labels are in public source code: they are withheld by the product and are not secret.

## Limits

- One fixed day. Every visitor sees the same payments.
- The database and the shared services store the revealed value as `historical_outcome` for demo runs too. The `/demo` routes return it as `synthetic_outcome` ([DEMO_API.md](DEMO_API.md)).
- The API has no currency field. The website shows demo amounts as invented rupees (T3a).
- Completion needs both decisions and both reveals. The service and the database both check it.
- Changing the payments or the formula makes saved runs out of date. Setup then stops with an error. Use `--replace`.
