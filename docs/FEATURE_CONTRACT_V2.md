# Feature contract, version 2: N3 only

**Approved by the owner on 25 December 2026 (P-026, recorded as D-014).** It allows B1 to be built. It does not make N3 the active model.

[Version 1](FEATURE_CONTRACT.md) still governs A0 and is not changed. A0's saved records name that file by its hash, so version 2 is a separate file.

## Rules

1. Version 1 still governs A0 without change.
2. Version 2 governs N3. It has the 38 inputs in the [M4B protocol](research/m4-model-selection/M4B_PROTOCOL.md#the-38-inputs), as defined in the [feature reference](research/m2-feature-engineering/FEATURE_REFERENCE.md).
3. Every history input uses only payments from strictly earlier seconds. Payments in the same second never affect each other. No input uses a label.
4. Raw `card1` is not a model input. It may still group earlier payments. It is never shown as a reason.
5. `relative_hour` counts from the start of the dataset. It is not a real clock time and must not be shown as one.
6. No new source column. `C`, `D`, `M`, `V`, `dist` and identity columns stay excluded.
7. Batch, replay and research code must give identical values before use.

## The model it covers

The hashes are in [N3_AMENDMENTS.md](research/m4-model-selection/N3_AMENDMENTS.md#2-the-exact-model). B1 uses those files and does not train again.
