"""Turn the sealed M3a results into the tables in the report. Fits nothing.

  python docs/research/m3a-encoding-and-iterations/analyse.py

Reads only the training-only file, the private M3a run and the saved Phase 2 report. Prints
totals, never a payment.
"""

from collections import Counter
from itertools import combinations
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from core.review_policy import allocate_daily  # noqa: E402
from experiments.encoding import RARE_BELOW, fit_encoder  # noqa: E402
from experiments.plan import M3A, ORIGINAL, REVISED, WINDOWS, Setup, plan_sha256  # noqa: E402
from experiments.runner import (  # noqa: E402
    OUTPUT, _read, load_training_data, private_folder, read_private, window_rows,
)
from experiments.scoring import choose_anchor, compare, found  # noqa: E402
from pipeline.evaluate_stability import _digest_ids  # noqa: E402

RUN = OUTPUT / "m3a"
SETUPS = {f"A{i}": Setup(encoding, training) for i, (encoding, training) in enumerate(
    (e, t) for e in ("one_hot", "native", "native_grouped") for t in (ORIGINAL, REVISED))}
BUDGETS = ("0.005", "0.01", "0.02", "0.05")


def table(head, rows):
    print("\n| " + " | ".join(head) + " |\n|" + "---|" * len(head))
    for row in rows:
        print("| " + " | ".join(str(cell) for cell in row) + " |")


def signed(value, digits=0):
    return f"{value:+.{digits}f}"


def interval(comparison):
    limits = comparison["extra_interval_95"]
    return f"{limits['lower']:+.0f} to {limits['upper']:+.0f}"


def results(reports):
    print("# M3a results\n\nPlan", plan_sha256())
    print("Code:", ", ".join(sorted({r["code_commit"] for r in reports.values()})))
    rows, windows = [], []
    for name, report in reports.items():
        one = [w["score"]["capacities"]["0.01"] for w in report["windows"]]
        reviews, tp = sum(w["reviewed"] for w in one), sum(w["tp"] for w in one)
        missed = sum(w["fn"] for w in one)
        base, matched = compare(report, reports["A0"]), compare(report, reports["A1"])
        ap = np.mean([w["score"]["average_precision"] for w in report["windows"]])
        worst = min(100 * e / n for e, n in zip(base["extra_by_window"], base["reviews_by_window"]))
        rows.append([name, reviews, tp, reviews - tp, missed, f"{tp / reviews:.1%}",
                     f"{tp / (tp + missed):.2%}", f"{ap:.4f}", signed(tp - sum(found(reports["A0"]))),
                     signed(100 * base["extra_found"] / reviews, 1), interval(base),
                     signed(matched["extra_found"]), interval(matched),
                     f"{base['days_won']}/{base['days_lost']}/{base['days_tied']}",
                     signed(worst, 1)])
        for window, result, extra in zip(report["windows"], one, base["extra_by_window"]):
            cohort = window["score"]["cohort"]
            windows.append([name, window["window"], cohort["rows"], cohort["positive_labels"],
                            len(result["daily"]), window["trees"], result["reviewed"], result["tp"],
                            result["fp"], f"{result['precision']:.1%}", f"{result['recall']:.2%}",
                            f"{window['score']['average_precision']:.4f}", signed(extra)])
    print("\n## All windows, 1% budget")
    table(("Setup", "Reviews", "Found", "False positives", "Missed", "Precision", "Recall", "Mean AP",
           "vs A0", "Points vs A0", "95% vs A0", "vs A1", "95% vs A1", "Days won/lost/tied vs A0",
           "Worst window, points"), rows)
    print("\n## Each window, 1% budget")
    table(("Setup", "Window", "Payments", "Frauds", "Days", "Trees", "Reviews", "Found",
           "False positives", "Precision", "Recall", "AP", "vs A0"), windows)
    print("\n## Other budgets, frauds found and difference from A0")
    table(("Setup", *(f"{float(b):.1%}" for b in BUDGETS)), [
        [name, *(f"{sum(found(r, b))} ({signed(sum(found(r, b)) - sum(found(reports['A0'], b)))})"
                 for b in BUDGETS)] for name, r in reports.items()])
    print("\n## Every pair, extra frauds at 1%")
    pairs = []
    for a, b in combinations(reports, 2):
        c = compare(reports[b], reports[a])
        pairs.append([f"{b} against {a}", signed(c["extra_found"]), interval(c),
                      " / ".join(map(signed, c["extra_by_window"])),
                      f"{c['days_won']}/{c['days_lost']}/{c['days_tied']}"])
    table(("Pair", "Extra", "95%", "W1 / W2 / W3", "Days won/lost/tied"), pairs)
    print("\nAnchor rule:", json.dumps(choose_anchor(reports)))


