# Track 02 coverage: AI Risk Manager

30 December 2026. The wording on the left is from the [Razorpay AI Buildathon page](https://razorpay.com/buildathon), read on 30 December 2026. Check the page again before submitting.

## 1. What the track asks for

| Track 02 asks for | What ReviewBound has | State |
|---|---|---|
| A working detector, verifier or auto-responder | A trained ranking engine (LightGBM) that puts each day's riskiest payments in front of a reviewer | **Built and measured on historical data.** Not approved for live payments |
| One class of loss | Card payment fraud, as the dataset labels it | **Met** |
| Measured precision and recall | N3: precision 36.5%, recall 10.6%. A0: 34.5% and 10.0%. In the same 1,106 reviews | **Met** |
| A held-out test set | 40 later days, 112,780 payments, never used to train or choose a model. Run once | **Met** |
| Honest metrics | 95% intervals, two limits written before the test, and both failures published | **Met. The model failed its own limits** |
| False-positive cost | False positives per 1,000 payments, measured: 6.22 for N3. Their cost in rupees, worked out from the merchant's own numbers | **Counts are measured. Money is assumed** |
| Defence only | It ranks, explains and records. It cannot block, charge, refund or contact anyone, and holds no attack tools | **Met** |

Results: [final test report](results/final-test/S5_REPORT.md). Explained: [ML research summary](ML_RESEARCH_SUMMARY.md).

## 2. What every track asks for

| Asked | State |
|---|---|
| A public repository | This repository |
| A five-minute pitch video | Made separately. Not part of this repository |
| The architecture | [Ready](ARCHITECTURE.md) |

## 3. What we chose beyond the text

| Choice | Why |
|---|---|
| A fixed review capacity | A team cannot check everything. Every method gets the same number of reviews |
| Decide before the outcome is shown | A reviewer who already knows the answer learns nothing, and their record means little |
| Missed cases in every debrief | The list of finds alone makes any tool look good |
| Reasons with each score, both raising and lowering | A person can disagree with a reason. They cannot disagree with a bare number |

## 4. What a judge may ask

**Did the model pass?** No. N3 needed the lower end of its precision interval at 40% and reached 32.2%. It needed at most 6 false positives per 1,000 at the upper end and reached 6.64. It was not adopted.

**Then what is the value?** In the same reviews, N3 found 404 labelled frauds and a simple amount rule found 45. The ranking works far better than the rule. It is not yet good enough for the limits we set.

**Is recall of 10.6% low?** The team can review 1% of payments, and 3.4% carry the label. A perfect ranking could reach 28.9% here (1,106 of 3,823).

**Is the demo the model?** No. The demo uses invented payments and a published points formula, because the dataset may not be shared. The trained model's results are on the Research page, as totals.

**Is this Razorpay data?** No. It is the public IEEE-CIS card dataset. Razorpay Test Mode was used only to test safe handling of events.

**How much money does it save?** Not measured. The calculator shows the break-even point for numbers you type in.
