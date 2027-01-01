# N3: approved scope and draft amendments

> **Historical implementation record.** It documents the approvals and drafts as they stood at the dates given. P-027 was approved later, before the held-out evaluation ([decision record](../../DECISIONS.md)).
>
> **Later outcome.** N3 did not meet the predefined acceptance criteria in the subsequent held-out evaluation and was not adopted ([held-out report](../../results/final-test/S5_REPORT.md)).

25 December 2026. **The owner approved N3 for integration preparation and named it for the final evaluation (D-012). N3 is not active. A0 stays installed.**

**P-026 is approved (D-014) and in force as [feature contract version 2](../../FEATURE_CONTRACT_V2.md). P-027 and P-028 are still drafts.** Each needs separate approval.

## 1. What D-012 and D-014 allow

| Action | Permission at the date of this record |
|---|---|
| Prepare the texts below | **Yes** |
| Name N3 as the candidate for the final evaluation | **Yes** |
| Build N3 into the product (B1) | **Yes, since D-014.** After the first cloud check, when the owner says to start |
| Make N3 the active model | **No.** Separate approval |
| Publish a new Policy Lab release | **No.** Separate approval |
| Run the final evaluation (T6B) | **No.** Separate approval |

**Unchanged:** the 1% budget, the D-008 limits, the split, the tie rule, D-009 and its hashes, and every earlier decision.

## 2. The exact model

| Item | Value |
|---|---|
| **Setup** | `56489a0878386536395e92fbc3388ba2cc8d809a9945b02c5b1556bf0fe07b13` |
| **Model file** | `fdfd59994809679aba41e87d6b249b9b2aa117027ec7914782957e192ce9ce53` |
| **Category codes** | `d4d10855b756e84e4d16114fc77fb3c41cdd8bc11b07072f876eda99ffed53a2` |
| **Inputs** | 38: 15 released ones without raw `card1`, and 23 recent-behaviour ones |
| **Fallback** | A0, model `0d1a1f6a5db266b2b49d6fc7611a32bf6516c0a6d0c30a579976f2de0bf61234` |

B1 must use these files. It must not train again.

## 3. Treatment of the existing contracts

`FEATURE_CONTRACT.md` and `EVALUATION_CONTRACT.md` are named by hash in A0's saved records. Editing them would break the link between A0 and the rules it was built under. **So each amendment becomes a new, separate file, and the old file stays.**

## 4. Draft for P-026: feature contract, version 2

*Approved on 25 December 2026. Extends P-011 from experiments to the product, for N3 only.*

> 1. Version 1 still governs A0 without change.
> 2. Version 2 governs N3. It has the 38 inputs in the [M4B protocol](M4B_PROTOCOL.md#the-38-inputs), as defined in the [feature reference](../m2-feature-engineering/FEATURE_REFERENCE.md).
> 3. Every history input uses only payments from strictly earlier seconds. Payments in the same second never affect each other. No input uses a label.
> 4. Raw `card1` is not a model input. It may still group earlier payments. It is never shown as a reason.
> 5. `relative_hour` counts from the start of the dataset. It is not a real clock time and must not be shown as one.
> 6. No new source column. `C`, `D`, `M`, `V`, `dist` and identity columns stay excluded.
> 7. Batch, replay and research code must give identical values before use.

## 5. Draft for P-027: D-008 and the evaluation contract

*Changes which model is tested. Changes no limit.*

> 1. D-008 stays as written, with its 1% budget, its 40% precision floor and its limit of 6 false positives per 1,000.
> 2. Where D-008 and the evaluation contract name the 626-tree LightGBM model as the one kept for the final test, N3 takes that place, with the hashes in section 2.
> 3. A0 and the amount rule run on the same payments and budget, for comparison.
> 4. N3 passes if the lower end of its precision interval is at least 40% and the upper end of its false positives per 1,000 is at most 6. The comparison with A0 is reported with its interval, whatever it shows.
> 5. One run. The result is published, pass or fail. No other candidate is tried on those days.
> 6. Results with and without identity data are reported (P-024), once a safe way to read only the permitted IDs is approved.

**Owner question inside this draft:** if N3 passes D-008 but finds fewer frauds than A0, which model is used? Decide before the final test. **Suggestion:** A0 stays.

## 6. Draft for P-028: a second Policy Lab release

*Adds a release beside D-009. The D-009 release is not changed or deleted.*

> 1. Same 39 days, 115,790 payments and four budgets as D-009.
> 2. Compares the amount rule, the best shallow tree (384), A0 and N3.
> 3. Labelled development validation, never final performance.
> 4. New provenance: N3's hashes, the [frozen M4B evidence](m4b_frozen.json) and the [M4B result](m4b_result.json).
> 5. The same limits on what may be shown: no rows, IDs, scores or daily selected frauds.
> 6. Files from different releases are never mixed. The app refuses them.

**Open point:** D-009 forbids subgroups. Showing product C or first observed positives would need the owner to allow it. This draft does not.

## 7. Order

1. **Done:** the owner accepted P-026, so B1.1 to B1.5 can be built.
2. Owner accepts P-027 before T6A.
3. Owner accepts P-028 before B1.6.
4. Owner approves activation after B1.7 shows that switching both ways works.
5. T6B, the final run, needs its own approval.

Work steps: [B1](M4A_REPORT.md#6-b1-work-only-if-m4b-passes-and-the-owner-promotes-n3) and [T6A](M4A_REPORT.md#7-t6a-rehearse-the-final-run-without-opening-it).