def reproduction(data, reports):
    print("\n## A0 against the saved Phase 2 evidence")
    saved = json.loads((ROOT / "artifacts/p2_t3_stability_full/evaluation_report.json").read_text())
    rows = []
    for window, new, cohort in zip(WINDOWS, reports["A0"]["windows"], saved["cohorts"]):
        assert cohort["name"].endswith(f"eval_{window.score_first}_{window.score_last}")
        variant = next(v for v in cohort["variants"] if v["name"] == "full_permitted")
        old = next(r for r in variant["rankers"] if r["kind"] == "lightgbm")["parent"]
        same = lambda key: "identical" if new["score"][key] == old[key] else "DIFFERENT"
        queues = all(new["score"]["capacities"][b]["selected_ids_sha256"]
                     == old["capacities"][b]["selected_ids_sha256"] for b in BUDGETS)
        rows.append([window.name, old["capacities"]["0.01"]["tp"],
                     new["score"]["capacities"]["0.01"]["tp"], same("score_sha256"),
                     "identical" if queues else "DIFFERENT", same("average_precision")])
    table(("Window", "Saved found", "New found", "Every score", "Ordered queue, all four budgets",
           "Average precision"), rows)


def resources(reports):
    print("\n## Time, memory and size, all three windows")
    rows = []
    for name, report in reports.items():
        time = {k: sum(w["timing"][k] for w in report["windows"])
                for k in ("prepare", "choose_trees", "fit", "predict", "cpu")}
        rows.append([name, *(f"{time[k]:.1f}" for k in ("prepare", "choose_trees", "fit", "predict")),
                     f"{report['seconds']:.0f}", f"{time['cpu']:.0f}",
                     f"{report['peak_memory_bytes'] / 2**20:.0f}",
                     " / ".join(f"{w['model_bytes'] / 2**20:.1f}" for w in report["windows"]),
                     " / ".join(f"{sum(w['matrix_bytes']) / 2**20:.0f}" for w in report["windows"]),
                     " / ".join(str(w["encoder"]["columns"]) for w in report["windows"])])
    table(("Setup", "Prepare s", "Choose trees s", "Fit s", "Predict s", "Total s", "CPU s",
           "Peak MB", "Model MB", "Matrix MB", "Columns"), rows)


def queues(data, reports):
    """Which payments each setup reviews at 1%, as a mask over the table."""
    chosen = {}
    position = {int(i): n for n, i in enumerate(data.table.ids)}
    for name, report in reports.items():
        mask = np.zeros(len(data.labels), bool)
        for window in WINDOWS:
            _, rows = window_rows(data.table.days, window, 0)
            scores = read_private(RUN, report, window.name)
            assert len(scores) == len(rows)
            picked = allocate_daily(
                [{"TransactionID": int(data.table.ids[r]), "TransactionDT": int(data.table.times[r]),
                  "score": float(s)} for r, s in zip(rows, scores)],
                "0.01", closed_before=(window.score_last + 1) * 86_400)
            ids = [p.transaction_id for p in picked]
            sealed = next(w for w in report["windows"] if w["window"] == window.name)
            assert _digest_ids(ids) == sealed["score"]["capacities"]["0.01"]["selected_ids_sha256"]
            mask[[position[i] for i in ids]] = True
        chosen[name] = mask
    return chosen


