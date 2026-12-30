"""Turn the sealed M3b-2 runs into tables. Fits nothing, prints totals only.

  python docs/research/m3b2-family-attribution/analyse.py
"""

import numpy as np

from clarify import OUTPUT, WINDOWS, Scored, _read, table
from diagnose import block_bootstrap, read_private
from experiments import m3b, m3b2
from experiments.features import FAMILIES, NAMES
from experiments.scoring import compare, family_rule, found, promotion_rules

LATE = m3b2.LATE


def interval(c):
    return f"{c['extra_interval_95']['lower']:+.0f} to {c['extra_interval_95']['upper']:+.0f}"


def load(s):
    summary = _read(OUTPUT / "m3b2" / "summary-M3b2.json")
    where = {name: ("m3b", m3b.setups()[name].sha256()) for name in (
        "A0" + LATE, "A2" + LATE, "N1", "N1" + LATE, "N2", "N2" + LATE, "N3", "N3" + LATE, "N4")}
    where |= {name: ("m3b2", sha) for name, sha in summary["setups"].items()}
    reports = dict(s.reports)
    for name, (run, sha) in where.items():
        report = _read(OUTPUT / run / f"setup-{sha[:16]}.json")
        assert report["setup_sha256"] == sha
        reports[name] = report
        s.scores[name] = np.concatenate([read_private(OUTPUT / run, report, w.name) for w in WINDOWS])
        s.chosen[name] = s.queue(s.scores[name])
        assert int((s.chosen[name] & s.fraud).sum()) == sum(found(report))
    return reports, summary


