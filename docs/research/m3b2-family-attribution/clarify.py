"""Rule R slot by slot, the meaning of "first fraud", and the promotion rules. Fits nothing.

  python docs/research/m3b2-family-attribution/clarify.py
"""

from collections import Counter
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "m3b-diagnostics-and-behaviour"))
from diagnose import DAY, OUTPUT, WINDOWS, Scored, _read, known_history, table  # noqa: E402
from experiments import m3b  # noqa: E402
from experiments.diagnostics import rule_queue  # noqa: E402
from experiments.scoring import compare, promotion_rules  # noqa: E402


def rule_r(s):
    print("# M3b findings, clarified\n\n## 1. Rule R, slot by slot")
    rows, crowd = [], []
    for name, d in (("0", 0), ("1 hour", 1 / 24), ("7 days", 7), ("14 days", 14), ("28 days", 28)):
        group, latest = known_history(s.all_card, s.data.table.times, s.data.labels, d)
        known, late = (group == "S1")[s.rows], latest[s.rows]
        q = rule_queue(s.days, s.times, s.ids, s.slots, late, s.scores["A0"])
        first, rest = q & known, q & ~known
        # Direction: inside a day, nothing left out may have a more recent known fraud.
        for day in s.slots:
            i = s.days == day
            age = s.times - late
            if (first & i).any() and (known & ~q & i).any():
                assert age[first & i].max() <= age[known & ~q & i].min()
        spare = min(int((known & (s.days == day)).sum()) - n for day, n in s.slots.items())
        tp = int((first & s.fraud).sum())
        cards = Counter(s.card[first])
        rows.append([name, f"{known.sum():,}", f"{s.fraud[known].mean():.1%}", int(q.sum()),
                     int(first.sum()), int(rest.sum()), f"{tp} ({tp / first.sum():.1%})",
                     f"{(rest & s.fraud).sum()}" if rest.any() else "none used", spare])
        crowd.append([name, len(cards), *(f"{sum(n for _, n in cards.most_common(k)) / first.sum():.0%}"
                                          for k in (1, 5, 10)), int(sum(n > 1 for n in cards.values()))])
    table(("Assumed delay", "Payments on known-risk cards", "Fraud share of those", "Slots",
           "Used by priority", "Used by A0 fallback", "Frauds from priority", "Frauds from fallback",
           "Smallest daily surplus of known-risk payments"), rows)
    table(("Assumed delay", "Different proxies prioritised", "Top 1 share", "Top 5", "Top 10",
           "Proxies picked more than once"), crowd)
    print("\nFraud share by time since the last earlier fraud on the card, all scored payments:")
    _, latest = s.group(0)
    age = (s.times - latest) / 3600
    bands = ((0, .1), (.1, 1), (1, 24), (24, 168), (168, 169), (169, 336), (336, 672), (672, 1e9))
    table(("Hours since", "Payments", "Frauds", "Fraud share"), [
        [f"{a:g} to {b:g}" if b < 1e9 else f"over {a:g}", f"{m.sum():,}", int((m & s.fraud).sum()),
         f"{s.fraud[m].mean():.1%}"] for a, b in bands
        if (m := (latest >= 0) & (age > a) & (age <= b)).any()])


def first_fraud(s):
    print("\n## 2. First fraud, four meanings\n\nEligible frauds: "
          f"{s.fraud.sum():,}, on {len(set(s.card[s.fraud]))} proxies.")
    group, latest = s.group(0)
    never = s.fraud & (latest < 0)
    age = (s.times - latest) / DAY
    rows = [["A. No earlier fraud on the proxy since the data began", never]]
    rows += [[f"B. No fraud on the proxy in the previous {d} days", s.fraud & ((latest < 0) | (age > d))]
             for d in (7, 28, 40)]
    rows += [[f"C. No label assumed available, delay {d}", s.fraud & (s.group(d)[0] != "S1")]
             for d in (7, 28)]
    table(("Meaning", "Frauds", "Different proxies", "A0 selected", "A2 selected"), [
        [n, int(m.sum()), len(set(s.card[m])), *(int((c & m).sum()) for c in s.chosen.values())]
        for n, m in rows] + [["D. First fraud each setup selected on a proxy", "-", "-",
                             *(len(set(s.card[c & s.fraud])) for c in s.chosen.values())]])
    print("\nGroup A split: first payment ever seen on the proxy", int((never & (group == "U")).sum()),
          "| earlier non-fraud payments", int((never & (group == "S0")).sum()))
    began = {}
    for card, day in zip(s.all_card, s.data.table.days.tolist()):
        began.setdefault(card, day)
    start = np.array([began[c] for c in s.card])
    print("\nLeft-censoring. The data starts on day 1, so earlier frauds are invisible.")
    table(("Window", "Days of history before it", "Group A frauds", "Share of the window's frauds",
           "Proxy already active in days 1 to 7", "Group A if only 40 days of history were kept"), [
        [w.name, w.score_first - 1, int((never & m).sum()), f"{(never & m).sum() / (s.fraud & m).sum():.1%}",
         int((never & m & (start <= 7)).sum()),
         int((s.fraud & m & ((latest < 0) | (latest < (s.days - 40) * DAY))).sum())]
        for w in WINDOWS if (m := s.window == w.name).any()])


def promotion(s):
    print("\n## 3. Promotion rules, exact numbers against A0")
    reports = dict(s.reports)
    for name in ("N2", "N3", "A0 gap 28", "A2 gap 28", "N2 gap 28", "N3 gap 28"):
        reports[name] = _read(OUTPUT / "m3b" / f"setup-{m3b.setups()[name].sha256()[:16]}.json")
    rows = []
    for name in ("A2", "N2", "N3"):
        c = compare(reports[name], reports["A0"])
        late = compare(reports[f"{name} gap 28"], reports["A0 gap 28"])
        rules = promotion_rules(c, [], late)
        points = [100 * e / n for e, n in zip(c["extra_by_window"], c["reviews_by_window"])]
        rows.append([name, f"{c['extra_found']:+d} of {rules['needed_extra']} needed "
                     f"({100 * c['extra_found'] / c['reviews']:+.2f} points)",
                     f"{c['extra_interval_95']['lower']:+.1f}",
                     " / ".join(f"{p:+.2f}" for p in points), "not run", f"{late['extra_found']:+d}",
                     f"{c['mean_average_precision_change']:+.4f}",
                     sum(rules["rules"].values())])
    table(("Setup", "1. At least 3 points more", "2. Interval lower end above 0",
           "3. No window below -2 points", "4. Five seeds", "5. Gain at gap 28",
           "6. AP change at least -0.01", "Rules met"), rows)
    c = compare(reports["N2"], reports["A2"])
    print("\nSeparate M3b question, not a promotion rule. N2 against A2, points by window:",
          " / ".join(f"{100 * e / n:+.2f}" for e, n in zip(c["extra_by_window"], c["reviews_by_window"])))


if __name__ == "__main__":
    s = Scored()
    rule_r(s)
    first_fraud(s)
    promotion(s)
