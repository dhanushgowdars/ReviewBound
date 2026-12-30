"""Recall limits, daily stability and the smallest gain we could detect.

Reads only the saved aggregate results in artifacts/. Opens no dataset and trains nothing.
Run from the repository root: python docs/research/model-improvement-audit/limits.py
"""

import json

import numpy as np

SEED, DRAWS = 20_261_126, 2_000


def days(ranker, capacity):
    return np.array([[d["tp"], d["fp"], d["fn"], d["tn"]]
                     for d in ranker["capacities"][capacity]["daily"]], float)


def main():
    evidence = json.load(open("artifacts/p2_t4_selection/daily_checkpoint.json"))["queue_evidence"]
    model = evidence["candidates"]["lightgbm_selected_626"]
    print("1. Limits, validation days 102 to 140")
    print("budget reviewed positives  found precision recall | best recall  share of best")
    for c in ("0.005", "0.01", "0.02", "0.05"):
        d = days(model, c)
        tp, reviewed, positives = d[:, 0].sum(), d[:, :2].sum(), d[:, [0, 2]].sum()
        best = np.minimum(d[:, :2].sum(1), d[:, [0, 2]].sum(1)).sum()
        assert best == model["capacities"][c]["maximum_found"]
        print(f"{c:6s} {reviewed:7.0f} {positives:9.0f} {tp:6.0f} {tp / reviewed:9.4f} "
              f"{tp / positives:6.4f} | {best:.0f} = {best / positives:.4f}  {tp / best:.4f}")

    d = days(model, "0.01")
    slots, positives = d[:, :2].sum(1), d[:, [0, 2]].sum(1)
    print(f"\n2. Per day at 1%: slots {slots.min():.0f} to {slots.max():.0f}; positives "
          f"{positives.min():.0f} to {positives.max():.0f}; days where slots >= positives: "
          f"{(slots >= positives).sum()}")
    volume = d.sum(1)
    pooled = int(0.01 * volume.sum())
    print(f"   one pooled 1% queue would have {pooled} slots, so daily rounding costs {pooled - slots.sum():.0f}")
    precision = d[:, 0] / slots
    print(f"   daily precision: min {precision.min():.2f}, median {np.median(precision):.2f}, "
          f"max {precision.max():.2f}, sd {precision.std(ddof=1):.3f}")
    for name, a, b in (("102-120", 0, 19), ("121-140", 19, 39)):
        print(f"   days {name}: precision {d[a:b, 0].sum() / slots[a:b].sum():.4f}, "
              f"prevalence {positives[a:b].sum() / volume[a:b].sum():.4f}")

    print("\n3. What each precision would mean at the same 1,143 reviews")
    for target in (0.4742, 0.55, 0.60, 0.70, 0.80, 0.867, 1.0):
        found = target * slots.sum()
        print(f"   precision {target:.3f}: {found:6.0f} found, {found - 542:+5.0f}, recall {found / positives.sum():.4f}")

    print("\n4. Smallest detectable gain: paired days, 2.5% bound above zero")
    rng = np.random.default_rng(SEED)
    sample = rng.integers(0, len(d), (DRAWS, len(d)))
    for name in ("logistic_C=1", "decision_tree_depth=3_leaf=500", "decision_tree_depth=4_leaf=500"):
        other = days(evidence["candidates"][name], "0.01")
        diff = d[:, 0] - other[:, 0]
        totals = diff[sample].sum(1)
        half = totals.mean() - np.percentile(totals, 2.5)
        print(f"   against {name}: gain {diff.sum():.0f}, daily sd {diff.std(ddof=1):.2f}, "
              f"half-width about {half:.0f} payments")

    print("\n5. Earlier windows, frozen settings (P2-T3), 1% budget")
    report = json.load(open("artifacts/p2_t3_stability_full/evaluation_report.json"))
    for cohort in report["cohorts"]:
        for variant in cohort["variants"]:
            for ranker in variant["rankers"]:
                if ranker["kind"] != "lightgbm":
                    continue
                m = ranker["parent"]["capacities"]["0.01"]
                print(f"   {cohort['name'][-22:]:22s} {variant['name'][:32]:32s} TP {m['tp']:4d} "
                      f"of {m['reviewed']}  precision {m['tp'] / m['reviewed']:.3f}  "
                      f"best recall {m['reviewed'] / (m['tp'] + m['fn']):.3f}")


if __name__ == "__main__":
    main()
