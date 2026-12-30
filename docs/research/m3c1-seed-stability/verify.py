"""Check the 210 saved models against the frozen plan. Fits nothing, prints totals only.

  python docs/research/m3c1-seed-stability/verify.py

LightGBM saves how many rows each tree sampled, not which ones. Its sampling is a fixed random
stream per block of 1,024 rows, so the rows can be rebuilt from the seed. Two checks follow:
the rebuilt sample has the saved size in every tree, and, for a few trees per model, sending only
the rebuilt rows through the tree gives the saved row count in every leaf.
"""

from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import re
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from experiments import m3c1  # noqa: E402
from experiments.encoding import fit_encoder  # noqa: E402
from experiments.features import FAMILIES  # noqa: E402
from experiments.plan import SEEDS, WINDOWS  # noqa: E402
from experiments.runner import (  # noqa: E402
    OUTPUT, _read, fitting_rows, load_training_data, private_folder, read_private,
)

RUN = OUTPUT / "m3c1"
TREES, BLOCK, LEAF_TREES = 626, 1_024, (0, 1, 312, 625)


def samples(rows: int, seed: int):
    """Yield, for every tree, which rows LightGBM 4.6.0 sampled at a 0.9 fraction."""
    # Each block's stream is x -> 214013 x + 2531011 (mod 2^32). Jump straight to every draw.
    grow, add = np.ones(BLOCK + 1, np.uint32), np.zeros(BLOCK + 1, np.uint32)
    for j in range(BLOCK):
        grow[j + 1] = (int(grow[j]) * 214_013) % 2**32
        add[j + 1] = (int(add[j]) * 214_013 + 2_531_011) % 2**32
    blocks = -(-rows // BLOCK)
    state = np.uint32(seed) + np.arange(blocks, dtype=np.uint32)
    used = np.full(blocks, BLOCK)
    used[-1] = rows - BLOCK * (blocks - 1)  # The last block is shorter, so it draws fewer numbers.
    for _ in range(TREES):
        drawn = ((state[:, None] * grow[1:] + add[1:]) >> np.uint32(16)) & np.uint32(0x7FFF)
        yield (drawn.ravel()[:rows].astype(np.float32) / np.float32(32_768)) < 0.9
        state = state * grow[used] + add[used]


def check(job):
    """All seeds and setups for one window and condition, so each input table is built once."""
    import lightgbm
    late, position = job
    window, data = WINDOWS[position], load_training_data()
    counts, differences = Counter(), []
    fit = fitting_rows(data.table.days, window, m3c1.setups()[m3c1.key("A0", SEEDS[0], late)])
    tables = {}
    for name in ("A0", "N2"):
        setup = m3c1.CANDIDATES[name]
        tables[setup.encoding] = fit_encoder(setup.encoding, data.table, fit, setup.families)\
            .transform(data.table, fit)
    wide = tables["native"]  # Every native setup uses some of N2's columns, coded the same way.
    inputs = {"A0": tables["one_hot"].values}
    for name, setup in m3c1.CANDIDATES.items():
        if name != "A0":
            recent = {n for family in setup.families for n in FAMILIES[family]}
            left_out = set(setup.without_inputs) | ({n for f in FAMILIES.values() for n in f} - recent)
            inputs[name] = wide.values[:, [n not in left_out for n in wide.names]]
    for seed in SEEDS:
        sizes, kept = [], {}
        for i, chosen in enumerate(samples(len(fit), seed)):
            sizes.append(int(chosen.sum()))
            if i in LEAF_TREES:
                kept[i] = chosen
        for name, values in inputs.items():
            setup = m3c1.setups()[m3c1.key(name, seed, late)]
            assert (fitting_rows(data.table.days, window, setup) == fit).all()
            report = _read(RUN / f"setup-{setup.sha256()[:16]}.json")
            read_private(RUN, report, window.name)  # Checks the saved hashes.
            assert next(w for w in report["windows"] if w["window"] == window.name)["fit_rows"] == len(fit)
            path = private_folder(RUN, setup.sha256()) / f"{window.name}.model.txt"
            text = path.read_text(encoding="utf-8")
            m3c1.audit_model(text, seed)
            saved = [int(v) for v in re.findall(r"^internal_count=(\d+)", text, re.MULTILINE)]
            counts["models"] += 1
            counts["trees with the rebuilt size"] += sum(a == b for a, b in zip(saved, sizes, strict=True))
            booster = lightgbm.Booster(model_str=text)
            assert booster.num_feature() == values.shape[1]
            leaves = re.findall(r"^leaf_count=(.*)$", text, re.MULTILINE)
            for i, chosen in kept.items():
                landed = booster.predict(values, pred_leaf=True, start_iteration=i,
                                         num_iteration=1, num_threads=2).ravel().astype(int)
                wanted = np.array(leaves[i].split(), int)
                got = np.bincount(landed[chosen], minlength=len(wanted))
                counts["leaf checks"] += 1
                counts["leaf checks equal"] += int((got == wanted).all())
                if (got != wanted).any():
                    differences.append((name, seed, late.strip() or "full", window.name, f"tree {i}",
                                        f"rows in another leaf: {int(np.abs(got - wanted).sum()) // 2}",
                                        f"of {int(wanted.sum())}"))
                # A different sample of about the same size must not pass, or this proves nothing.
                counts["shifted samples that wrongly pass"] += int(
                    (np.bincount(landed[np.roll(chosen, 1)], minlength=len(wanted)) == wanted).all())
    return counts, differences


def main():
    listed = m3c1.setups()
    files = {p.name for p in RUN.glob("setup-*.json")}
    assert files == {f"setup-{s.sha256()[:16]}.json" for s in listed.values()} and len(files) == 70
    assert not list(RUN.glob("failed-*"))
    models = sorted(str(p.relative_to(RUN)) for p in RUN.glob("private-*/*.model.txt"))
    assert len(models) == 210 == len(list(RUN.glob("private-*/*.scores")))
    reports = [_read(RUN / name) for name in files]
    assert all([w["window"] for w in r["windows"]] == ["W1", "W2", "W3"] for r in reports)
    print("Setups 70, each with W1, W2 and W3: 210 fits, none missing, extra or failed.")
    print("Code:", {r["code_commit"] for r in reports}, "\nPlan:", m3c1.m3c1_sha256())
    print("Different score files:", len({w["private_sha256"]["scores"] for r in reports for w in r["windows"]}),
          "| different models:", len({w["private_sha256"]["model"] for r in reports for w in r["windows"]}))
    jobs = [(late, i) for i in (2, 1, 0) for late in ("", m3c1.LATE)]
    total, differences = Counter(), []
    with ProcessPoolExecutor(3) as pool:
        for part, different in pool.map(check, jobs):
            total += part
            differences += different
    for name in ("models", "trees with the rebuilt size", "leaf checks", "leaf checks equal",
                 "shifted samples that wrongly pass"):
        print(f"{name}: {total[name]:,}")
    assert total["models"] == 210 and total["trees with the rebuilt size"] == 210 * TREES
    for line in differences:
        print("different:", *line)


if __name__ == "__main__":
    main()
