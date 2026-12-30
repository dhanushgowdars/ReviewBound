"""Do the excluded columns look backwards only? Training days 1 to 100, labels never used.

Safety: rows are read in time order and reading stops at the first row of day 101, which is
still inside the training period. The label field is blanked before anything looks at a row.
No model is trained. Prints aggregates only.

Run from the repository root: python docs/research/model-improvement-audit/column_timing.py
"""

import csv
import time

import numpy as np
from scipy.stats import rankdata

END = 101 * 86_400  # 8,726,400. The frozen training period ends later, at 8,745,772.
NUMERIC = [f"C{i}" for i in range(1, 15)] + [f"D{i}" for i in range(1, 16)] + ["dist1", "dist2"]
KEYS = ["card1", "card2", "card3", "card5", "card6", "addr1", "P_emaildomain", "ProductCD"]


def load():
    codes = {name: {} for name in KEYS}
    times, amounts, numbers, keys = [], [], [], []
    missing = None
    with open("data/raw/train_transaction.csv", newline="", encoding="utf-8-sig") as handle:
        reader = csv.reader(handle)
        header = next(reader)
        at = {name: index for index, name in enumerate(header)}
        blocks = np.zeros((5, len(header)))
        rows = np.zeros(5)
        numeric_at, key_at = [at[n] for n in NUMERIC], [at[n] for n in KEYS]
        for row in reader:
            when = int(row[at["TransactionDT"]])
            if when >= END:
                break
            row[at["isFraud"]] = ""  # never used
            block = (when // 86_400 - 1) // 20
            rows[block] += 1
            blocks[block] += [value == "" for value in row]
            times.append(when)
            amounts.append(float(row[at["TransactionAmt"]]))
            numbers.append(np.array([float(row[i]) if row[i] else np.nan for i in numeric_at],
                                    np.float32))
            keys.append([-1 if row[i] == "" else codes[n].setdefault(row[i], len(codes[n]))
                         for n, i in zip(KEYS, key_at)])
        missing = {name: blocks[:, index] / rows for name, index in at.items()
                   if name != "isFraud"}
    return (np.array(times), np.array(amounts), np.array(numbers), np.array(keys, np.int32),
            missing, rows, {n: len(c) for n, c in codes.items()})


def group_ids(columns):
    return np.unique(np.column_stack(columns), axis=0, return_inverse=True)[1].ravel()


def before_after(group):
    """Earlier and later rows with the same key, in file order."""
    order = np.argsort(group, kind="stable")
    sorted_groups = group[order]
    starts = np.r_[0, np.flatnonzero(np.diff(sorted_groups)) + 1]
    sizes = np.diff(np.r_[starts, len(group)])
    position = np.arange(len(group)) - np.repeat(starts, sizes)
    earlier, later = np.empty(len(group), int), np.empty(len(group), int)
    earlier[order], later[order] = position, np.repeat(sizes, sizes) - 1 - position
    return earlier, later, order, position


def partial(x, y, z):
    """Rank correlation of x and y with z held fixed."""
    x, y, z = (rankdata(v) for v in (x, y, z))
    a, b, c = np.corrcoef(x, y)[0, 1], np.corrcoef(x, z)[0, 1], np.corrcoef(y, z)[0, 1]
    return (a - b * c) / np.sqrt((1 - b * b) * (1 - c * c))


def main():
    started = time.time()
    when, amount, number, key, missing, rows, distinct = load()
    day = when // 86_400
    col = {n: number[:, i] for i, n in enumerate(NUMERIC)}
    k = {n: key[:, i] for i, n in enumerate(KEYS)}
    print(f"rows {len(when)}, days {day.min()} to {day.max()}, {time.time() - started:.0f}s")
    print("rows per 20-day block", rows.astype(int).tolist(), "distinct", distinct)

    print("\n1. Missing share by 20-day block")
    families = {}
    for name in missing:
        family = name.rstrip("0123456789")
        if name in NUMERIC or name[0] in "MV" or name.startswith("card") or name.startswith("addr") \
                or name.endswith("emaildomain"):
            families.setdefault(tuple(np.round(missing[name], 2)), []).append(name)
    for pattern, names in sorted(families.items(), key=lambda item: item[1][0]):
        print("  ", " ".join(f"{v:.2f}" for v in pattern), f"{len(names):3d} columns:",
              ", ".join(names[:8]) + (" ..." if len(names) > 8 else ""))

    # D1 is described publicly as days since the card's first payment, so day - D1 should stay
    # fixed for one card. It gives an entity key that does not depend on the C columns.
    has = (~np.isnan(col["D1"])) & (k["addr1"] >= 0)
    index = np.flatnonzero(has)
    start_day = (day[index] - col["D1"][index]).astype(int)
    entity = group_ids([k[n][index] for n in ("card1", "card2", "card3", "card5", "card6", "addr1")]
                       + [start_day])
    earlier, later, order, position = before_after(entity)
    print(f"\n2. Entity key: {len(index)} rows, {entity.max() + 1} entities, "
          f"{(earlier + later > 0).mean():.2f} of rows in an entity with 2 or more")

    same = position[1:] > 0
    a, b = index[order[:-1]][same], index[order[1:]][same]
    gap = day[b] - day[a]
    real_gap = gap > 0
    d3a, d3b = col["D3"][a], col["D3"][b]
    ok = ~np.isnan(d3b) & real_gap
    print(f"   D3 equals days since the PREVIOUS row (+-1): {(abs(d3b[ok] - gap[ok]) <= 1).mean():.3f} "
          f"of {ok.sum()} pairs")
    ok = ~np.isnan(d3a) & real_gap
    print(f"   D3 equals days until the NEXT row (+-1):     {(abs(d3a[ok] - gap[ok]) <= 1).mean():.3f} "
          f"of {ok.sum()} pairs")

    print("\n3. C columns against earlier and later rows of the same entity, days 31 to 70")
    print("   partial rank correlation; and direction of change between consecutive rows")
    window = (day[index] >= 31) & (day[index] <= 70)
    for name in NUMERIC[:14]:
        value = col[name][index]
        up, down = (value[order[1:]][same] > value[order[:-1]][same]).mean(), \
                   (value[order[1:]][same] < value[order[:-1]][same]).mean()
        print(f"   {name:4s} earlier {partial(value[window], earlier[window], later[window]):+.3f}  "
              f"later {partial(value[window], later[window], earlier[window]):+.3f}  "
              f"rises {up:.2f} falls {down:.2f}")

    print("\n4. First payment of an entity (D1 = 0, no earlier row). If C counted the future,")
    print("   it would be larger for entities that later become busy.")
    first = (col["D1"][index] == 0) & (earlier == 0) & (day[index] <= 60)
    for label, mask in (("0 later rows", later == 0), ("1 to 4", (later > 0) & (later < 5)),
                        ("5 or more", later >= 5)):
        m = first & mask
        text = "  ".join(f"{n} {np.nanmean(col[n][index][m]):.2f}/{np.nanmedian(col[n][index][m]):.0f}"
                         for n in ("C1", "C2", "C6", "C11", "C13", "C14"))
        print(f"   {label:13s} n={m.sum():6d}  mean/median  {text}")

    print("\n5. Permitted fields only: how often is recent history available?")
    groups = {
        "card1": (k["card1"],), "card1+addr1": (k["card1"], k["addr1"]),
        "card1+addr1+email": (k["card1"], k["addr1"], k["P_emaildomain"]),
        "card1..6+addr1": tuple(k[n] for n in ("card1", "card2", "card3", "card5", "card6", "addr1")),
    }
    for name, columns in groups.items():
        valid = np.all([c >= 0 for c in columns], axis=0)
        ids = group_ids([c[valid] for c in columns])
        t = when[valid]
        by = np.lexsort((t, ids))
        combined = ids[by].astype(np.int64) * 20_000_000 + t[by]
        begin = np.searchsorted(combined, combined, "left")  # same-second rows are excluded
        out = []
        for hours in (1, 6, 24, 168):
            low = np.searchsorted(combined, combined - hours * 3600, "left")
            floor = np.searchsorted(combined, ids[by].astype(np.int64) * 20_000_000, "left")
            counts = begin - np.maximum(low, floor)
            late = t[by] >= 31 * 86_400
            out.append(f"{hours}h {np.mean(counts[late] > 0):.3f}")
        ever = (begin - floor)[t[by] >= 31 * 86_400] > 0
        print(f"   {name:18s} usable rows {valid.mean():.3f}  keys {ids.max() + 1:6d}  "
              f"any earlier {ever.mean():.3f}  within " + "  ".join(out))

    print(f"\ntotal {time.time() - started:.0f}s")


if __name__ == "__main__":
    main()
