"""Turn the sealed M3b runs into tables. Fits nothing, prints totals only.

  python docs/research/m3b-diagnostics-and-behaviour/analyse.py
"""

import numpy as np

from diagnose import OUTPUT, WINDOWS, Scored, _read, block_bootstrap, read_private, table
from experiments import m3b
from experiments.scoring import compare, family_rule, found, no_large_window_loss


def interval(c):
    return f"{c['extra_interval_95']['lower']:+.0f} to {c['extra_interval_95']['upper']:+.0f}"


def load(s):
    reports = dict(s.reports)
    for name, setup in m3b.setups().items():
        report = _read(OUTPUT / "m3b" / f"setup-{setup.sha256()[:16]}.json")
        assert report["setup_sha256"] == setup.sha256()
        reports[name] = report
        s.scores[name] = np.concatenate([read_private(OUTPUT / "m3b", report, w.name) for w in WINDOWS])
        s.chosen[name] = s.queue(s.scores[name])
        assert int((s.chosen[name] & s.fraud).sum()) == sum(found(report))
    return reports


def main():
    s = Scored()
    reports = load(s)
    print("# M3b training results\n\nList", m3b.m3b_sha256())
    print("Code:", ", ".join(sorted({r["code_commit"] for n, r in reports.items() if n not in ("A0", "A2")})))
    known = {d: s.group(d)[0] == "S1" for d in (0, 28)}
    print("\n## Every setup, 1,848 reviews at 1%")
    rows = []
    for name, r in reports.items():
        c, m = compare(r, reports["A0"]), s.chosen[name]
        ap = np.mean([w["score"]["average_precision"] for w in r["windows"]])
        rows.append([name, c["found"], c["reviews"] - c["found"], f"{c['found'] / c['reviews']:.1%}",
                     f"{c['found'] / s.fraud.sum():.2%}", f"{ap:.4f}", " / ".join(map(str, found(r))),
                     f"{c['extra_found']:+d}", interval(c), int((m & s.fraud & ~known[0]).sum()),
                     int((m & s.fraud & ~known[28]).sum()), int((m & s.fraud & ~s.seen).sum()),
                     *(sum(found(r, b)) for b in ("0.005", "0.02", "0.05"))])
    table(("Setup", "Found", "False positives", "Precision", "Recall", "Mean AP", "W1 / W2 / W3",
           "vs A0, all days", "95%", "No known fraud, delay 0", "No known fraud, delay 28",
           "Unseen card1", "Found at 0.5%", "2%", "5%"), rows)

    print("\n## Fitting rows")
    table(("Setup", *(f"{w.name} days, rows, frauds" for w in WINDOWS)), [
        [name, *(f"{w['fit_days'][0]}-{w['fit_days'][1]}, {w['fit_rows']:,}, {w['fit_positives']:,}"
                 for w in reports[name]["windows"])]
        for name in ("A0 gap 7", "A0 gap 14", "A0 gap 28", "A0 random_rows 28", "A0 recent_days 28", "N1")])

    pairs = [(f"A2 {x}", f"A0 {x}") for x in ("gap 7", "gap 14", "gap 28", "random_rows 28", "recent_days 28")]
    pairs = [("A2", "A0"), *pairs]
    pairs += [(f"{n} {a}", f"{n} {b}") for n in ("A0", "A2") for a, b in (
        ("gap 28", "random_rows 28"), ("gap 28", "recent_days 28"))]
    pairs += [(n, "A2") for n in ("N1", "N2", "N3", "N4")] + [("N3", "N2"), ("N3", "N1"), ("N4", "N1")]
    pairs += [(n, "A0") for n in ("N1", "N2", "N3", "N4")]
    pairs += [(f"{n} gap 28", f"{o} gap 28") for o in ("A2", "A0") for n in ("N1", "N2", "N3")]
    pairs += [("N3 gap 28", "N2 gap 28")]
    print("\n## Pairs")
    rows = []
    for new, old in pairs:
        c = compare(reports[new], reports[old])
        parts = s.windows_of(s.chosen[new], s.chosen[old])
        b = block_bootstrap(parts, 3), block_bootstrap(parts, 7)
        rows.append([f"{new} against {old}", f"{c['extra_found']:+d}", interval(c),
                     *(f"{x['low']:+.0f} to {x['high']:+.0f}" for x in b),
                     " / ".join(f"{e:+d}" for e in c["extra_by_window"]),
                     f"{c['days_won']}/{c['days_lost']}/{c['days_tied']}",
                     f"{c['mean_average_precision_change']:+.4f}",
                     "yes" if family_rule(c) else "no", "yes" if no_large_window_loss(c) else "no"])
    table(("Pair", "Extra", "95%, whole days", "3-day blocks", "7-day blocks", "W1 / W2 / W3",
           "Days won/lost/tied", "AP change", "Beats", "No window loses over 2 points"), rows)

    names = ("A0", "A2", "N1", "N2", "N3", "N4", "A0 gap 28", "A2 gap 28", "N1 gap 28", "N2 gap 28",
             "N3 gap 28")
    print("\n## Groups at two assumed delays, frauds found / reviews")
    for d in (0, 28):
        group, _ = s.group(d)
        table((f"Delay {d}", "Frauds", *names), [
            [g, int(((group == g) & s.fraud).sum()),
             *(f"{(s.chosen[n] & (group == g) & s.fraud).sum()} / {(s.chosen[n] & (group == g)).sum()}"
               for n in names)] for g in ("U", "S0", "S1")])
    print("\n## Known risk excluded (delay 0 and 28), ranked again, frauds found in 1,848")
    table(("Delay", *names), [[d, *(int((s.queue(s.scores[n], allowed=~known[d]) & s.fraud).sum())
                                   for n in names)] for d in (0, 28)])
    product = np.array([s.data.table.released[i].get("ProductCD") for i in s.rows], dtype=object)
    print("\n## By product, frauds found / reviews")
    table(("Product", "Frauds", *names[:6]), [
        [p, int(((product == p) & s.fraud).sum()),
         *(f"{(s.chosen[n] & (product == p) & s.fraud).sum()} / {(s.chosen[n] & (product == p)).sum()}"
           for n in names[:6])] for p in ("C", "H", "R", "S", "W")])

    print("\n## Top inputs by share of gain, W3")
    rows = []
    for n in ("A2", "N1", "N2", "N3", "N4"):
        facts = reports[n]["windows"][2]["columns_by_input"]["columns_splits_gain"]
        total = sum(v[2] for v in facts.values())
        best = sorted(facts.items(), key=lambda kv: -kv[1][2])[:8]
        rows.append([n, ", ".join(f"{k} {v[2] / total:.0%}" for k, v in best)])
    table(("Setup", "Inputs"), rows)
    print("\n## Resources, all three windows")
    table(("Setup", "Total s", "Fit s", "Predict s", "CPU s", "Peak MB", "Model MB", "Columns"), [
        [n, f"{r['seconds']:.0f}", *(f"{sum(w['timing'][k] for w in r['windows']):.1f}"
                                    for k in ("fit", "predict", "cpu")), f"{r['peak_memory_bytes'] / 1e6:.0f}",
         " / ".join(f"{w['model_bytes'] / 1e6:.1f}" for w in r["windows"]),
         r["windows"][2]["encoder"]["columns"]] for n, r in reports.items()])


if __name__ == "__main__":
    main()
