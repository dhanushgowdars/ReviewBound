"""Explain M3a's +113 from saved scores. Fits nothing, prints totals only.

  python docs/research/m3b-diagnostics-and-behaviour/diagnose.py
"""

from collections import Counter
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from experiments.diagnostics import (  # noqa: E402
    DAY, GROUPS, block_bootstrap, by_day, daily_slots, known_first_queue, known_history, rule_queue,
    top_per_day,
)
from experiments.plan import ORIGINAL, WINDOWS, Setup  # noqa: E402
from experiments.runner import OUTPUT, _read, load_training_data, read_private, window_rows  # noqa: E402
from experiments.scoring import found  # noqa: E402
from pipeline.bootstrap import sampled_day_indices  # noqa: E402

DELAYS = (0, 7, 14, 28)


def table(head, rows):
    print("\n| " + " | ".join(map(str, head)) + " |\n|" + "---|" * len(head))
    for row in rows:
        print("| " + " | ".join(str(cell) for cell in row) + " |")


class Scored:
    """The 187,435 scored payments, side by side with A0's and A2's saved scores."""

    def __init__(self):
        data = load_training_data()
        t, run = data.table, OUTPUT / "m3a"
        self.data = data
        card = [row.get("card1") for row in t.released]
        self.all_card = ["" if value is None else str(value) for value in card]
        self.history = {d: known_history(self.all_card, t.times, data.labels, d) for d in DELAYS}
        parts = [window_rows(t.days, w, 0) for w in WINDOWS]
        self.rows = np.concatenate([score for _, score in parts])
        self.window = np.concatenate([[w.name] * len(p[1]) for w, p in zip(WINDOWS, parts)])
        self.days, self.times, self.ids = t.days[self.rows], t.times[self.rows], t.ids[self.rows]
        self.fraud = data.labels[self.rows] == 1
        self.card = np.array(self.all_card, dtype=object)[self.rows]
        self.slots = daily_slots(self.days)
        seen, last_fit = [], []
        for w, (fit, score) in zip(WINDOWS, parts):
            known = {self.all_card[i] for i in fit}
            latest = {}
            for i in fit[data.labels[fit] == 1]:
                latest[self.all_card[i]] = int(t.times[i])
            seen += [self.all_card[i] in known for i in score]
            last_fit += [latest.get(self.all_card[i], -1) for i in score]
        self.seen, self.last_fit = np.array(seen), np.array(last_fit)
        self.scores, self.reports = {}, {}
        for name, encoding in (("A0", "one_hot"), ("A2", "native")):
            report = _read(run / f"setup-{Setup(encoding, ORIGINAL).sha256()[:16]}.json")
            self.reports[name] = report
            self.scores[name] = np.concatenate([read_private(run, report, w.name) for w in WINDOWS])
        self.chosen = {name: self.queue(self.scores[name]) for name in self.scores}
        for name, mask in self.chosen.items():
            assert [int((mask & self.fraud & (self.window == w.name)).sum()) for w in WINDOWS] \
                == found(self.reports[name])
        self.day_list = [[d for d in range(w.score_first, w.score_last + 1)] for w in WINDOWS]

    def queue(self, *keys, allowed=None):
        return top_per_day(self.days, self.times, self.ids, self.slots, *keys, allowed=allowed)

    def group(self, delay):
        group, latest = self.history[delay]
        return group[self.rows], latest[self.rows]

    def windows_of(self, new, old):
        """Day differences in frauds selected, one list per window."""
        return [by_day(new & self.fraud, self.days, d) - by_day(old & self.fraud, self.days, d)
                for d in self.day_list]


def cell(s, mask, part):
    n, tp = int((mask & part).sum()), int((mask & part & s.fraud).sum())
    return f"{tp} / {n}" + (f" ({tp / n:.0%})" if n else "")


def interval(s, new, old):
    parts = s.windows_of(new, old)
    extra = np.concatenate(parts)
    samples = np.array(sampled_day_indices(len(extra), draws=2_000, seed=20_261_126))
    low, high = np.percentile(extra[samples].sum(axis=1), (2.5, 97.5))
    return int(extra.sum()), f"{low:+.0f} to {high:+.0f}", " / ".join(f"{p.sum():+d}" for p in parts)


