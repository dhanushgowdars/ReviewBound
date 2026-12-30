"""Turn the sealed five-seed results into tables. Fits nothing, prints totals only.

  python docs/research/m3c1-seed-stability/analyse.py
"""

from collections import Counter
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "m3b-diagnostics-and-behaviour"))
from diagnose import WINDOWS, Scored, block_bootstrap, read_private, table  # noqa: E402
from experiments import m3c1  # noqa: E402
from experiments.plan import SEEDS  # noqa: E402
from experiments.runner import OUTPUT, _read  # noqa: E402
from experiments.scoring import found  # noqa: E402
from pipeline.bootstrap import sampled_day_indices  # noqa: E402

LATE, NAMES, key = m3c1.LATE, list(m3c1.CANDIDATES), m3c1.key
CONDITIONS = (("", "Full labels"), (LATE, "Late labels"))
SAMPLES = np.array(sampled_day_indices(60, draws=2_000, seed=20_261_126))


def fmt(values, digits=0, percent=False):
    f = (lambda v: f"{v:.{digits}%}") if percent else (lambda v: f"{v:.{digits}f}")
    d = m3c1.spread(values)
    sd = f"{100 * d['sd']:.2f} pts" if percent else f"{d['sd']:.{max(digits, 1)}f}"
    return f"{f(d['mean'])} ± {sd} ({f(d['min'])} to {f(d['max'])}, median {f(d['median'])})"


def day_interval(difference):
    totals = difference.ravel()[SAMPLES].sum(axis=1)
    return np.percentile(totals, (2.5, 97.5))


def each(values, sign=False):
    return " / ".join(f"{v:+d}" if sign else str(v) for v in values)


