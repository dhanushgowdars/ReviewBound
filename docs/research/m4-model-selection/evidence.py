"""One table of evidence for the five eligible setups, A0 and P1. Fits nothing, prints totals only.

  python docs/research/m4-model-selection/evidence.py
"""

from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "m3c1-seed-stability"))
from analyse import CONDITIONS, LATE, day_interval, key  # noqa: E402
from diagnose import WINDOWS, Scored, block_bootstrap, read_private, table  # noqa: E402
from experiments import m3c1  # noqa: E402
from experiments.encoding import INPUT_FIELDS  # noqa: E402
from experiments.features import FAMILIES  # noqa: E402
from experiments.plan import SEEDS  # noqa: E402
from experiments.runner import OUTPUT, _read  # noqa: E402
from experiments.scoring import compare, found  # noqa: E402

NAMES = ("A0", "A2", "B4", "L5", "N2", "N3", "P1")
ELIGIBLE = ("A2", "B4", "L5", "N2", "N3")


def main():
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    s = Scored()
    loaded = m3c1.load_originals(s.data)
    original = {n: r for n, (_, r) in loaded.items()}
    run, seeds, chosen = OUTPUT / "m3c1", {}, {}
    for name, setup in m3c1.setups().items():
        report = _read(run / f"setup-{setup.sha256()[:16]}.json")
        seeds[name] = report
        chosen[name] = s.queue(np.concatenate([read_private(run, report, w.name) for w in WINDOWS]))
        assert int((chosen[name] & s.fraud).sum()) == sum(found(report))
    total = lambda n, late: [sum(found(seeds[key(n, x, late)])) for x in SEEDS]
    ap = lambda r: np.mean([w["score"]["average_precision"] for w in r["windows"]])
    diff = lambda a, b, late: m3c1.mean_daily_difference(
        [seeds[key(a, x, late)] for x in SEEDS], [seeds[key(b, x, late)] for x in SEEDS])
    spread = lambda v: f"{np.mean(v):.1f} ± {np.std(v, ddof=1):.1f} ({min(v)} to {max(v)})"

    print("# Evidence for choosing one candidate\n\nMade by evidence.py from saved files. Nothing was trained.\n\n"
          "- **Same days throughout:** 60 reused training days, 1,848 reviews, 187,435 payments, 7,371 frauds.\n"
          "- **Unsampled:** one run on all allowed fitting rows. **Sampled:** five runs, each tree on 90% of rows.\n"
          "- **Late:** the last 28 fitting days are removed. It is not a measured reporting delay.\n"
          "- **P1** is reference only and cannot be chosen.")

    print("\n## 1. Inputs")
    rows = []
    for n in NAMES:
        c = m3c1.CANDIDATES[n]
        fields = [f for f in INPUT_FIELDS if f not in c.without_inputs]
        recent = [f for k in c.families for f in FAMILIES[k]]
        w = original[n]["windows"][2]
        rows.append([n, c.encoding, len(fields) + len(recent), ", ".join(c.families) or "none",
                     ", ".join(c.without_inputs) or "none", w["encoder"]["columns"], c.sha256()[:16]])
    table(("Setup", "Encoding", "Inputs", "Behaviour families", "Released inputs left out",
           "Model columns in W3", "Setup hash"), rows)
    print("\nReleased inputs:", ", ".join(INPUT_FIELDS) + ".")
    for k, names in FAMILIES.items():
        print(f"\n{k}: {', '.join(names)}.")

    print("\n## 2. Frauds found")
    rows = []
    for n in NAMES:
        c = [compare(original[n + l], original["A0" + l]) for l, _ in CONDITIONS]
        gain = [np.subtract(total(n, l), total("A0", l)) for l, _ in CONDITIONS]
        rows.append([n, *(sum(found(original[n + l])) for l, _ in CONDITIONS),
                     *(spread(total(n, l)) for l, _ in CONDITIONS),
                     *(("–",) * 2 if n == "A0" else
                       (f"{g.mean():+.1f} (lowest {g.min():+d})" for g in gain)),
                     "–" if n == "A0" else
                     f"{c[0]['extra_found']:+d} ({c[0]['extra_interval_95']['lower']:+.0f} to "
                     f"{c[0]['extra_interval_95']['upper']:+.0f})"])
    table(("Setup", "Unsampled full", "Unsampled late", "Sampled full, mean ± sd (range)",
           "Sampled late, mean ± sd (range)", "Same-seed gain, full", "Same-seed gain, late",
           "Unsampled gain, full (95% over days)"), rows)

    print("\n## 3. Precision, average precision and worst window")
    rows = []
    for n in NAMES:
        worst = {}
        for l, _ in CONDITIONS:
            shares = [np.mean([found(seeds[key(n, x, l)])[i] for x in SEEDS]) / r
                      for i, r in enumerate((564, 609, 675))]
            worst[l] = f"W{int(np.argmin(shares)) + 1}, {min(shares):.1%}"
        points = "–"
        if n != "A0":
            points = min(100 * (found(seeds[key(n, x)])[i] - found(seeds[key("A0", x)])[i]) / r
                         for x in SEEDS for i, r in enumerate((564, 609, 675)))
            points = f"{points:+.2f}"
        rows.append([n, *(f"{np.mean(total(n, l)) / 1848:.1%}" for l, _ in CONDITIONS),
                     *(f"{ap(original[n + l]):.4f} / {np.mean([ap(seeds[key(n, x, l)]) for x in SEEDS]):.4f}"
                       for l, _ in CONDITIONS), worst[""], worst[LATE], points])
    table(("Setup", "Precision full", "Precision late", "AP full: unsampled / sampled",
           "AP late: unsampled / sampled", "Lowest-precision window, full", "Lowest-precision window, late",
           "Worst window change from A0, any seed, points"), rows)

    group, late_group = s.group(0)[0], s.group(28)[0]
    released = [s.data.table.released[i] for i in s.rows]
    parts = {"First observed positive": np.isin(group, ("U", "S0")), "Unseen card1": ~s.seen,
             "Product C": np.array([r.get("ProductCD") == "C" for r in released]),
             "Region missing": np.array([r.get("addr1") in (None, "") for r in released])}
    known = {"0 days": group == "S1", "28 days": late_group == "S1"}
    print("\n## 4. Where the frauds are, sampled seed means\n\nFrauds found / reviews spent. The last two columns "
          "are the share of found frauds on a `card1` value with an earlier fraud, if labels arrive after 0 or 28 days.")
    for l, title in CONDITIONS:
        rows = []
        for n in NAMES:
            masks = [chosen[key(n, x, l)] for x in SEEDS]
            hits = np.mean([(m & s.fraud).sum() for m in masks])
            rows.append([n, *(f"{np.mean([(m & s.fraud & p).sum() for m in masks]):.1f} / "
                              f"{np.mean([(m & p).sum() for m in masks]):.0f}" for p in parts.values()),
                         *(f"{np.mean([(m & s.fraud & p).sum() for m in masks]) / hits:.1%}" for p in known.values())])
        print(f"\n{title}:")
        table(("Setup", *(f"{k} ({int((p & s.fraud).sum()):,} frauds)" for k, p in parts.items()),
               "Known, 0 days", "Known, 28 days"), rows)

    print("\n## 5. Cost, sampled runs with all fitting days")
    rows = []
    for n in NAMES:
        w = [x for seed in SEEDS for x in seeds[key(n, seed)]["windows"]]
        timing = {k: np.mean([x["timing"][k] for x in w]) for k in w[0]["timing"]}
        rows.append([n, *(f"{v:.2f}" for v in timing.values()),
                     f"{min(x['model_bytes'] for x in w) / 1e6:.1f} to {max(x['model_bytes'] for x in w) / 1e6:.1f} MB"])
    table(("Setup", *timing, "Model file"), rows)

    print("\n## 6. The agreed order, and a withdrawn tie-break\n\n**Agreed order (P-019 and the M3c-1 protocol):** "
          "mean frauds with late labels, highest first. " + ", ".join(
              f"{n} {np.mean(total(n, LATE)):.1f}" for n in sorted(ELIGIBLE, key=lambda n: -np.mean(total(n, LATE))))
          + ". **N3 leads.**\n\n**Withdrawn:** the steps below were written after the results were known, and were "
          "never approved. They are kept as a record.\n\nLevel means: the 95% interval over days of the "
          "seed-averaged difference includes zero. That definition was frozen before M3c-1 was trained.")
    left, rows = list(ELIGIBLE), []
    for title, late in (("1. Late", LATE), ("2. Full", "")):
        lead = max(left, key=lambda n: np.mean(total(n, late)))
        kept = [lead]
        for n in sorted(set(left) - {lead}):
            d = diff(n, lead, late)
            low, high = day_interval(d)
            b = block_bootstrap(d, 7)
            level = bool(low <= 0 <= high)
            kept += [n] * level
            rows.append([title, lead, n, f"{d.sum():+.1f}", f"{low:+.0f} to {high:+.0f}",
                         f"{b['low']:+.0f} to {b['high']:+.0f}", "Level, stays" if level else "Behind, leaves"])
        left = sorted(kept)
    table(("Step", "Leader", "Setup", "Difference", "95% over days", "7-day blocks", "Result"), rows)
    size = lambda n: len(INPUT_FIELDS) - len(m3c1.CANDIDATES[n].without_inputs) + sum(
        len(FAMILIES[k]) for k in m3c1.CANDIDATES[n].families)
    print("\nStep 3, fewest inputs:", ", ".join(f"{n} {size(n)}" for n in left),
          "→", min(left, key=lambda n: (size(n), n)))

    print("\n## 7. Rough size of an M4B result\n\nThe unsampled gain over A0, scaled from 1,848 reviews on 60 days to "
          "1,143 on 39. It assumes the same effect on new days. These gains come from days used to choose, so they "
          "are probably too high.")
    rows = []
    for n in ELIGIBLE:
        c = compare(original[n], original["A0"])
        mid, i = c["extra_found"] * 1143 / 1848, c["extra_interval_95"]
        half = (i["upper"] - i["lower"]) / 2 * (1143 / 1848) * np.sqrt(60 / 39)
        rows.append([n, f"{mid:+.0f}", f"{mid - half:+.0f} to {mid + half:+.0f}"])
    table(("Setup", "Expected extra frauds", "Rough 95% range"), rows)


if __name__ == "__main__":
    main()