def overlap(data, chosen):
    print("\n## Queue overlap with A0 at 1%")
    fraud, old, rows = data.labels == 1, chosen["A0"], []
    for name, new in chosen.items():
        if name == "A0":
            continue
        gained, lost = (new & ~old & fraud).sum(), (old & ~new & fraud).sum()
        rows.append([name, f"{(new & old).sum() / old.sum():.0%}", (new & old & fraud).sum(), gained,
                     lost, signed(gained - lost), (new & ~old & ~fraud).sum(),
                     (old & ~new & ~fraud).sum()])
    table(("Setup", "Same payments", "Frauds kept", "New frauds", "Lost frauds", "Net",
           "New false positives", "False positives removed"), rows)


def concentration(reports):
    print("\n## Is the gain spread over days?")
    rows = []
    for name in list(reports)[1:]:
        days = [[a["day"], a["found"] - b["found"]] for x, y in zip(
            reports[name]["windows"], reports["A0"]["windows"]) for a, b in zip(
            x["score"]["capacities"]["0.01"]["daily"], y["score"]["capacities"]["0.01"]["daily"])]
        extra = np.array([d[1] for d in days])
        best = np.argsort(-extra, kind="stable")[:5]
        worst = np.argsort(extra, kind="stable")[:3]
        show = lambda picks: ", ".join(f"{days[i][0]} ({extra[i]:+d})" for i in picks)
        rows.append([name, signed(extra.sum()), signed(extra.sum() - extra[best].sum()), show(best),
                     show(worst)])
    table(("Setup", "Extra", "Extra without its best 5 days", "Best days", "Worst days"), rows)


def slices(data, reports, chosen):
    print("\n## Slices of the scoring days")
    table_, fraud = data.table, data.labels == 1
    text = lambda name: np.array([row.get(name) or "" for row in table_.released], dtype=object)
    number = lambda name: np.array([np.nan if row.get(name) in (None, "") else float(row[name])
                                    for row in table_.released])
    card, amount = text("card1"), number("TransactionAmt")
    scored = np.zeros(len(fraud), bool)
    seen, common = scored.copy(), scored.copy()
    for window in WINDOWS:
        fit, rows = window_rows(table_.days, window, 0)
        counts = Counter(card[fit])
        n = np.array([counts[c] for c in card[rows]])
        scored[rows], seen[rows], common[rows] = True, n > 0, n >= RARE_BELOW
    card_past, pair_past = number("card1_prior_count"), number("proxy_prior_count")
    product = text("ProductCD")
    groups = {
        "card1 common while fitting": common, "card1 rare while fitting": seen & ~common,
        "card1 never seen while fitting": ~seen,
        "first payment for card1": card_past == 0,
        "proxy has earlier payments": pair_past > 0, "proxy's first payment": pair_past == 0,
        "proxy incomplete": np.isnan(pair_past),
        "region missing": text("addr1") == "", "payer email missing": text("P_emaildomain") == "",
        "amount under 50": amount < 50, "amount 50 to 200": (amount >= 50) & (amount < 200),
        "amount 200 or more": amount >= 200,
        **{f"product {p}": product == p for p in sorted(set(product))},
    }
    names = list(reports)
    print("\nEach setup shows frauds found / reviews spent.")
    table(("Slice", "Payments", "Frauds", *names), [
        [label, f"{(scored & group).sum():,}", (scored & group & fraud).sum(),
         *(f"{(chosen[n] & group & fraud).sum()} / {(chosen[n] & group).sum()}" for n in names)]
        for label, group in groups.items()])