def population(s):
    print("# M3b diagnostics\n\n## 1. Groups by card1 history\n\nFrauds found / reviews (precision).")
    rows = []
    for d in DELAYS:
        group, _ = s.group(d)
        for g in GROUPS:
            part = group == g
            pos = int((part & s.fraud).sum())
            tp = [int((m & part & s.fraud).sum()) for m in s.chosen.values()]
            recall = lambda n: f"{n / pos:.1%}" if pos else "-"
            rows.append([d, g, f"{part.sum():,}", pos, cell(s, s.chosen["A0"], part),
                         cell(s, s.chosen["A2"], part), recall(tp[0]), recall(tp[1]),
                         f"{tp[1] - tp[0]:+d}"])
        gain = [r[-1] for r in rows[-4:]]
        assert sum(map(int, gain)) == 113
    table(("Delay", "Group", "Payments", "Frauds", "A0", "A2", "A0 recall", "A2 recall",
           "Share of +113"), rows)
    print("\n## 2. The same, split by whether card1 was in the fitting rows (delay 0)")
    group, _ = s.group(0)
    table(("Fitting rows", "Group", "Payments", "Frauds", "A0", "A2"), [
        ["seen" if seen else "unseen", g, f"{p.sum():,}", (p & s.fraud).sum(),
         cell(s, s.chosen["A0"], p), cell(s, s.chosen["A2"], p)]
        for seen in (True, False) for g in GROUPS if (p := (s.seen == seen) & (group == g)).any()])


def ninety_four(s):
    print("\n## 3. The 94% statistic")
    age = s.days - s.last_fit // DAY
    fit_label = s.last_fit >= 0
    group, latest = s.group(0)
    rows = [("M3a: fraud on this card1 in the fitting rows, 1 to 28 days earlier", fit_label & (age <= 28)),
            ("Any fraud on this card1 in the fitting rows", fit_label),
            ("Any earlier fraud, scoring days included (S1, delay 0)", group == "S1"),
            ("S1 only because of labels after fitting ended", (group == "S1") & ~fit_label),
            ("S1 at 7 days", s.group(7)[0] == "S1"), ("S1 at 14 days", s.group(14)[0] == "S1"),
            ("S1 at 28 days", s.group(28)[0] == "S1")]
    share = lambda m, part: f"{(m & part).sum():,} ({(m & part).sum() / m.sum():.1%})"
    everything = np.ones(len(s.rows), bool)
    table(("Definition", "All payments", "All frauds", "A0 reviews", "A2 reviews"), [
        [name, share(everything, p), share(s.fraud, p), *(share(m, p) for m in s.chosen.values())]
        for name, p in rows])


def discovery(s):
    print("\n## 4. First discovery and repeats")
    first_ever = s.fraud & np.isin(s.group(0)[0], ("U", "S0"))
    rows = [["1. First observed fraud on a proxy", int(first_ever.sum()),
             *(int((m & first_ever).sum()) for m in s.chosen.values())]]
    for d in DELAYS:
        for label, groups in (("no label available", ("U", "S0")), ("a label available", ("S1",))):
            part = s.fraud & np.isin(s.group(d)[0], groups)
            rows.append([f"2. Fraud with {label}, delay {d}", int(part.sum()),
                         *(int((m & part).sum()) for m in s.chosen.values())])
    counts = {n: Counter(s.card[m & s.fraud]) for n, m in s.chosen.items()}
    everyone = Counter(s.card[s.fraud])
    rows.append(["3. First fraud a setup selected on each proxy = different proxies", len(everyone),
                 *(len(c) for c in counts.values())])
    rows.append(["Later selections on those proxies", sum(everyone.values()) - len(everyone),
                 *(sum(c.values()) - len(c) for c in counts.values())])
    for k in (1, 5, 10, 50):
        rows.append([f"Share of frauds from the top {k} proxies"] + [
            f"{sum(n for _, n in c.most_common(k)) / sum(c.values()):.0%}"
            for c in (everyone, *counts.values())])
    table(("Count", "All frauds", "A0", "A2"), rows)


def rule(s):
    print("\n## 5. Rule R and known-risk-excluded\n\nSame 1,848 slots.")
    a0, a2 = s.chosen["A0"], s.chosen["A2"]
    rows, pairs, outside, queues = [], [], [], {}
    for d in DELAYS:
        group, latest = s.group(d)
        known = group == "S1"
        args = (s.days, s.times, s.ids, s.slots, latest, s.scores["A0"])
        for name, q in (("R", rule_queue(*args)), ("R2", known_first_queue(*args))):
            queues[name, d] = q
            assert q.sum() == a0.sum()
            n, ci, w = interval(s, a2, q)
            m, ci0, _ = interval(s, q, a0)
            rows.append([name, d, int((q & s.fraud).sum()), f"{(q & s.fraud).sum() / q.sum():.1%}",
                         int((q & known).sum()), f"{m:+d}", ci0, f"{n:+d}", ci, w])
        left = {n: s.queue(s.scores[n], allowed=~known) for n in s.scores}
        n, ci, w = interval(s, left["A2"], left["A0"])
        short = sum(1 for day, slots in s.slots.items() if (left["A0"] & (s.days == day)).sum() < slots)
        outside.append([d, f"{(~known).sum():,}", int((~known & s.fraud).sum()), int(left["A0"].sum()),
                        *(f"{(m & s.fraud).sum()} ({(m & s.fraud).sum() / m.sum():.1%})"
                          for m in left.values()), f"{n:+d}", ci, w, short])
    table(("Queue", "Delay", "Found", "Precision", "Slots used on S1", "vs A0", "95%", "A2 minus it",
           "95%", "W1 / W2 / W3"), rows)
    print("\nKnown risk excluded, then ranked again:")
    table(("Delay", "Payments left", "Frauds left", "Reviews", "A0 found", "A2 found", "A2 minus A0",
           "95%", "W1 / W2 / W3", "Underfilled days"), outside)
    return queues


