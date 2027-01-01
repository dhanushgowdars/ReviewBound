# M3c-2A report: CatBoost compatibility with the time contract

> **Research record.** Results are reported as measured at the dates given. Summary: [ML research summary](../../ML_RESEARCH_SUMMARY.md).

24 December 2026. Generated data only. **CatBoost was not given any project data.**

## 1. Summary

**The first proposal (P-021) did not meet the time contract as written. A revised setup passes every test.**

| Topic | Result |
|---|---|
| CatBoost 1.2.10 with the project's Python version | **Works,** in its own environment |
| `has_time=True` against the time contract | **Does not meet it.** One payment's label affects the next payment in the same second |
| CPU setting that corrects this | **None** |
| Second incompatibility | CatBoost's default "Counter" describes a fitting payment with counts that include later payments |
| Compliant setup | **Available:** one fitting payment per second, and no Counter. It changes the protocol, so it requires the owner's approval |
| Scoring labels reaching the model | **No** path was found, and every attempt was refused |
| 86 fits within 4 hours | **Not with a safe margin.** 56 should fit |

**Recommendation: revise, then one limited run. If the owner does not accept the change, stop.** The revised plan is in [PROPOSED_PROTOCOL.md](PROPOSED_PROTOCOL.md).

**Decision:** the owner deferred the run. Training CatBoost on project data is not authorised.

## 2. Environment

| Item | Value |
|---|---|
| **Place** | `ReviewBound-catboost-env`, beside the repository and outside Git |
| **System** | Windows 11, AMD64, Python 3.14.7, CPU only |
| **CatBoost** | 1.2.10 from PyPI, `catboost-1.2.10-cp314-cp314-win_amd64.whl` |
| **Hash** | `951c5bdf27b8edb6ca624f41134888c666ae68275488803d3c91ce83e154f0c5`, the one in the first proposal |
| **Checks** | Every package installed from a pinned hash. `pip check` finds no conflict. A 5-tree test fit works |
| **Project environment** | File list, sizes and dates in `.venv` are identical before and after. The project's dependency files did not change |

**To rebuild it:** create a virtual environment with Python 3.14, save the list below as `requirements-catboost.txt`, then run

```powershell
python -m pip install --require-hashes --only-binary :all: --index-url https://pypi.org/simple -r requirements-catboost.txt
```

<details><summary>All 18 packages with hashes</summary>

```text
catboost==1.2.10 --hash=sha256:951c5bdf27b8edb6ca624f41134888c666ae68275488803d3c91ce83e154f0c5
contourpy==1.4.0 --hash=sha256:181bea01bc742734ae672fa00c717d855dd35e1f029536406538c52e7b0cd73d
cycler==0.12.1 --hash=sha256:85cef7cff222d8644161529808465972e51340599459b8ac3ccbac5a854e0d30
fonttools==4.69.1 --hash=sha256:84f2d9610b216bd13d2b9a2a26f0e7d31791f4564a7d5a8bc3048919ec2b678a
graphviz==0.21 --hash=sha256:54f33de9f4f911d7e84e4191749cac8cc5653f815b06738c54db9a15ab8b1e42
kiwisolver==1.5.1 --hash=sha256:f4167e87b397f273dc2356fcf1eaf50a6bac51e6105f45103ef7129c8efb0255
matplotlib==3.11.2 --hash=sha256:ecea603dd2fbf8242fd31a305a8b12a4ece2de28096870c65fdd0d1e35b8d9a6
narwhals==2.31.0 --hash=sha256:0c24d825592f8dee23e9fc869d7a129456481f6e7708def3091d04f68efafde6
numpy==2.5.5 --hash=sha256:20145b11776d2f7570cd61351b156a51d3a341822282095baa819d87272bc710
packaging==26.4 --hash=sha256:81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2
pandas==3.1.2 --hash=sha256:0849f0025cac1a7f08f0a30c1896893b20fdd2254941b1b62c34a95de0ac65a6
pillow==13.0.0 --hash=sha256:f7cbb7a64e7ec664775195e4f81923bc8a93d9451b963f844e59118f63147a7a
plotly==7.3.0 --hash=sha256:b8f1723ead232c788fd26f1d49d2635d99f0040fc3b4a2544c4d90c490af6e95
pyparsing==3.3.4 --hash=sha256:908d480b884e4c8418067f47abf4c4a90ac920b2b4e9436d6ca18080337b2dac
python-dateutil==4.0.0 --hash=sha256:a5e246f79eb80475e691bf93862cead98decd8a498cf53ba0516fcdc0f50dc1c
scipy==1.18.1 --hash=sha256:78a0d7c918e74a232394117160e7e3db503377572a45bcef8826e4ab8a35feba
six==1.17.0 --hash=sha256:4721f391ed90541fddacab5acf947aa0d3dc7d27b2e1e8eda2be8970586c3274
tzdata==2026.6 --hash=sha256:0a10eec6e13ef16b627fabed9a5f2ba61a62b1c67f327305f4e7e412a70b4aec
```