def main():
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    s = Scored()
    original = {n: r for n, (_, r) in m3c1.load_originals(s.data).items()}
    run = OUTPUT / "m3c1"
    summary = _read(run / "summary-M3c1.json")
    reports, chosen = {}, {}
    for name, sha in summary["setups"].items():
        report = _read(run / f"setup-{sha[:16]}.json")
        assert report["setup_sha256"] == sha == m3c1.setups()[name].sha256()
        scores = np.concatenate([read_private(run, report, w.name) for w in WINDOWS])
        reports[name], chosen[name] = report, s.queue(scores)
        assert int((chosen[name] & s.fraud).sum()) == sum(found(report))
    assert len(reports) == 70
    group = s.group(0)[0]
    known, late_known = group == "S1", s.group(28)[0] == "S1"
    product = np.array([s.data.table.released[i].get("ProductCD") for i in s.rows], dtype=object)
    region = np.array([s.data.table.released[i].get("addr1") in (None, "") for i in s.rows])
    slices = {"First fraud": ~known, "Unseen card1": ~s.seen, "Product C": product == "C",
              "Product W": product == "W", "Region missing": region}
    hits = lambda k, m: int((chosen[k] & s.fraud & m).sum())
    total = lambda n, late, b="0.01": [sum(found(reports[key(n, x, late)], b)) for x in SEEDS]
    frauds = int(s.fraud.sum())

    print("# M3c-1 results\n\n**Added 24 December 2026.** \"Late labels\" means the last 28 fitting days were "
          "removed. It is a sensitivity test, not proof of real reporting delays. In the six-rule table, "
          "rule 4 uses these sampled runs and the other rules use the earlier unsampled runs. Rule sources "
          "and direct N3, N2 and L5 comparisons: [closure.md](closure.md).\n\nList", m3c1.m3c1_sha256())
    print("Code:", ", ".join(sorted({r["code_commit"] for r in reports.values()})))
    same = all(len({summary["samples"][key(n, x, late)][w.name]["sample"] for n in NAMES}) == 1
               for x in SEEDS for late, _ in CONDITIONS for w in WINDOWS)
    different = len({v[w.name]["sample"] for v in summary["samples"].values() for w in WINDOWS})
    print(f"\nEvery setup sampled the same rows within each seed, window and condition: {same}. "
          f"Different samples: {different} of {5 * 2 * 3} expected.")
    print("\nCells show mean ± standard deviation over five seeds (lowest to highest, median).")

    for late, title in CONDITIONS:
        print(f"\n## {title}: every seed\n\nFrauds found in 1,848 reviews.")
        table(("Setup", *SEEDS, "Mean ± sd (range, median)", "Unsampled result"), [
            [n, *total(n, late), fmt(total(n, late), 1), sum(found(original[n + late]))] for n in NAMES])
        ap = lambda k: np.mean([w["score"]["average_precision"] for w in reports[k]["windows"]])
        print()
        table(("Setup", "False positives", "Missed", "Precision", "Recall", "Average precision"), [
            [n, fmt([1848 - v for v in total(n, late)], 1), fmt([frauds - v for v in total(n, late)], 1),
             fmt([v / 1848 for v in total(n, late)], 1, True), fmt([v / frauds for v in total(n, late)], 2, True),
             fmt([ap(key(n, x, late)) for x in SEEDS], 4)] for n in NAMES])
        print("\nAverage precision, every seed:")
        table(("Setup", *SEEDS), [[n, *(f"{ap(key(n, x, late)):.4f}" for x in SEEDS)] for n in NAMES])
        print("\nSlices, frauds found, every seed, then mean ± sd. Reviews spent are means.")
        table(("Setup", *(f"{k} ({int((m & s.fraud).sum()):,})" for k, m in slices.items())), [
            [n, *(f"{each([hits(key(n, x, late), m) for x in SEEDS])}; "
                  f"{fmt([hits(key(n, x, late), m) for x in SEEDS], 1)}; reviews "
                  f"{np.mean([(chosen[key(n, x, late)] & m).sum() for x in SEEDS]):.0f}"
                  for m in slices.values())] for n in NAMES])
        print()
        proxies = lambda k: Counter(s.card[chosen[k] & s.fraud])
        top = lambda k: sum(v for _, v in proxies(k).most_common(10)) / sum(proxies(k).values())
        table(("Setup", "First-fraud recall", "No label at 28 days, frauds", "Different proxies found",
               "Top 10 proxies' share", "Reviews on known-risk cards"), [
            [n, fmt([hits(key(n, x, late), ~known) / 588 for x in SEEDS], 1, True),
             fmt([hits(key(n, x, late), ~late_known) for x in SEEDS], 1),
             fmt([len(proxies(key(n, x, late))) for x in SEEDS], 1),
             fmt([top(key(n, x, late)) for x in SEEDS], 1, True),
             fmt([(chosen[key(n, x, late)] & known).sum() / 1848 for x in SEEDS], 1, True)] for n in NAMES])
        print("\nOther budgets, mean ± sd:")
        table(("Setup", "0.5%", "2%", "5%"), [
            [n, *(fmt(total(n, late, b), 1) for b in ("0.005", "0.02", "0.05"))] for n in NAMES])

    diff = {(a, b, late): m3c1.mean_daily_difference([reports[key(a, x, late)] for x in SEEDS],
                                                      [reports[key(b, x, late)] for x in SEEDS])
            for a, b in [*((a, b) for a in NAMES for b in NAMES if a != b)] for late, _ in CONDITIONS}
    seed_diff = lambda a, b, late: [x - y for x, y in zip(total(a, late), total(b, late))]

    print("\n## Against A0, matched seeds")
    rows = []
    for late, title in CONDITIONS:
        for n in NAMES[1:]:
            d = seed_diff(n, "A0", late)
            low, high = day_interval(diff[n, "A0", late])
            rows.append([title, n, each(d, True), f"{np.mean(d):+.1f}", f"{100 * np.mean(d) / 1848:+.2f}",
                         f"{sum(v > 0 for v in d)}/{sum(v < 0 for v in d)}/{sum(v == 0 for v in d)}",
                         f"{min(d):+d}", f"{low:+.0f} to {high:+.0f}"])
    table(("Labels", "Setup", "Extra by seed", "Mean", "Points", "Seeds won/lost/tied", "Worst seed",
           "95% over days"), rows)
    print("\nFall from full to late labels, seed means:")
    table(("Setup", "Full", "Late", "Change"), [
        [n, f"{np.mean(total(n, '')):.1f}", f"{np.mean(total(n, LATE)):.1f}",
         f"{np.mean(total(n, LATE)) / np.mean(total(n, '')) - 1:.1%}"] for n in NAMES])

    print("\n## N2 and P1, direct comparisons")
    rows = []
    for a, others in (("N2", ("A2", "L5", "N3", "B4", "P1")), ("P1", ("N2", "N3")), ("L5", ("A2", "N3", "B4")),
                      ("N3", ("A2",)), ("B4", ("A2",))):
        for b in others:
            for late, title in CONDITIONS:
                d = seed_diff(a, b, late)
                low, high = day_interval(diff[a, b, late])
                rows.append([f"{a} against {b}", title, each(d, True), f"{np.mean(d):+.1f}",
                             f"{sum(v > 0 for v in d)} of 5", f"{low:+.0f} to {high:+.0f}",
                             " / ".join(f"{v:+.1f}" for v in diff[a, b, late].sum(axis=1))])
    table(("Pair", "Labels", "Extra by seed", "Mean", "Seeds won", "95% over days", "Mean by window"), rows)

    print("\n## Each window, seed values and mean")
    for late, title in CONDITIONS:
        table((title, *(f"{w.name} by seed" for w in WINDOWS), "Mean W1 / W2 / W3", "Unsampled"), [
            [n, *(each([found(reports[key(n, x, late)])[i] for x in SEEDS]) for i in range(3)),
             " / ".join(f"{np.mean([found(reports[key(n, x, late)])[i] for x in SEEDS]):.1f}" for i in range(3)),
             each(found(original[n + late]))] for n in NAMES])

    print("\n## Where N2's late-label lead over A2 comes from\n\nMeans over five seeds.")
    share = np.zeros(len(s.rows))
    for x in SEEDS:
        share += (chosen[key("N2", x, LATE)].astype(int) - chosen[key("A2", x, LATE)]) * s.fraud / 5
    rows = []
    for label, m in (("All windows", np.ones(len(share), bool)), *((w.name, s.window == w.name) for w in WINDOWS)):
        days = np.array([share[m & (s.days == d)].sum() for d in sorted(set(s.days[m]))])
        cards = {}
        for c, v in zip(s.card[m & (share != 0)], share[m & (share != 0)]):
            cards[c] = cards.get(c, 0) + v
        c = np.sort(list(cards.values()))[::-1]
        by = lambda q: f"{share[m & q].sum():+.1f}"
        rows.append([label, f"{share[m].sum():+.1f}", f"{(days > 0).sum()}/{(days < 0).sum()}/{(days == 0).sum()}",
                     f"{share[m].sum() - np.sort(days)[-5:].sum():+.1f}", f"{c[:5].sum():+.1f}",
                     f"{c[:10].sum():+.1f}", *(by(product == p) for p in "CHRSW"), by(late_known), by(~late_known)])
    table(("Part", "Extra", "Days up/down/level", "Without best 5 days", "Top 5 proxies", "Top 10 proxies",
           "C", "H", "R", "S", "W", "Label known at 28 days", "Not known"), rows)

    print("\n## Leave one window out, mean extra frauds")
    rows = []
    for late, title in CONDITIONS:
        for a, b in [*((n, "A0") for n in NAMES[1:]), ("N2", "L5"), ("N2", "A2"), ("P1", "N2")]:
            by = diff[a, b, late].sum(axis=1)
            rows.append([title, f"{a} against {b}", f"{by.sum():+.1f}",
                         *(f"{by.sum() - by[i]:+.1f}" for i in (2, 1, 0))])
    table(("Labels", "Pair", "All", "W1 + W2", "W1 + W3", "W2 + W3"), rows)
    rows = []
    for late, title in CONDITIONS:
        means = {n: np.mean([found(reports[key(n, x, late)]) for x in SEEDS], axis=0) for n in NAMES}
        for label, keep in (("All", (0, 1, 2)), ("W1 + W2", (0, 1)), ("W1 + W3", (0, 2)), ("W2 + W3", (1, 2))):
            rows.append([title, label, ", ".join(f"{n} {means[n][list(keep)].sum():.0f}" for n in sorted(
                NAMES, key=lambda n: -means[n][list(keep)].sum()))])
    table(("Labels", "Windows", "Order"), rows)

    print("\n## Block bootstrap of seed-averaged differences")
    rows = []
    for late, title in CONDITIONS:
        for a, b in [*((n, "A0") for n in NAMES[1:]), *((n, "A2") for n in ("B4", "L5", "N2", "N3", "P1")),
                     *((n, "N2") for n in ("L5", "N3", "B4", "P1"))]:
            d = diff[a, b, late]
            low, high = day_interval(d)
            rows.append([title, f"{a} against {b}", f"{d.sum():+.1f}", f"{low:+.0f} to {high:+.0f}",
                         *(f"{r['low']:+.0f} to {r['high']:+.0f} ({r['at_or_below_zero']:.1%})"
                           for r in (block_bootstrap(d, k) for k in (3, 7, 14)))])
    table(("Labels", "Pair", "Mean extra", "Whole days", "3-day blocks (share at or below zero)", "7-day",
           "14-day"), rows)
    print("\nTwo kinds of variation, extra frauds against A0:")
    table(("Labels", "Setup", "Sd across seeds", "Sd across resampled days"), [
        [title, n, f"{np.std(seed_diff(n, 'A0', late), ddof=1):.1f}",
         f"{diff[n, 'A0', late].ravel()[SAMPLES].sum(axis=1).std(ddof=1):.1f}"]
        for late, title in CONDITIONS for n in NAMES[1:]])

    print("\n## Six rules")
    rows, eligible = [], []
    for n in NAMES[1:]:
        e = m3c1.eligibility(n, original, reports)
        mark = lambda i, text: ("PASS " if list(e["rules"].values())[i] else "FAIL ") + text
        points = [100 * v / r for v, r in zip(e["main"]["extra_by_window"], e["main"]["reviews_by_window"])]
        rows.append([n, mark(0, f"{e['main']['extra_found']:+d} ({100 * e['main']['extra_found'] / 1848:+.2f} pts)"),
                     mark(1, f"{e['main']['extra_interval_95']['lower']:+.0f}"),
                     mark(2, " / ".join(f"{p:+.2f}" for p in points)), mark(3, each(e["seed_gains"], True)),
                     mark(4, f"{e['late']['extra_found']:+d}"),
                     mark(5, f"{e['main']['mean_average_precision_change']:+.4f}"),
                     "yes" if e["eligible"] else "no, reference only" if n in m3c1.REFERENCE_ONLY else "no"])
        if e["eligible"]:
            eligible.append(n)
    table(("Setup", "1. At least +56", "2. Lower end above 0", "3. Windows, points", "4. Each seed",
           "5. Late labels", "6. AP", "Eligible"), rows)
    order = sorted(eligible, key=lambda n: -np.mean(total(n, LATE)))
    first = lambda n: np.mean([hits(key(n, x), ~known) for x in SEEDS])
    print("\nOrder by mean late-label frauds:", ", ".join(f"{n} {np.mean(total(n, LATE)):.1f}" for n in order))
    if order:
        leader, shortlist = order[0], [order[0]]
        for n in order[1:]:
            low, high = day_interval(diff[leader, n, LATE])
            level = low <= 0 <= high
            better = np.mean(total(n, "")) > np.mean(total(leader, "")) or first(n) > first(leader)
            shortlist += [n] if level and better else []
            print(f"\n{leader} against {n}, late: {low:+.0f} to {high:+.0f}. "
                  f"{'Level' if level else 'Separated'}. Better on full labels or first frauds: {better}.")
        print("\nShortlist by the written rule:", ", ".join(shortlist))

    print("\n## Resources, five seeds together")
    rows = []
    for n in NAMES:
        mine = [reports[key(n, x, late)] for x in SEEDS for late, _ in CONDITIONS]
        t = lambda k: sum(w["timing"][k] for r in mine for w in r["windows"])
        size = [w["model_bytes"] / 1e6 for r in mine for w in r["windows"]]
        rows.append([n, 30, f"{sum(r['seconds'] for r in mine) / 60:.1f}", f"{t('fit') / 30:.1f}",
                     f"{t('predict') / 30:.2f}", f"{max(r['peak_memory_bytes'] for r in mine) / 1e6:.0f}",
                     f"{min(size):.1f} to {max(size):.1f}"])
    table(("Setup", "Fits", "Minutes", "Seconds per fit", "Seconds to score a window", "Peak MB",
           "Model MB"), rows)
    print("\nTotal machine minutes:", round(sum(r["seconds"] for r in reports.values()) / 60, 1))


if __name__ == "__main__":
    main()