def main():
    s = Scored()
    reports, summary = load(s)
    new = [n for n in reports if not n.endswith(LATE)]
    order = ["A0", "A2", *(f"B{i}" for i in range(1, 6)), "N2", *(f"L{i}" for i in range(1, 6)),
             "N1", "N3", "N4", "P1", "P2", *sorted(n for n in new if n.startswith("C"))]
    assert set(order) == set(new) and {n + LATE for n in order} == set(reports) - set(new)
    group = s.group(0)[0]
    first, known = s.fraud & (group != "S1"), group == "S1"
    late_group = s.group(28)[0] == "S1"
    hit = lambda n, m: int((s.chosen[n] & s.fraud & m).sum())
    print("# M3b-2 results\n\nList", m3b2.m3b2_sha256())
    print("Code:", ", ".join(sorted({reports[n]["code_commit"] for n in summary["setups"]})))
    print("Fits:", 3 * len(summary["setups"]), "| Effects:", summary["effects"])
    print("Combinations:", summary["combinations"])
    for late, title in (("", "All fitting days"), (LATE, "Gap 28: last 28 fitting days removed")):
        print(f"\n## {title}, 1,848 reviews, {s.fraud.sum():,} frauds")
        rows = []
        for n in order:
            r = reports[n + late]
            against = {o: compare(r, reports[o + late]) for o in ("A0", "A2", "N2")}
            c = against["A0"]
            ap = np.mean([w["score"]["average_precision"] for w in r["windows"]])
            rows.append([n, r["windows"][2]["encoder"]["columns"] if n != "A0" else 16, c["found"],
                         c["reviews"] - c["found"], int(s.fraud.sum()) - c["found"],
                         f"{c['found'] / c['reviews']:.1%}", f"{c['found'] / s.fraud.sum():.2%}", f"{ap:.4f}",
                         " / ".join(map(str, found(r))),
                         *(f"{against[o]['extra_found']:+d} ({interval(against[o])})" for o in against),
                         *(f"{against[o]['days_won']}/{against[o]['days_lost']}/{against[o]['days_tied']}"
                           for o in ("A0", "A2")),
                         *(sum(found(r, b)) for b in ("0.005", "0.02", "0.05"))])
        table(("Setup", "Inputs", "Found", "False positives", "Missed", "Precision", "Recall", "Mean AP",
               "W1 / W2 / W3", "vs A0 (95%)", "vs A2 (95%)", "vs N2 (95%)", "Days vs A0", "Days vs A2",
               "0.5%", "2%", "5%"), rows)
        product = np.array([s.data.table.released[i].get("ProductCD") for i in s.rows], dtype=object)
        region = np.array([s.data.table.released[i].get("addr1") in (None, "") for i in s.rows])
        parts = {"First fraud": first | (~s.fraud & ~known), "Unseen card1": ~s.seen, "Product C": product == "C",
                 "Product W": product == "W", "Region missing": region}
        print("\nFrauds found / reviews spent. \"First fraud\" counts all reviews on cards with no known fraud.")
        table(("Setup", *(f"{k} ({(m & s.fraud).sum():,} frauds)" for k, m in parts.items()),
               "First-fraud recall", "No label at 28 days", "Different proxies", "Reviews on known-risk cards"), [
            [n, *(f"{hit(n + late, m)} / {(s.chosen[n + late] & m).sum()}" for m in parts.values()),
             f"{hit(n + late, first) / first.sum():.1%}", hit(n + late, ~late_group),
             len(set(s.card[s.chosen[n + late] & s.fraud])),
             f"{(s.chosen[n + late] & known).sum() / 1848:.1%}"] for n in order])

    print("\n## Family labels")
    rows = []
    for i, f in enumerate(FAMILIES, 1):
        for late in ("", LATE):
            add = compare(reports[f"B{i}{late}"], reports[f"A2{late}"])
            keep = compare(reports[f"N2{late}"], reports[f"L{i}{late}"])
            a, k = family_rule(add), family_rule(keep)
            label = {(1, 1): "Helps on its own and in the mix", (0, 1): "Only helps in the mix",
                     (1, 0): "Overlaps with other families", (0, 0): "No help shown"}[a, k]
            by = lambda c: " / ".join(f"{e:+d}" for e in c["extra_by_window"])
            rows.append([f, "all days" if not late else "gap 28",
                         f"{add['extra_found']:+d} ({interval(add)})", by(add),
                         f"{keep['extra_found']:+d} ({interval(keep)})", by(keep),
                         f"{hit(f'B{i}{late}', first) - hit(f'A2{late}', first):+d}",
                         f"{hit(f'N2{late}', first) - hit(f'L{i}{late}', first):+d}", label])
    table(("Family", "Condition", "Added to A2 (95%)", "By window", "Kept in N2 (95%)", "By window",
           "First frauds, added", "First frauds, kept", "Label"), rows)
    for late in ("", LATE):
        alone = sum(sum(found(reports[f"B{i}{late}"])) - sum(found(reports["A2" + late])) for i in range(1, 6))
        print(f"\nSum of the five separate gains{late}: {alone:+d}. All together: "
              f"{sum(found(reports['N2' + late])) - sum(found(reports['A2' + late])):+d}.")

    print("\n## Promotion rules against A0, and the shortlist rule")
    score, passes, rows = {}, {}, []
    for n in order[1:]:
        c, d = compare(reports[n], reports["A0"]), compare(reports[n + LATE], reports["A0" + LATE])
        rules = promotion_rules(c, [], d)["rules"]
        rules.pop("4_every_seed_gains")
        passes[n] = all(rules.values())
        score[n] = sum(found(reports[n])), sum(found(reports[n + LATE])), hit(n, first)
        worst = min(100 * e / r for e, r in zip(c["extra_by_window"], c["reviews_by_window"]))
        rows.append([n, *score[n], f"{c['extra_found']:+d}", f"{c['extra_interval_95']['lower']:+.0f}",
                     f"{worst:+.2f}", f"{d['extra_found']:+d}", f"{c['mean_average_precision_change']:+.4f}",
                     "yes" if passes[n] else "no: " + ", ".join(k[0] for k, v in rules.items() if not v)])
    score["A0"] = sum(found(reports["A0"])), sum(found(reports["A0" + LATE])), hit("A0", first)
    beaten = {n: [o for o in score if o != n and all(a >= b for a, b in zip(score[o], score[n]))]
              for n in score}
    for row in rows:
        row.append("nobody" if not beaten[row[0]] else ", ".join(beaten[row[0]]))
    table(("Setup", "Found", "Found, gap 28", "First frauds", "1. Extra", "2. Lower end", "3. Worst window",
           "5. Extra, gap 28", "6. AP", "Passes 1, 2, 3, 5, 6", "Beaten or matched on all three by"), rows)
    kept = ["A0", "A2", "N2", "N3"]
    extra = sorted((n for n in passes if passes[n] and not beaten[n] and n not in kept),
                   key=lambda n: (-score[n][1], -score[n][2]))
    print("\nQualify:", extra, "| Added to the shortlist:", extra[:2])

    print("\n## Block bootstrap for the shortlist")
    rows = []
    short = ["A2", "N2", "N3", *extra[:2]]
    for late in ("", LATE):
        pairs = [(n, "A0") for n in short] + [(n, o) for o in ("A2", "N2") for n in short if n not in ("A2", o)]
        for n, o in pairs:
            c = compare(reports[n + late], reports[o + late])
            parts = s.windows_of(s.chosen[n + late], s.chosen[o + late])
            cells = [f"{b['low']:+.0f} to {b['high']:+.0f} ({b['at_or_below_zero']:.1%})"
                     for b in (block_bootstrap(parts, k) for k in (3, 7, 14))]
            rows.append([f"{n} against {o}", "gap 28" if late else "all days", f"{c['extra_found']:+d}",
                         interval(c), *cells])
    table(("Pair", "Condition", "Extra", "95%, whole days", "3-day blocks (share at or below zero)",
           "7-day", "14-day"), rows)

    print("\n## Share of model gain, W3")
    rows = []
    for late in ("", LATE):
        for n in ("A2", "N1", "N2", "N3", "N4", "P1", "P2", *extra[:2]):
            facts = reports[n + late]["windows"][2]["columns_by_input"]["columns_splits_gain"]
            total = sum(v[2] for v in facts.values())
            share = lambda names: f"{sum(facts[k][2] for k in names if k in facts) / total:.0%}"
            top = sorted(facts.items(), key=lambda kv: -kv[1][2])[:5]
            rows.append([n + late, *(share((k,)) for k in ("card1", "card2", "card3", "card5", "addr1")),
                         share(("P_emaildomain", "R_emaildomain")),
                         share(("card1_prior_count", "card1_prior_mean_amount", "proxy_prior_count",
                                "proxy_prior_mean_amount")), share(NAMES),
                         ", ".join(f"{k} {v[2] / total:.0%}" for k, v in top)])
    table(("Setup", "card1", "card2", "card3", "card5", "addr1", "Emails", "Released history", "Behaviour",
           "Top five"), rows)
    print("\n## Resources, three windows")
    table(("Setup", "Total s", "Fit s", "Predict s", "Peak MB", "Model MB"), [
        [n, f"{r['seconds']:.0f}", *(f"{sum(w['timing'][k] for w in r['windows']):.1f}" for k in ("fit", "predict")),
         f"{r['peak_memory_bytes'] / 1e6:.0f}", " / ".join(f"{w['model_bytes'] / 1e6:.1f}" for w in r["windows"])]
        for n, r in reports.items()])


if __name__ == "__main__":
    main()