</details>

## 3. Four meanings of "using the past"

| | What it is | Our rule | CatBoost |
|---|---|---|---|
| **1. Our inputs** | Counts and sums per card, built before any model | Strictly earlier seconds only | Unchanged, built by our code |
| **2. Category statistics while fitting** | Each fitting payment gets the fraud rate of earlier payments in its category | Strictly earlier seconds only | **Breaks the rule** unless changed. See sections 4 and 5 |
| **3. Statistics saved in the model** | Final fraud rate per category, from all fitting payments | Fitting rows only | Holds. Every table's row and fraud count is checked after each fit |
| **4. Scoring** | The frozen model scores new payments | No scoring label, no effect from other payments | Holds |

**A break in row 2 is not scoring leakage.** No label from a scoring day is involved. It makes fitting payments look easier than they would have been, and it breaks our contract.

**Normal for any supervised model, LightGBM included:** tree splits, leaf values and number cut points are learned from all fitting rows together.

## 4. Payments in the same second

**How it was tested:** pairs of payments share a second, a category nobody else has, and a coin-flip label. The only way to predict the second payment is to copy the first one's label. A clean setup stays at a loss of 0.693, a coin flip.

| Setup | Loss | Clean? |
|---|---:|---|
| As in P-021, `has_time=True` | 0.378 | **No** |
| Ordered boosting | 0.379 | **No** |
| Two other label statistics | 0.378 | **No** |
| The second given as a group ID | 0.378 | **No** |
| The second given as a timestamp | 0.378 | **No** |
| `ctr_history_unit=Group` | Refused | **GPU only** |
| **One payment per second** | **0.693** | **Yes** |
| **One payment per second, category pairs** | **0.688** | **Yes,** within the limit of 0.01 fixed beforehand |

- **Correction to P-021:** it said no setting holds back a whole second. One exists, `ctr_history_unit`, but only for GPU training. No suitable GPU was available, so it was not tested.
- **Sorting by ID does not fix it.** It only decides which payment's label is used first.
- **Size of the problem in our data:** 237 payments share both a second and a `card1` value. Large categories such as `ProductCD` are hit more often, but one label changes them less. The effect on real results is unknown.

**The options:**

| Option | Meets the contract? | Cost |
|---|---|---|
| **A.** Accept the break as an exception | No | Weakens a rule used everywhere else |
| **B. One fitting payment per second** | **Yes** | 3.2% to 3.8% of fitting payments left out |
| **C.** Build our own past-only fraud rates | Yes | A different experiment. LightGBM could use them too, so it would not test CatBoost |
| **D.** Stop | Yes | The question stays open |

**B is recommended.** It is a protocol change, not a detail, so it needs the owner's approval.

## 5. Counts that include later payments

With default settings CatBoost adds "Counter": how often a category appears. Unlike the fraud rates, it is counted over **all** fitting payments, later ones included, even with `has_time=True`.

| Setup | Loss on the early payments | Clean? |
|---|---:|---|
| Label statistics only | 0.693 | **Yes** |
| CatBoost's defaults | 0.063 | **No** |

No label is involved, but it is information from later payments. P-021 left the default on. The revised setup turns it off.

## 6. All tests

16 tests in [safety.py](../../../experiments/catboost_lab/safety.py), all as expected. "Control" means the rule was broken deliberately to confirm that the test detects it. **Every control was caught.** Limits were written into the file before its first run.

| # | Test | Result | Control | Does not show |
|---|---|---|---|---|
| 1 | Later labels never describe earlier payments | 0.693 | Random order: 0.379 | Tree splits still use all fitting labels, as normal |
| 2 | Later counts are not used | 0.693 | Default settings: 0.063 | |
| 3 | Same second, CatBoost alone | **Contract broken** | | The size of the effect on real data |
| 4 | One payment per second | 0.693, pairs 0.688 | Shared second: 0.352 | |
| 5 | Row order | Reversed or swapped rows are refused | | |
| 6 | Scoring labels cannot arrive | Extra arrays and fields are refused | Leaked rows and labels move scores by up to 1.06 | A mistake in our own inputs. Earlier project tests cover those |
| 7 | Removed rows are not used | Tables count exactly 4,000 of 4,000 rows | One extra row refused. A model fitted on all 6,000 is caught | |
| 8 | Evaluation set | Our statistic counts 6,000 rows even if one is passed | "Full" counting: 7,500 rows | We never pass one |
| 9 | Batch independence: alone, one by one, shuffled, beside extreme rows | Change exactly 0 | A batch-dependent scorer: 2.05 | Only this scoring path |
| 10 | Missing and unseen categories | Both scored. Missing differs from unseen. Two unseen values score the same | | |
| 11 | A noise category gives no skill | 0.501 on new payments, where 0.5 is chance | Average including own label: fitting loss 0.514 | Only one generated case. Exact tests 1 to 4 are stronger |
| 12 | Settings read back | All match | Depth 5 is caught | |
| 13 | What 90% sampling changes | Trees and scores change. **Leaf values and category statistics still use all rows** | | |
| 14 | Repeatability | Identical bytes twice, and after saving and loading. 1 and 4 threads agree | | Other machines |
| 15 | Project data is locked | Refused | | |
| 16 | Explanations add up to the score | Gap 3 × 10⁻¹⁵ | | Whether they are easy to read |