def unseen(s):
    print("\n## 6. Why 19 became 8 on card1 values never seen while fitting")
    part = ~s.seen
    rank = {}
    for name, score in s.scores.items():
        r = np.empty(len(score))
        for day in s.slots:
            i = np.flatnonzero(s.days == day)
            r[i[np.argsort(-score[i], kind="stable")]] = np.arange(len(i)) / len(i)
        rank[name] = r
    from sklearn.metrics import average_precision_score, roc_auc_score
    own = {n: {int(d): int((s.chosen[n] & part & (s.days == d)).sum()) for d in s.slots} for n in s.scores}
    given = lambda n, slots: int((top_per_day(s.days, s.times, s.ids, slots, s.scores[n], allowed=part)
                                  & s.fraud).sum())
    table(("Measure on unseen values", "A0", "A2"), [
        ["Reviews spent", *(int((m & part).sum()) for m in s.chosen.values())],
        ["Frauds found", *(int((m & part & s.fraud).sum()) for m in s.chosen.values())],
        ["Found if given A0's daily slots for this group", *(given(n, own["A0"]) for n in s.scores)],
        ["Found if given A2's daily slots for this group", *(given(n, own["A2"]) for n in s.scores)],
        ["Average precision inside each day's rank, group only",
         *(f"{average_precision_score(s.fraud[part], -rank[n][part]):.3f}" for n in s.scores)],
        ["ROC AUC, group only", *(f"{roc_auc_score(s.fraud[part], -rank[n][part]):.3f}" for n in s.scores)],
        ["Median place of its frauds in the day, 0% is top",
         *(f"{np.median(rank[n][part & s.fraud]):.1%}" for n in s.scores)],
        ["Same, frauds on seen values", *(f"{np.median(rank[n][~part & s.fraud]):.1%}" for n in s.scores)]])


def blocks(s, queues):
    print("\n## 7. Block bootstrap")
    a0, a2 = s.chosen["A0"], s.chosen["A2"]
    rows = []
    for label, new, old in (("A2 minus A0", a2, a0), *(
            (f"A2 minus R, delay {d}", a2, queues["R", d]) for d in DELAYS)):
        parts = s.windows_of(new, old)
        extra = np.concatenate(parts)
        totals = extra[np.array(sampled_day_indices(60, draws=2_000, seed=20_261_126))].sum(axis=1)
        low, high = np.percentile(totals, (2.5, 97.5))
        rows.append([label, "whole days (M3a method)", f"{extra.sum():+d}", f"{low:+.0f} to {high:+.0f}",
                     f"{high - low:.0f}", f"{(totals <= 0).mean():.2%}"])
        for length in (3, 7, 14):
            b = block_bootstrap(parts, length)
            rows.append([label, f"{length}-day blocks", f"{b['point']:+.0f}",
                         f"{b['low']:+.0f} to {b['high']:+.0f}", f"{b['high'] - b['low']:.0f}",
                         f"{b['at_or_below_zero']:.2%}"])
    table(("Comparison", "Method", "Point", "95%", "Width", "At or below zero"), rows)


def concentration(s):
    print("\n## 8. Is the gain a few proxies? (chosen after seeing results)")
    a0, a2 = s.chosen["A0"], s.chosen["A2"]
    net = Counter(s.card[a2 & s.fraud])
    net.subtract(Counter(s.card[a0 & s.fraud]))
    order = sorted(net, key=lambda c: (-net[c], c))
    print(f"\nProxies where A2 selected more frauds: {sum(v > 0 for v in net.values())} "
          f"({sum(v for v in net.values() if v > 0):+d}). Fewer: {sum(v < 0 for v in net.values())} "
          f"({sum(v for v in net.values() if v < 0):+d}). Largest single loss: {min(net.values())}.")
    rows = []
    for k in (1, 5, 10, 50):
        top = set(order[:k])
        allowed = np.array([c not in top for c in s.card])
        left = {n: s.queue(s.scores[n], allowed=allowed) for n in s.scores}
        n, ci, w = interval(s, left["A2"], left["A0"])
        part = sum(net[c] for c in top)
        rows.append([k, f"{part:+d}", f"{113 - part:+d}", f"{(~allowed).sum():,}", int(left["A2"].sum()),
                     *(int((m & s.fraud).sum()) for m in left.values()), f"{n:+d}", ci, w])
    table(("Top proxies", "Their net part", "Gain after subtracting", "Payments removed",
           "Reviews after ranking again", "A0 found", "A2 found", "A2 minus A0", "95%",
           "W1 / W2 / W3"), rows)