def memory_of_cards(data, chosen):
    """Added after the results were seen, to explain them. It decides nothing."""
    print("\n## Does the model remember cards? (added after the results)")
    table_, fraud, days = data.table, data.labels == 1, data.table.days
    card = np.array([row.get("card1") or "" for row in table_.released], dtype=object)
    recent = np.full(len(fraud), np.inf)  # Days since the last fraud on this card1 while fitting.
    for window in WINDOWS:
        fit, rows = window_rows(days, window, 0)
        last = {}
        for i in fit[fraud[fit]]:
            last[card[i]] = int(days[i])
        recent[rows] = [days[i] - last.get(card[i], -np.inf) for i in rows]
    scored = np.zeros(len(fraud), bool)
    for window in WINDOWS:
        scored[window_rows(days, window, 0)[1]] = True
    groups = {"no fraud on this card1 while fitting": np.isinf(recent),
              "last such fraud 1 to 28 days ago": recent <= 28,
              "last such fraud over 28 days ago": (recent > 28) & ~np.isinf(recent)}
    print("\nEach setup shows frauds found / reviews spent.")
    table(("Card history in the fitting days", "Payments", "Frauds", *chosen), [
        [label, f"{(scored & group).sum():,}", (scored & group & fraud).sum(),
         *(f"{(m & group & fraud).sum()} / {(m & group).sum()}" for m in chosen.values())]
        for label, group in groups.items()])
    print("\nDifferent card1 values among the frauds found:", ", ".join(
        f"{n} {len(set(card[m & fraud]))}" for n, m in chosen.items()))
    print("Most frauds found on one card1:", ", ".join(
        f"{n} {Counter(card[m & fraud]).most_common(1)[0][1]}" for n, m in chosen.items()))
    product = np.array([row.get("ProductCD") for row in table_.released], dtype=object)
    day = days == 58
    print("\nDay 58, the worst day for A2 to A5, found / reviews by product:")
    table(("Product", "Payments", "Frauds", *chosen), [
        [p, (day & (product == p)).sum(), (day & fraud & (product == p)).sum(),
         *(f"{(m & day & fraud & (product == p)).sum()} / {(m & day & (product == p)).sum()}"
           for m in chosen.values())] for p in ("C", "H", "R", "S", "W")])


def encodings(data, reports):
    print("\n## What each encoding learned")
    rows = []
    for name in ("A2", "A4"):
        for window, result in zip(WINDOWS, reports[name]["windows"]):
            fit, score = window_rows(data.table.days, window, 0)
            encoder = fit_encoder(SETUPS[name].encoding, data.table, fit)
            assert encoder.describe() == result["encoder"]
            kept = result["columns_by_input"]["categories_kept_by_lightgbm"]
            for field in ("card1", "card2", "addr1", "P_emaildomain"):
                known = [data.table.released[i].get(field) for i in score]
                known = [v for v in known if v not in (None, "")]
                vocabulary = encoder.vocabularies[field]
                rare = np.mean([v not in vocabulary.codes for v in known])
                unseen = np.mean([v not in vocabulary.counts for v in known])
                rows.append([name, window.name, field, len(vocabulary.counts), len(vocabulary.codes),
                             kept.get(field, 0), f"{unseen:.2%}", f"{rare:.2%}"])
    table(("Setup", "Window", "Field", "Values in fitting rows", "Own category", "Used by LightGBM",
           "Later values never seen", "Later values without own category"), rows)
    print("\n## Where splits and gain go, W3")
    fields = ("TransactionAmt", "card1", "card2", "addr1", "P_emaildomain", "ProductCD",
              "card1_prior_count", "card1_prior_mean_amount", "proxy_prior_count",
              "proxy_prior_mean_amount")
    rows = []
    for name, report in reports.items():
        lines = report["windows"][2]["columns_by_input"]["columns_splits_gain"]
        splits, gain = (sum(v[i] for v in lines.values()) for i in (1, 2))
        rows.append([name, *(f"{lines[f][1] / splits:.0%} / {lines[f][2] / gain:.0%}" for f in fields)])
    table(("Setup", *(f"{f} splits / gain" for f in fields)), rows)


def main():
    reports = {}
    for name, setup in SETUPS.items():
        reports[name] = _read(RUN / f"setup-{setup.sha256()[:16]}.json")
        assert reports[name]["setup_sha256"] == setup.sha256()
        assert private_folder(RUN, setup.sha256()).is_dir()
    assert set(SETUPS) == set(M3A)
    data = load_training_data()
    results(reports)
    reproduction(data, reports)
    chosen = queues(data, reports)
    overlap(data, chosen)
    concentration(reports)
    slices(data, reports, chosen)
    memory_of_cards(data, chosen)
    encodings(data, reports)
    resources(reports)


if __name__ == "__main__":
    main()
