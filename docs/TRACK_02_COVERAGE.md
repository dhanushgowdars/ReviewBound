# Track 02 coverage: AI Risk Manager

30 December 2026, revised 1 January 2027. This document maps the Track 02 requirements to ReviewBound's implementation and evidence. The requirements are taken from the [Razorpay AI Buildathon page](https://razorpay.com/buildathon), read on 30 December 2026.

## 1. The Track 02 problem

Track 02 asks for a working detector, verifier or auto-responder for one class of loss. It must report measured precision and recall on a held-out test set, give honest metrics that include the cost of false positives, and be used for defence only.

## 2. Problem interpretation

ReviewBound addresses card payment fraud, as labelled in the public IEEE-CIS dataset. A merchant can inspect only a small share of its payments, so detection is treated as a ranking problem with a fixed capacity:

- **Unit of decision:** one payment.
- **Constraint:** 1% of each day's payments, rounded down, allocated after the day closes.
- **Objective:** find as many labelled frauds as possible within that capacity, and account for every unnecessary review.

Every method receives the same number of reviews. Differences in results therefore reflect ranking quality.

## 3. Proposed solution

ReviewBound combines a trained ranking engine with an investigation workflow. The engine ranks historical payments offline and selects them for review, and the analyst remains responsible for each decision. Stored outcomes and missed cases then make the result of the policy visible.

## 4. Requirement coverage

**Verified** means implemented and supported by a linked test or report. **Partially supported** means that a part of the requirement rests on assumptions or has a stated boundary.

