# P0-T4 scoring-time feature contract

**Status (26 November 2026): contract for implementation; no feature engine or model has been trained.** The permitted source is the owner-acquired IEEE-CIS labeled training transaction file, left-joined to its identity file as inventoried in [DATA_INVENTORY.md](DATA_INVENTORY.md). A missing identity row stays missing. `TransactionDT` is a relative seconds offset, not a calendar timestamp.

## Scoring boundary and provenance

For a transaction at relative time `t`, construct its feature vector from its own permitted transaction fields and transaction rows with `TransactionDT < t` only. The historical replay's daily queue is filled after the relative day closes, but each row's score uses only inputs available at that row's `t`. Training, batch scoring, and incremental replay must call the same versioned feature definitions. Record source file hashes, feature schema/version, transformation settings, input transaction ID, relative scoring time, and any missingness with each score; `TransactionID` is an audit/join/tie key, never a predictor.

| Feature family | Source and scoring-time rule | Missingness and restriction |
| --- | --- | --- |
| Amount | Current row's `TransactionAmt` from `train_transaction.csv`; dataset USD | Preserve missingness; fit any imputer on training only. |
| Product | Current row's `ProductCD` from `train_transaction.csv` | Unknown or missing category is explicit; fit encoding on training only. |
| Masked card attributes | Current row's `card1`–`card6` from `train_transaction.csv` | Attributes or proxy keys, never verified unique cards or people. |
| Address attributes | Current row's `addr1`, `addr2` from `train_transaction.csv` | Masked attributes; no inferred location or identity. |
| Email domains | Current row's `P_emaildomain`, `R_emaildomain` from `train_transaction.csv` | A domain is not a customer identity. |
| Prior transaction activity | Count and mean `TransactionAmt` of rows with time strictly less than `t`, grouped separately by nonmissing `card1` and by complete nonmissing `(card1, addr1, P_emaildomain)` proxy keys | No labels, future rows, or same-time rows. A missing grouping key yields missing history, not a shared “unknown customer” group. Report a no-history-feature ablation. |

These current-row fields are available in the transaction record being scored; the implementation must confirm their values are supplied before scoring in its own replay contract. A historical aggregate may use earlier unlabeled transaction rows across train/validation/test boundaries because those events precede `t`. It must not use any label from them. Encoders, imputers, scaling, feature selection, model, and calibration fit only on permitted earlier training or validation data under the evaluation contract.

## Time ties and excluded fields

At one `TransactionDT`, score every row against the same history snapshot, then add the whole timestamp batch to history. Within a timestamp, order by numeric `TransactionID` for deterministic output and audit only. This prevents one tied row from becoming another's “past.” The split contract keeps a timestamp batch in one period.

`isFraud` is target-only and never enters scoring or historical features. `TransactionID` and raw `TransactionDT` are join/order/provenance fields, not model predictors. The relative day index `floor(TransactionDT / 86400)` is for daily capacity accounting, not an invented calendar date or a predictor. Exclude `C*`, `D*`, `M*`, `V*`, `dist*`, and other opaque fields from this initial scoring contract until their scoring-time availability and meaning are evidenced; do not infer meanings from their names.

The identity CSV has no documented observation time. Its `id_*`, `DeviceType`, and `DeviceInfo` fields and an identity-present indicator are **not scoring features** in this contract. Preserve the left join and expose identity-present/missing only as a retrospective evaluation slice. Do not convert a missing identity row to a negative fact or drop it. No identity or proxy attribute is treated as a verified customer key.

## Required implementation evidence

Future-row and label-change tests must leave an earlier feature vector and score unchanged; same-timestamp rows must not affect one another; incremental replay features must equal batch features; missing identity rows must remain in the cohort. The model-facing feature allowlist and the source/version provenance must be frozen before the final-test run. This document defines the contract only; no such model or leakage test has run yet.