**Test 13 matters for M3c-2B:** in CatBoost, sampling affects only how trees are shaped. In LightGBM it also affects leaf values. "90% sampling" is not the same treatment in the two libraries, and five CatBoost seeds may vary less.

**Whole path:** generated payments went through the real preparation, tree-count choice, fitting, scoring and review ranking for N3 and L5. Shuffling the scoring payments gave the same scores and the same reviews.

**Technical challenge and resolution:** the first version of the row-count check misread CatBoost's saved tables and stopped seven tests. The check was corrected. The limits were not changed.

## 7. Time and memory

Generated data: 38 inputs, similar category sizes, 4 threads.

| Fitting rows | Trees | Sampled | Total time | Peak memory |
|---:|---:|---|---:|---:|
| 50,000 | 1,000 | No | 83 s | 0.66 GB |
| 285,426 | 200 | No | 59 s | 1.01 GB |
| 285,426 | 1,000 | No | 210 s | 1.28 GB |
| 285,426 | 1,000 | Yes | 237 s | 1.30 GB |

**Projected, if every fit used 1,000 trees:**

| Plan | Fits | As measured | If real data is 1.5 times slower |
|---|---:|---:|---:|
| P-021 | 86 | 3.8 h | **5.8 h** |
| **Revised** | 56 | 2.5 h | 3.7 h |

- These are linear estimates from single runs, not guaranteed times. Real data may behave differently.
- The revised plan could still hit the limit at 1.5 times slower: a fit starts only with 15 minutes left. It then stops and asks.
- One fit is far below 15 minutes and memory far below 6 GB in these tests.

**Limits tested on real processes:** a slow fit was killed at its time limit, and a fit given too little memory was stopped by Windows during training. Fit counting, one retry, crash accounting and the total time rule are covered by 12 tests in [test_catboost_bridge.py](../../../tests/test_catboost_bridge.py).

## 8. The 95% figure, explained

The M3c-1 report says all three candidates find "at least 95% of their frauds on cards with an earlier known positive". What that means exactly:

- **Bottom of the fraction:** the frauds that model **found** in its 1,848 reviews, averaged over five seeds. Not all 7,371 frauds.
- **Top:** those whose `card1` value had at least one fraud in a strictly earlier second, including on earlier scoring days.
- **Assumption:** every fraud label is known the moment the payment happens. **This is the most generous case.** The dataset does not say when a fraud was reported.
- `card1` is a stand-in for a card. One value can cover many real cards.

| Share of found frauds, full / late | Labels known at once | Labels known after 28 days |
|---|---:|---:|
| N3 | 96.3% / 95.8% | 90.5% / 90.9% |
| N2 | 98.2% / 99.0% | 94.3% / 97.7% |
| L5 | 98.1% / 98.6% | 93.8% / 97.6% |
| All 7,371 frauds, for scale | 92.0% | 78.7% |

So most frauds in this data are on such cards anyway. The figure describes where found frauds are. It does not show that the models used earlier labels: no input contains one.

## 9. Remaining uncertainty

- **Real data:** speed, memory and any benefit are unknown.
- **Label delay:** CatBoost's statistics treat every fitting label as known one second later. The late condition tests sensitivity but does not fix this.
- **Fitting and scoring differ:** early fitting payments get statistics from few payments, scoring payments from all of them. This is how CatBoost works.
- **Dropped payments:** 3% to 4%, which may cost CatBoost some accuracy.
- **Tests:** they cover the anticipated failure modes. They do not prove that no others exist.
- **Platform:** the CatBoost parts were tested on one Windows machine only. Linux and GitHub CI were not run. The CatBoost memory limit works on Windows only.

## 10. Sources

- CatBoost 1.2.10 source: [category statistics](https://github.com/catboost/catboost/blob/v1.2.10/catboost/private/libs/algo/online_ctr.cpp), [category options](https://github.com/catboost/catboost/blob/v1.2.10/catboost/private/libs/options/cat_feature_options.cpp)
- [Training parameters](https://catboost.ai/docs/en/references/training-parameters/common)
- [PyPI package](https://pypi.org/project/catboost/1.2.10/)
