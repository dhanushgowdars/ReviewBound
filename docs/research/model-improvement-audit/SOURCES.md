# Sources for the M1 audit

Read on 23 December 2026. **Level** shows how closely each was read: *page* means the relevant text, *abstract* means the abstract only.

## Research

| Source | Date | Level | Relevance | Limits |
|---|---|---|---|---|
| Whitrow et al., [Transaction aggregation as a strategy for credit card fraud detection](https://eprints.bbk.ac.uk/7462) | 2009 | Abstract | Recent-activity windows. Helps in "many but not all" cases | Different data |
| Bahnsen et al., [Feature engineering strategies for credit card fraud detection](https://doi.org/10.1016/j.eswa.2015.12.030) | 2016 | Abstract, through search | Aggregates and time-of-day habits | Full text not read |
| Dal Pozzolo et al., [Credit card fraud detection: a realistic modeling](https://doi.org/10.1109/TNNLS.2017.2736643) | 2018 | Abstract, through search | Alert precision, late labels, change over time | Full text not read |
| Le Borgne et al., Fraud Detection Handbook: [features](https://fraud-detection-handbook.github.io/fraud-detection-handbook/Chapter_3_GettingStarted/BaselineFeatureTransformation.html), [top-k metrics](https://fraud-detection-handbook.github.io/fraud-detection-handbook/Chapter_4_PerformanceMetrics/TopKBased.html), [validation](https://fraud-detection-handbook.github.io/fraud-detection-handbook/Chapter_5_ModelValidationAndSelection/ValidationStrategies.html) | Undated page | Page | Closest match to our method | Simulated data. Its terminal-risk feature uses labels, which we exclude. |
| Grover et al., [Fraud Dataset Benchmark](https://arxiv.org/abs/2208.14417) | 2022 | Page | Includes this dataset. Aggregates gave it no gain. | ROC AUC, 67 inputs, default settings |
| Vanderschueren et al., [Optimally allocating limited resources to uncertain tasks](https://arxiv.org/abs/2202.04369) | Feb 2022 | Page | Ranking objective under limited capacity | Average over many datasets |
| Grinsztajn et al., [Why do tree-based models still outperform deep learning on tabular data?](https://arxiv.org/abs/2207.08815) | 2022 | Abstract, through search | Trees over deep learning | About 10,000 rows per dataset |
| [When does Shapley-guided ensembling help?](https://arxiv.org/abs/2604.14231) | Apr 2026, revised Dec 2026 | Abstract | Same dataset in time order. Ensemble and graph gave no reliable gain. | Preprint. Its test period probably overlaps our closed period, so its scores are not repeated. |
| [Combinatorial fusion on IEEE-CIS](https://arxiv.org/abs/2606.10393) | Jun 2026 | Page | Says itself that its split is random, not by time | Not comparable with ours |
| [Encoders for high-cardinality fraud data](https://arxiv.org/abs/2607.00477) | Jul 2026 | Abstract | Same dataset. CatBoost and learned encodings did well. | Random folds, not time order |
| [RGH-GNN](https://arxiv.org/abs/2610.27107) | Oct 2026 | Part | Compares graph models with each other | Not evidence that graphs beat trees |

## Competition

| Source | Date | Relevance | Class |
|---|---|---|---|
| NVIDIA with Chris Deotte, [Tips to developing a winning Kaggle solution](https://developer.nvidia.com/blog/leveraging-machine-learning-to-detect-fraud-tips-to-developing-a-winning-kaggle-solution) | 26 Jan 2021 | First-place method: XGBoost, CatBoost and LightGBM combined, with a card identity | Uses later rows. Scored by ROC AUC, not a daily budget. |
| Kaggle [label explanation](https://www.kaggle.com/competitions/ieee-fraud-detection/discussion/100304) | 2019 | Labels spread to linked payments | Taken from our contract. The page could not be read automatically today. |

## Industry

| Source | Date | Relevance |
|---|---|---|
| [Razorpay AI Buildathon](https://razorpay.com/buildathon) | 2026 | Track 02 wording. Shows no scoring weights or deadline that we could find. |
| [Real-time features at Razorpay](https://www.ververica.com/blog/flink-powered-model-serving-real-time-feature-generation-at-razorpay) | 2020 | "Hundreds of features on the fly". May be outdated. |
| [Razorpay anomaly detection on AWS](https://aws.amazon.com/blogs/big-data/how-razorpay-built-real-time-anomaly-detection-with-amazon-msk/) | 13 Jul 2026 | Card testing, velocity abuse, five declines then a success |
| [Razorpay Vulcan](https://www.dqindia.com/news/razorpay-vulcan-8x-fraud-detection-baseline-12398348) | 20 Aug 2026 | Large in-house payment model, and questions about its missing baseline |
| [How we built it: Stripe Radar](https://stripe.com/blog/how-we-built-it-stripe-radar) | 29 Mar 2023 | Moved from trees plus a network to a network only. Shows reasons to users. |
| [How Adyen does AI](https://www.adyen.com/knowledge-hub/how-adyen-does-ai) | 16 Aug 2024 | Tree models for transaction fraud |
| [Adyen seller fraud with graph networks](https://www.adyen.com/knowledge-hub/combating-marketplace-seller-fraud-with-graph-neural-networks) | 12 Sep 2023 | Graphs work for *seller* fraud, with real identities and a Spark cluster |

These are company descriptions, not independent tests.

## Tools and projects

| Source | Relevance |
|---|---|
| [LightGBM advanced topics](https://lightgbm.readthedocs.io/en/stable/Advanced-Topics.html) | Own category and missing-value handling |
| [LightGBM parameters](https://lightgbm.readthedocs.io/en/stable/Parameters.html) | Category settings |
| PyPI records for [CatBoost 1.2.10](https://pypi.org/project/catboost/) and [XGBoost 3.5.0](https://pypi.org/project/xgboost/) | Windows builds exist. Nothing was installed. |

## Not available or not settled

- Kaggle discussion pages did not load as text.
- No provider document explains when `C`, `D`, `M` or `V` are calculated.
- No fair, time-ordered comparison of LightGBM and CatBoost at a daily budget was found.
- No study separated the effect of random and time-ordered splits on this dataset.
