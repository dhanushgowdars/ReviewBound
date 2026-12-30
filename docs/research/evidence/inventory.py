"""Count and check every saved experiment result from the private files. Trains nothing.

  python docs/research/evidence/inventory.py            check, and write inventory.json

It opens saved results, models and scores under artifacts/ and data/processed/m4b. It does not open
the raw dataset, the payments or labels tables, or anything from the final period.
"""

from dataclasses import replace
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from experiments import m3c1, plan  # noqa: E402

# Saved models, then extra fits that only chose a tree count and were not kept (M3a: A1, A3 and A5).
EXPERIMENTS = {"m3a": (18, 9), "m3b": (51, 0), "m3b2": (87, 0), "m3c1": (210, 0)}


def sha256(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def tree(folder: Path) -> dict:
    """One digest for a folder: names, sizes and contents."""
    files = sorted(path for path in folder.rglob("*") if path.is_file() and path.name != "run.lock")
    lines = [f"{sha256(path)}  {path.relative_to(folder).as_posix()}\n" for path in files]
    return {"files": len(files), "bytes": sum(path.stat().st_size for path in files),
            "sha256_of_list": hashlib.sha256("".join(lines).encode()).hexdigest()}


def study(name: str, expected: tuple[int, int]) -> dict:
    folder = ROOT / "artifacts/experiments" / name
    models, choosing, commits, seeds, gaps, encodings, used = 0, 0, set(), set(), set(), set(), set()
    reviews = {}
    for path in sorted(folder.glob("setup-*.json")):
        body = json.loads(path.read_text(encoding="utf-8"))
        content, setup = body["content"], body["content"]["setup"]
        assert plan.digest(content) == body["sha256"], f"{path.name} changed"
        commits.add(content["code_commit"])
        seeds.add(setup["seed"]), gaps.add(setup["gap_days"]), encodings.add(setup["encoding"])
        private = folder / f"private-{content['setup_sha256'][:16]}"
        found = reviewed = 0
        for window in content["windows"]:
            for kind, suffix in (("model", "model.txt"), ("scores", "scores")):
                file = private / f"{window['window']}.{suffix}"
                assert sha256(file) == window["private_sha256"][kind], f"{file} changed"
                used.add(file)
            text = (private / f"{window['window']}.model.txt").read_text(encoding="utf-8")
            assert len(re.findall(r"^Tree=", text, re.M)) == window["trees"], "tree count"
            at = window["score"]["capacities"]["0.01"]["daily"]
            found += sum(day["found"] for day in at)
            reviewed += sum(day["reviews"] for day in at)
            models += 1
            choosing += bool(window["early_stopping"])
        reviews[content["setup_sha256"][:16]] = [found, reviewed]
    extra = [p for p in folder.glob("private-*/*") if p not in used]
    assert (models, choosing) == expected and not extra, (name, models, choosing, extra)
    assert {r for _, r in reviews.values()} == {1848}
    return {"setups": len(reviews), "fits": models + choosing, "saved_models": models,
            "tree_count_fits_not_saved": choosing, "code_commits": sorted(commits), "seeds": sorted(seeds),
            "gap_days": sorted(gaps), "encodings": sorted(encodings), "found_of_1848_reviews": reviews,
            "folder": tree(folder)}


def named(found: dict) -> dict:
    """Frauds found in 1,848 reviews for the seven five-seed setups, against the published numbers."""
    everything = {k: v[0] for name in EXPERIMENTS for k, v in found[name]["found_of_1848_reviews"].items()}
    seeds = found["m3c1"]["found_of_1848_reviews"]
    table, plans = {}, m3c1.setups()
    for name, setup in m3c1.CANDIDATES.items():
        row = {}
        for label, late in (("full", ""), ("late", m3c1.LATE)):
            values = [seeds[plans[m3c1.key(name, seed, late)].sha256()[:16]][0] for seed in plan.SEEDS]
            single = replace(setup, gap_days=plan.LABEL_GAP_DAYS if late else 0)
            row[label] = {"one_run_all_rows": everything[single.sha256()[:16]], "five_seeds": values,
                          "five_seed_mean": sum(values) / len(values)}
        table[name] = row
    published = {"A0": (1002, 535, 992.6, 530.8), "A2": (1115, 606, 1110.8, 605.6), "B4": (1128, 622, 1113.6, 622.2),
                 "L5": (1124, 648, 1110.6, 651.6), "N2": (1100, 681, 1120.0, 656.2), "N3": (1075, 647, 1067.2, 666.6),
                 "P1": (1025, 710, 1020.8, 713.2)}
    for name, numbers in published.items():
        row = table[name]
        assert numbers == tuple(row[c][k] for k in ("one_run_all_rows", "five_seed_mean") for c in ("full", "late")), name
    return table


def m4b() -> dict:
    public = ROOT / "docs/research/m4-model-selection"
    work = ROOT / "data/processed/m4b"
    frozen = json.loads((public / "m4b_frozen.json").read_text(encoding="utf-8"))
    names = [name for name in frozen["artifacts"] if not name.startswith("payments/payments")]
    for name in names:
        assert sha256(work / name) == frozen["artifacts"][name], f"{name} changed"
    models = sorted(path.parent.name for path in work.glob("fit-*/model.txt"))
    assert models == ["fit-1", "fit-2"]
    result = json.loads((public / "m4b_result.json").read_text(encoding="utf-8"))
    totals = {who: {key: sum(day[key] for day in result["daily"][who]) for key in ("tp", "fp", "fn", "tn")}
              for who in ("n3", "a0")}
    assert all(sum(t.values()) == 115_790 and t["tp"] + t["fp"] == 1_143 for t in totals.values())
    assert all(result["checks_before_labels"].values())
    return {"fits": 2, "same_model_twice": True, "totals_at_1_percent": totals,
            "frozen_files_checked": len(names),
            "frozen_sha256": sha256(public / "m4b_frozen.json"), "result_sha256": sha256(public / "m4b_result.json")}


def released() -> dict:
    listed = (Path(__file__).parent / "released.sha256").read_text(encoding="utf-8").splitlines()
    for line in listed:
        digest, name = line.split(" *")
        assert sha256(ROOT / name) == digest, f"{name} changed"
    training = json.loads((ROOT / "artifacts/p2_t2_lightgbm_full/training_manifest.json").read_text(encoding="utf-8"))
    stability = json.loads((ROOT / "artifacts/p2_t3_stability_full/evaluation_report.json").read_text(encoding="utf-8"))
    return {"files_checked": len(listed), "lightgbm_search_configurations": len(training["search_results"]),
            "stability_cohorts": len(stability["cohorts"]),
            "stability_variants": len(stability["experiment_freeze"]["feature_variants"])}


if __name__ == "__main__":
    found = {name: study(name, expected) for name, expected in EXPERIMENTS.items()}
    found["research_window_results"] = named(found)
    found["m4b"], found["released"] = m4b(), released()
    found["project_data_fits_m3a_to_m4b"] = sum(found[name]["fits"] for name in (*EXPERIMENTS, "m4b"))
    assert found["project_data_fits_m3a_to_m4b"] == 377
    output = Path(__file__).with_name("inventory.json")
    output.write_text(json.dumps(found, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    for name in (*EXPERIMENTS, "m4b"):
        print(name, found[name]["fits"], "fits")
    print("total", found["project_data_fits_m3a_to_m4b"], "- every file matches its recorded hash")
