"""Evidence closure: rule sources and direct N3, N2 and L5 comparisons. Fits nothing, totals only.

  python docs/research/m3c1-seed-stability/closure.py
"""

from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyse import CONDITIONS, LATE, NAMES, SAMPLES, day_interval, each, key  # noqa: E402
from diagnose import WINDOWS, Scored, block_bootstrap, read_private, table  # noqa: E402
from experiments import m3c1  # noqa: E402
from experiments.plan import SEEDS  # noqa: E402
from experiments.runner import OUTPUT, _read  # noqa: E402
from experiments.scoring import compare, found, promotion_rules  # noqa: E402

PAIRS = (("N3", "N2"), ("N3", "L5"), ("N2", "L5"))


def main():
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    s = Scored()
    loaded = m3c1.load_originals(s.data)
    original = {n: r for n, (_, r) in loaded.items()}
    run = OUTPUT / "m3c1"
    seeds, chosen = {}, {}
    for name, setup in m3c1.setups().items():
        report = _read(run / f"setup-{setup.sha256()[:16]}.json")
        seeds[name] = report
        chosen[name] = s.queue(np.concatenate([read_private(run, report, w.name) for w in WINDOWS]))
        assert int((chosen[name] & s.fraud).sum()) == sum(found(report))
    for name, (folder, report) in loaded.items():
        chosen[name] = s.queue(np.concatenate([read_private(folder, report, w.name) for w in WINDOWS]))
        assert int((chosen[name] & s.fraud).sum()) == sum(found(report))
    ap = lambda r: [w["score"]["average_precision"] for w in r["windows"]]
    mean_day = lambda a, b, late: m3c1.mean_daily_difference(
        [seeds[key(a, x, late)] for x in SEEDS], [seeds[key(b, x, late)] for x in SEEDS])

    print("# M3c-1 evidence closure\n\nMade by closure.py from saved files. Nothing was trained.")
    print("\n## 1. Rules 3 and 6 by window, unsampled, full labels")
    rows = []
    for n in NAMES[1:]:
        c = compare(original[n], original["A0"])
        points = [100 * e / r for e, r in zip(c["extra_by_window"], c["reviews_by_window"])]
        worst = int(np.argmin(points))
        change = [a - b for a, b in zip(ap(original[n]), ap(original["A0"]))]
        rows.append([n, each(c["extra_by_window"], True), " / ".join(f"{p:+.2f}" for p in points),
                     f"{WINDOWS[worst].name}, {points[worst]:+.2f}",
                     " / ".join(f"{v:.4f}" for v in ap(original[n])),
                     " / ".join(f"{v:+.4f}" for v in change), f"{np.mean(change):+.4f}"])
    table(("Setup", "Extra W1 / W2 / W3", "Points (564 / 609 / 675 reviews)", "Worst window",
           "Average precision by window", "Change from A0", "Mean change"), rows)
    print("\nA0 average precision by window:", " / ".join(f"{v:.4f}" for v in ap(original["A0"])))

    print("\n## 2. The same rules on sampled runs. For information only, decides nothing")
    rows = []
    for n in NAMES[1:]:
        for i, x in enumerate(SEEDS):
            c = compare(seeds[key(n, x)], seeds[key("A0", x)])
            late = compare(seeds[key(n, x, LATE)], seeds[key("A0", x, LATE)])
            r = list(promotion_rules(c, [c] * 5, late)["rules"].values())
            points = [100 * e / v for e, v in zip(c["extra_by_window"], c["reviews_by_window"])]
            rows.append([n, x, f"{c['extra_found']:+d}", f"{c['extra_interval_95']['lower']:+.0f}",
                         f"{min(points):+.2f}", f"{late['extra_found']:+d}",
                         f"{c['mean_average_precision_change']:+.4f}",
                         ", ".join(str(k + 1) for k in (0, 1, 2, 4, 5) if not r[k]) or "none"])
    table(("Setup", "Seed", "Rule 1", "Rule 2 lower end", "Rule 3 worst points", "Rule 5", "Rule 6",
           "Would fail"), rows)

    print("\n## 3. N3, N2 and L5 directly")
    rows, blocks, leave = [], [], []
    for late, title in CONDITIONS:
        for a, b in PAIRS:
            d = mean_day(a, b, late)
            by_seed = [sum(found(seeds[key(a, x, late)])) - sum(found(seeds[key(b, x, late)])) for x in SEEDS]
            one = compare(original[a + late], original[b + late])
            low, high = day_interval(d)
            rows.append([title, f"{a} − {b}", each(by_seed, True), f"{np.mean(by_seed):+.1f}",
                         f"{np.std(by_seed, ddof=1):.1f}", f"{low:+.0f} to {high:+.0f}",
                         f"{one['extra_found']:+d} ({one['extra_interval_95']['lower']:+.0f} to "
                         f"{one['extra_interval_95']['upper']:+.0f})",
                         f"{(d > 0).sum()} / {(d < 0).sum()} / {(d == 0).sum()}"])
            blocks.append([title, f"{a} − {b}", *(
                f"{r['low']:+.0f} to {r['high']:+.0f}" for r in (block_bootstrap(d, k) for k in (3, 7, 14)))])
            w = d.sum(axis=1)
            leave.append([title, f"{a} − {b}", " / ".join(f"{v:+.1f}" for v in w),
                          *(f"{w.sum() - w[i]:+.1f}" for i in (2, 1, 0))])
    table(("Labels", "Pair", "By seed", "Mean", "Sd over seeds", "95% over days, seed mean",
           "Unsampled run (95% over days)", "Days up / down / level"), rows)
    print("\nBlocks of days, seed mean, 95%:")
    table(("Labels", "Pair", "3 days", "7 days", "14 days"), blocks)
    print("\nLeave one window out, seed mean:")
    table(("Labels", "Pair", "W1 / W2 / W3", "W1 + W2", "W1 + W3", "W2 + W3"), leave)

    group, late_group = s.group(0)[0], s.group(28)[0]
    released = [s.data.table.released[i] for i in s.rows]
    product_c = np.array([r.get("ProductCD") == "C" for r in released])
    region = np.array([r.get("addr1") in (None, "") for r in released])
    parts = {"First observed positive": np.isin(group, ("U", "S0")), "Unseen card1": ~s.seen,
             "Known positive at 0 days": group == "S1", "Known positive at 28 days": late_group == "S1",
             "Product C": product_c, "Region missing": region}
    print("\n## 4. Slices of the direct comparisons\n\nSeed means. Interval: whole days, 2,000 draws. "
          "36 intervals are shown, so one or two could miss zero by chance.")
    days = [d for part in s.day_list for d in part]
    rows, counts = [], []
    for late, title in CONDITIONS:
        for n in ("N3", "N2", "L5"):
            masks = [chosen[key(n, x, late)] for x in SEEDS]
            counts.append([title, n, *(
                f"{np.mean([(m & s.fraud & p).sum() for m in masks]):.1f} / "
                f"{np.mean([(m & p).sum() for m in masks]):.0f}" for p in parts.values())])
        for a, b in PAIRS:
            cells = []
            for p in parts.values():
                extra = np.mean([[int((chosen[key(a, x, late)] & s.fraud & p)[s.days == d].sum())
                                  - int((chosen[key(b, x, late)] & s.fraud & p)[s.days == d].sum())
                                  for d in days] for x in SEEDS], axis=0)
                low, high = np.percentile(extra[SAMPLES].sum(axis=1), (2.5, 97.5))
                cells.append(f"{extra.sum():+.1f} ({low:+.0f} to {high:+.0f})")
            rows.append([title, f"{a} − {b}", *cells])
    print("\nFrauds found / reviews spent:")
    head = [f"{k} ({int((p & s.fraud).sum()):,} frauds)" for k, p in parts.items()]
    table(("Labels", "Setup", *head), counts)
    print("\nDifferences in frauds found:")
    table(("Labels", "Pair", *parts), rows)

    print("\n## 5. How much of each queue is shared, seed means")
    rows = []
    for late, title in CONDITIONS:
        for a, b in PAIRS:
            both = [(chosen[key(a, x, late)] & chosen[key(b, x, late)]) for x in SEEDS]
            rows.append([title, f"{a} and {b}", f"{np.mean([m.sum() for m in both]) / 1848:.0%}",
                         *(f"{np.mean([(chosen[key(p, x, late)] & ~m & s.fraud).sum() for x, m in zip(SEEDS, both)]):.0f}"
                           for p in (a, b))])
    table(("Labels", "Pair", "Same reviews", "Frauds only the first finds", "Frauds only the second finds"), rows)


if __name__ == "__main__":
    main()