def rule_speed(s):
    """Added after section 5 was seen: R falls so sharply that it needed a second count."""
    print("\n## 9. Added after the results: how fast does rule R fade?")
    history = {}  # A second count of R at 7 days, written without the shared helpers.
    t = s.data.table
    for i in np.flatnonzero(s.data.labels == 1):
        history.setdefault(s.all_card[i], []).append(int(t.times[i]))
    expected = 0
    for day, slots in s.slots.items():
        lines = []
        for i in np.flatnonzero(s.days == day):
            past = [x for x in history.get(s.card[i], ()) if x + 7 * DAY < s.times[i]]
            lines.append((0 if past else 1, s.times[i] - max(past) if past else -s.scores["A0"][i],
                          s.times[i], s.ids[i], s.fraud[i]))
        expected += sum(line[4] for line in sorted(lines)[:slots])
    rows = []
    for name, d in (("0", 0), ("1 hour", 1 / 24), ("6 hours", .25), ("1 day", 1), ("3 days", 3), ("7 days", 7)):
        group, latest = known_history(s.all_card, t.times, s.data.labels, d)
        q = rule_queue(s.days, s.times, s.ids, s.slots, latest[s.rows], s.scores["A0"])
        age = (s.times - latest[s.rows])[q] / 3600
        tp = int((q & s.fraud).sum())
        assert d != 7 or tp == expected
        rows.append([name, tp, f"{tp / q.sum():.1%}", f"{np.median(age) - d * 24:.2f} hours"])
    table(("Assumed delay", "R found", "Precision", "Median time since the label became available"), rows)
    print(f"\nA separate, slower count of R at 7 days gives the same {expected}.")


def routes(s):
    """Added after the results: ask the saved A2 models how they treat codes they never saw."""
    print("\n## 10. Saved A2 models and unseen card1 codes")
    import lightgbm
    from experiments.encoding import fit_encoder
    from experiments.runner import private_folder
    t, y, rows = s.data.table, s.data.labels, []
    run = OUTPUT / "m3a"
    for w in WINDOWS:
        fit, score = window_rows(t.days, w, 0)
        encoder = fit_encoder("native", t, fit)
        text = (private_folder(run, s.reports["A2"]["setup_sha256"]) / f"{w.name}.model.txt").read_text()
        model = lightgbm.Booster(model_str=text)
        c = encoder.names.index("card1")
        info = next(x for x in text.splitlines() if x.startswith("feature_infos=")).split("=")[1].split(" ")[c]
        kept = {int(v) for v in info.split(":")}
        sample = encoder.transform(t, score[:: len(score) // 3000]).values
        def ask(code):
            x = sample.copy()
            x[:, c] = code
            return model.predict(x)
        unseen_code = encoder.vocabularies["card1"].other
        dropped = min(set(encoder.vocabularies["card1"].codes.values()) - kept)
        base = ask(unseen_code)
        same = all(np.array_equal(base, ask(v)) for v in (unseen_code + 5_000, dropped, np.nan))
        fit_codes = encoder.transform(t, fit).values[:, c].astype(int)
        rare = ~np.isin(fit_codes, list(kept))
        rows.append([w.name, len(encoder.vocabularies["card1"].codes), len(kept), unseen_code not in kept,
                     "yes" if same else "NO", f"{rare.mean():.1%}", f"{y[fit][rare].mean():.2%}",
                     f"{y[fit][~rare].mean():.2%}", int((fit_codes == 0).sum()),
                     f"{y[score][~s.seen[s.window == w.name]].mean():.2%}"])
    table(("Window", "card1 codes", "Kept by LightGBM", "Unseen code unknown to model",
           "Unseen, dropped and NaN score the same", "Fitting rows on dropped codes",
           "Their fraud share", "Fraud share, kept codes", "Missing card1 in fitting",
           "Fraud share, unseen later"), rows)


if __name__ == "__main__":
    s = Scored()
    population(s)
    ninety_four(s)
    discovery(s)
    queues = rule(s)
    unseen(s)
    blocks(s, queues)
    concentration(s)
    rule_speed(s)
    routes(s)