| Track 02 requirement | Implementation | Evidence | Status |
|---|---|---|---|
| Working detector, verifier or auto-responder | Trained LightGBM ranking engine with a daily review queue | [`core/`](../core), [`pipeline/`](../pipeline), [phase 2 report](PHASE_2_RESULTS.md) | **Verified on historical data.** Not approved for live payments |
| One class of loss | Card payment fraud, by the dataset's label | [Data inventory](DATA_INVENTORY.md) | **Verified** |
| Measured precision and recall | N3: 36.5% and 10.6%. A0: 34.4% and 10.0%. Same 1,106 reviews | [Held-out evaluation](results/final-test/S5_REPORT.md) | **Verified** |
| Held-out test set | 40 later days, 112,780 payments, never used to train or choose a model, evaluated once | [Protocol](phases/s5-final-test-protocol.md), [`test_final_test`](../tests/test_final_test.py) | **Verified** |
| Honest metrics | 95% intervals, equal review capacity, acceptance criteria fixed in advance, complete publication of the result | [Evaluation contract](EVALUATION_CONTRACT.md), [held-out evaluation](results/final-test/S5_REPORT.md) | **Verified.** N3 did not meet the acceptance criteria |
| False-positive cost | False positives are measured: 6.22 per 1,000 payments for N3. Their monetary cost is calculated from user inputs | [`core/review_economics.py`](../core/review_economics.py) | **Partially supported.** Counts are measured, amounts are assumptions |
| Defence-only operation | Ranks, explains and records. It cannot block, charge or refund | [Section 9](#9-defence-only-operation) | **Verified** |

**Requirements common to all tracks:** a public repository (this repository) and an architecture description ([architecture](ARCHITECTURE.md)).

## 5. Detector and investigation workflow

| Stage | Behaviour | Code |
|---|---|---|
| Input calculation | Uses information from earlier seconds only | [`core/features.py`](../core/features.py) |
| Ranking | A0's saved scores order the payments of each historical day | [`pipeline/prepare_replay.py`](../pipeline/prepare_replay.py) |
| Allocation | Fills `floor(1% × payments)` reviews, with deterministic handling of ties | [`core/review_policy.py`](../core/review_policy.py) |
| Investigation | Presents reasons, values, card history and missing fields | [`core/investigation.py`](../core/investigation.py) |
| Decision | Stores dismiss, investigate or escalate, with a written reason | [`api/services/case_workflow.py`](../api/services/case_workflow.py) |
| Outcome | Released only after a saved decision | [`test_decision_reveal_api`](../tests/test_decision_reveal_api.py) |
| Debrief | Reports found, unnecessary and missed cases | [`core/debrief.py`](../core/debrief.py) |

The public practice demo runs this workflow on 200 synthetic payments ranked by a published [points formula](SYNTHETIC_DEMO.md). It demonstrates the product. The model's measured results appear on the Research page and in this document.

## 6. Held-out evaluation

Forty later days: 112,780 payments, 3,823 labelled frauds and 1,106 reviews for each method.

| Method | Labelled frauds found | Precision (95% interval) | Recall (95% interval) | False positives per 1,000 (95% interval) |
|---|---:|---|---|---|
| N3, trained candidate | 404 | 36.53% (32.23 to 40.54) | 10.57% (9.39 to 11.74) | 6.22 (5.84 to 6.64) |
| A0, trained baseline | 381 | 34.45% (30.58 to 38.44) | 9.97% (8.92 to 11.01) | 6.43 (6.03 to 6.80) |
| Amount rule | 45 | 4.07% (2.82 to 5.31) | 1.18% (0.82 to 1.55) | 9.41 (9.28 to 9.53) |

**Comparison with the rule.** With equal review effort, N3 found 404 labelled frauds and the amount rule found 45.

**Acceptance decision.** N3 required a precision interval with a lower end of at least 40%, and measured 32.23%. It required at most 6 false positives per 1,000 payments at the upper end, and measured 6.64. Neither criterion was met, so N3 was not adopted. A0 remains the research baseline. It would not have met the criteria either.

## 7. Precision, recall and review capacity

Recall is bounded by capacity. With 1,106 reviews and 3,823 labelled frauds, a perfect ranking would reach 28.9%. N3's recall of 10.57% is 36.5% of that maximum, which equals its precision because both figures divide the frauds found by the same 1,106 reviews.

The effect of other capacities was measured on development data at 0.5%, 1%, 2% and 5% ([model comparison](MODEL_COMPARISON.md)). Larger capacities find more fraud and require more reviews for each additional case.

## 8. False-positive cost analysis

The measured quantity is the number of reviews that found no labelled fraud: 702 of N3's 1,106 reviews, or 6.22 per 1,000 payments.

The monetary analysis is separate. The user supplies the loss per fraud, the share recognised by reviewers, the share still stoppable, the review cost and the cost added to a good order. The calculator returns the fraud share at which reviewing pays for itself, as a range when the inputs are ranges. The result is a hypothetical estimate. No financial saving has been measured.

## 9. Defence-only operation

- No code path blocks or captures a payment. Refund sending belongs to a frozen component and is disabled.
- The Test Mode receiver accepts Razorpay test credentials only and makes read-only requests.
- Merchant, synthetic and Test Mode payments are refused by the trained model's loader.
- Language throughout the product describes payments for review. It does not accuse a person.

## 10. Explainability

Historical cases show the model contributions that raised or lowered their ranking, grouped into readable reasons, where explanations were saved with the replay. Twelve checks compare the explanation with the stored score, values, card history and selection. A case whose record is inconsistent is displayed as failed. Contributions describe the model's behaviour and do not establish a cause of fraud. Tests: [`test_investigation`](../tests/test_investigation.py), [`test_investigation_binding`](../tests/test_investigation_binding.py).

## 11. Design decisions beyond the requirements

| Decision | Rationale |
|---|---|
| Fixed review capacity | Represents the operational constraint and gives every method the same workload |
| Decision before outcome | Keeps the analyst's judgement independent of the known answer |
| Missed cases in every debrief | Shows the cost of the capacity limit, which a list of detections cannot |
| Reasons in both directions | Lets an analyst weigh and challenge the evidence |

## 12. Supporting evidence

| Topic | Document |
|---|---|
| Research method, 377 training runs and model selection | [ML research summary](ML_RESEARCH_SUMMARY.md), [evidence index](research/evidence/README.md) |
| System design and guarantees | [Architecture](ARCHITECTURE.md) |
| Development phases and technical challenges | [Engineering journey](ENGINEERING_JOURNEY.md) |
| Verification of both user journeys | [Journey record](results/journeys/2026-12-29-journeys.md) |
| Setup and checks | [Reproducibility](REPRODUCIBILITY.md) |

## 13. Evaluation and deployment boundaries

- **Model.** Neither model met both acceptance criteria. Neither is approved for live merchant payment scoring.
- **Data.** Results describe one public, anonymised dataset. Performance on Razorpay or merchant data has not been measured.
- **Scores.** Scores rank payments. They are not calibrated fraud probabilities.
- **Operation.** Historical investigations use prepared, model-ranked data. Live ranking of merchant payments is outside the released scope.
- **Razorpay Test Mode.** Used to verify signed-event handling. It is separate from every accuracy result.
