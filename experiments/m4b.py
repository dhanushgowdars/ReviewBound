"""M4B: one confirmation of N3 against the released model on days 102 to 140.

CLOSED. It ran once, on 25 December 2026, from commit 4945350. Every real stage now refuses, even if
the private files are missing. The record is docs/research/m4-model-selection/M4B_REPORT.md. Tests
use invented payments. The stages were one process each and ran in this order:

  python -m experiments.m4b extract-payments   the raw file up to day 140, label column not read
  python -m experiments.m4b fit 1              training period only (then: fit 2)
  python -m experiments.m4b score n3 1         payments only (then: score n3 2, score a0 1)
  python -m experiments.m4b freeze             hashes and every check that needs no label
  python -m experiments.m4b open-labels        once, after the frozen hashes are committed
  python -m experiments.m4b evaluate           rules and totals

Only two stages open the raw file, and both stop at the last byte of day 140. Each command starts
a worker that is ended at 5 minutes for a fit, 30 minutes in all, or 6 GB.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping, Sequence
import csv
from dataclasses import asdict, dataclass, field
from decimal import Decimal
import hashlib
import importlib.metadata
import io
import json
import math
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import time

import numpy as np

from experiments import m3b, runner, source, supervisor
from experiments.diagnostics import block_bootstrap, known_history
from experiments.encoding import FittedEncoder, _Vocabulary, fit_encoder
from experiments.measure import peak_memory_bytes
from experiments.plan import Setup
from experiments.source import PAYMENT_COLUMNS, SourceRejected, file_sha256
from experiments.table import build_table
from experiments.trainers import LightGBMTrainer
from pipeline.bootstrap import bootstrap_paired_day_metrics
from pipeline.evaluate_stability import _digest_ids, _digest_scores
from pipeline.train_lightgbm import LightGBMConfiguration, _classifier


ROOT = source.ROOT
PROTOCOL = ROOT / "docs/research/m4-model-selection/M4B_PROTOCOL.md"
APPROVED_PROTOCOL_SHA256: str | None = "da68c5d4598e4e40ad6340d805d999a365caf1f16d74c00b224504e21794d6c3"  # Set only by the commit that records the owner's approval.

COMPLETED_RESULT_SHA256: str | None = "10063cb919f104fe4c789b842ceab55cb755547f103b76177aaac4b7ef3ee93a"  # m4b_result.json. While this is set, nothing real runs.

CAPACITIES, PRIMARY = ("0.005", "0.01", "0.02", "0.05"), "0.01"
SECONDS = 86_400
PRECISION_FLOOR, FALSE_POSITIVE_CEILING = 0.40, 6.0        # The D-008 numbers.
HALF_LOSS_POINTS, AP_LOSS, SMALL_GAIN_POINTS = 2, 0.01, 3  # M3 rules 3, 6 and 1.
EXPLANATION_ERROR = 1e-8
SCORING_SECONDS, SCORING_BYTES = 60, 2 * 10**9
BOOTSTRAP_SHA256 = "77f494b2a146908ec1bf780df53b7574b9003dc4a1b2b763cee403132ee06014"
TOTAL_SECONDS, FIT_SECONDS, MEMORY_BYTES = 30 * 60, 5 * 60, 6 * 10**9
THREADS = 4
SOFTWARE = {"python": "3.14.7", "lightgbm": "4.6.0", "scikit-learn": "1.9.1", "numpy": "2.5.5",
            "scipy": "1.18.1", "joblib": "1.6.0"}
SETUP_SHA256 = "56489a0878386536395e92fbc3388ba2cc8d809a9945b02c5b1556bf0fe07b13"
CATEGORIES = ("ProductCD", "card2", "card3", "card4", "card5", "card6", "addr1", "addr2",
              "P_emaildomain", "R_emaildomain")
INPUTS = frozenset(CATEGORIES + (
    "TransactionAmt", "card1_prior_count", "card1_prior_mean_amount", "proxy_prior_count",
    "proxy_prior_mean_amount", "k_count_1h", "k_count_24h", "k_count_7d", "p_count_1h", "p_count_24h",
    "p_count_7d", "k_amount_sum_24h", "k_amount_sum_7d", "k_seconds_since_last", "p_seconds_since_last",
    "k_amount_ratio", "k_amount_distance", "k_same_amount_24h", "k_same_amount_7d", "amount_decimal_part",
    "k_new_payer_domain", "cards_new_region", "k_new_product", "k_speed_up", "k_payer_domains_7d",
    "cards_regions_7d", "same_charge_cards_24h", "relative_hour"))
SIMPLER = frozenset({"logistic_C=0.1", "logistic_C=1", "logistic_C=10", "decision_tree_depth=3_leaf=100",
                     "decision_tree_depth=3_leaf=500", "decision_tree_depth=4_leaf=100",
                     "decision_tree_depth=4_leaf=500"})
CODE = tuple(sorted(path.relative_to(ROOT).as_posix() for folder in ("core", "pipeline", "experiments")
                    for path in (ROOT / folder).glob("*.py")))
_supervised = False  # Set only in a worker that its supervisor has already limited.


class Refused(RuntimeError):
    """The step is not allowed now. Nothing was opened."""


@dataclass(frozen=True)
class Recorded:
    """What is already on record about the released model and the seven simpler ones."""

    daily: Mapping[str, Mapping[str, Sequence[Mapping[str, int]]]]  # model, capacity, days
    average_precision: float
    score_sha256: str
    queue_sha256: Mapping[str, str]
    identity_rows: int | None
    bootstrap_sha256: str | None


@dataclass(frozen=True)
class Plan:
    kind: str                       # "real" or "synthetic"
    training: source.TrainingContract
    training_directory: Path
    raw: Path
    identity: Path | None
    work: Path                      # Private: payments, models, scores, labels.
    public: Path                    # Hashes and totals only.
    history_rows: int               # After training, before the first scored day. History only.
    scored_rows: int
    first_time: int                 # First payment after the training period.
    first_day: int
    last_day: int
    second_half: int                # First day of the second half.
    positives: int
    recorded: Callable[[], Recorded]
    a0: Callable[[Sequence[Mapping[str, object]]], np.ndarray]
    simpler: frozenset[str]         # Exactly these simpler models must be compared.
    boundary: Callable[["Plan"], None] = lambda plan: None  # Why the first rows are the allowed ones.
    setup: Setup = field(default=m3b.N3)

    @property
    def rows(self) -> int:
        return self.training.rows + self.history_rows + self.scored_rows

    @property
    def end(self) -> int:
        return (self.last_day + 1) * SECONDS

    def scored(self, when: int) -> bool:
        return self.first_day * SECONDS <= when < self.end


# ---- the released model, read from its saved files -----------------------------------------

RELEASED = ROOT / "artifacts/p2_t2_lightgbm_full"
CHECKPOINT = ROOT / "artifacts/p2_t4_selection/daily_checkpoint.json"
ANALYSIS = ROOT / "artifacts/p2_t4_selection/analysis.json"
PINNED = {
    RELEASED / "lightgbm_selected.joblib": "0d1a1f6a5db266b2b49d6fc7611a32bf6516c0a6d0c30a579976f2de0bf61234",
    RELEASED / "full_preprocessor.joblib": "e093cf2bd4ca0fdbac256d83928f58660438836e9ad94b9e81f7a3dbbbb92cce",
    CHECKPOINT: "5df57c1b272e46e02a2e528107c25cf850982c04bcfe2a10eb26cb06eb8677b3",
    ANALYSIS: "79c413794d221be9861167319a25dd480f7bfaeb544119a3a04d3e3e173f2952",
}
RELEASED_NAME = "lightgbm_selected_626"


def _pinned(path: Path) -> Path:
    if file_sha256(path) != PINNED[path]:
        raise Refused(f"{path.name} is not the released file")
    return path


def released_record() -> Recorded:
    daily = json.loads(_pinned(CHECKPOINT).read_text(encoding="utf-8"))["queue_evidence"]["candidates"]
    saved = json.loads(_pinned(ANALYSIS).read_text(encoding="utf-8"))
    return Recorded(
        {("a0" if name == RELEASED_NAME else name): {c: v["daily"] for c, v in value["capacities"].items()}
         for name, value in daily.items()},
        0.24563781686773736,
        "4f601332e2a68c024177ca064c0a5f19f58d1f1040189f35d422df9a22d10822",
        {c: v["selected_ids_sha256"] for c, v in saved["aggregate_results"][RELEASED_NAME].items()},
        saved["lightgbm_identity_slices"][PRIMARY]["identity_present"]["rows"], BOOTSTRAP_SHA256)


def released_scores(rows: Sequence[Mapping[str, object]]) -> np.ndarray:
    import joblib

    preprocessor = joblib.load(_pinned(RELEASED / "full_preprocessor.joblib"))
    model = joblib.load(_pinned(RELEASED / "lightgbm_selected.joblib"))
    return np.asarray(model.booster_.predict(preprocessor.transform(rows), num_threads=THREADS), dtype=float)


SPLIT, COHORT = (ROOT / "data/processed" / name for name in ("split_manifest.json", "cohort_manifest.json"))
BOUNDARY = {
    SPLIT: "2c90cbccf565c08085e741104b142ae8cfd22c4d5d8d11c945a264e372999d9d",
    COHORT: "fbb155fb2385f4cae02c890f7f25a8e710cfb6f61a2f34ba8d6b791fe2faeb12"}
RAW_MODIFIED_NS = 1_795_691_918_998_728_500  # Before the hash, order and period scans of 26 November 2026.


def reconcile(split: Mapping, cohort: Mapping, plan: Plan) -> None:
    """The frozen counts must add up to exactly the rows this plan asks for."""
    ranges, days = split["period_ranges"], cohort["periods"]["validation"]
    dropped, kept = days["excluded_by_boundary_day"], days["eligibility"]
    if not (split["source_sha256"] == cohort["source_sha256"] == plan.training.recorded_source_sha256
            and split["counts"]["train"] == plan.training.rows
            and split["boundaries"]["train_end_inclusive"] == ranges["train"]["max"] == plan.training.train_end
            and ranges["validation"]["min"] == plan.first_time
            and dropped == {str(plan.first_day - 1): plan.history_rows,
                            str(plan.last_day + 1): split["counts"]["validation"] - plan.history_rows - plan.scored_rows}
            and days["reconciliation"]["eligible_count"] == plan.scored_rows
            and [kept["transaction_dt_start_inclusive"], kept["transaction_dt_end_exclusive"]]
            == [plan.first_day * SECONDS, plan.end]
            and plan.end <= ranges["validation"]["max"] < ranges["final_test"]["min"]):
        raise SourceRejected("the frozen manifests do not justify the rows this plan would read")


def real_boundary(plan: Plan) -> None:
    """Checked before the raw file is opened.

    P0-T4 recorded that this file is in time order and that its first 472,432 rows end the
    validation period. The last 426 of those are day 141. A count of rows therefore ends at day 140.
    That holds only while the file is the scanned one: same size, and not written since.
    """
    if any(file_sha256(path) != value for path, value in BOUNDARY.items()):
        raise SourceRejected("a frozen boundary manifest changed")
    reconcile(_read(SPLIT), _read(COHORT), plan)
    if plan.raw.stat().st_mtime_ns != RAW_MODIFIED_NS:
        raise SourceRejected("the raw file was written after its order was checked")


REAL = Plan(
    kind="real", training=source.FROZEN_TRAINING, training_directory=source.TRAINING_DIRECTORY,
    raw=source.RAW_SOURCE, identity=None,  # No record shows that the identity file is in order.
    work=ROOT / "data/processed/m4b", public=ROOT / "docs/research/m4-model-selection",
    history_rows=1_892, scored_rows=115_790, first_time=8_745_798, first_day=102, last_day=140,
    second_half=121, positives=4_551, recorded=released_record, a0=released_scores,
    simpler=SIMPLER, boundary=real_boundary)


def _approved(plan: Plan) -> None:
    if plan.kind == "synthetic":
        if (plan.raw.resolve() == source.RAW_SOURCE.resolve() or plan.identity is not None
                and plan.identity.resolve().parent == source.RAW_SOURCE.parent.resolve()):
            raise Refused("a made-up plan may not name the real data")
        return
    if COMPLETED_RESULT_SHA256 is not None:
        raise Refused("M4B is closed: it ran once and its result is final")
    if APPROVED_PROTOCOL_SHA256 is None or file_sha256(PROTOCOL) != APPROVED_PROTOCOL_SHA256:
        raise Refused("M4B is locked: the owner has not approved this exact protocol")
    if plan is not REAL:
        raise Refused("only the approved plan may use real data")
    if plan.setup.sha256() != SETUP_SHA256 or _software() != SOFTWARE:
        raise Refused("the setup or a package version is not the approved one")
    state = subprocess.run(["git", "status", "--porcelain", "--", "core", "pipeline", "experiments",
                            PROTOCOL.relative_to(ROOT).as_posix()], cwd=ROOT, capture_output=True)
    if state.returncode or state.stdout.strip():
        raise Refused("commit the code and the protocol first")


def _allow(plan: Plan) -> None:
    _approved(plan)
    if plan.kind == "real" and not _supervised:
        raise Refused("start real stages with python -m experiments.m4b, which enforces the limits")


def _software() -> dict[str, str]:
    return {"python": platform.python_version(),
            **{name: importlib.metadata.version(name) for name in SOFTWARE if name != "python"}}


def _identity(plan: Plan) -> dict[str, object]:
    """What must stay the same from the first stage to the last."""
    return {"code_sha256": {name: file_sha256(ROOT / name) for name in CODE},
            "protocol_sha256": file_sha256(PROTOCOL) if plan.kind == "real" else None,
            "setup_sha256": plan.setup.sha256(), "software": _software()}


def _unchanged(plan: Plan, identity: Mapping[str, object]) -> Mapping[str, object]:
    if _identity(plan) != identity:
        raise Refused("code, packages or protocol changed while a stage was running")
    return identity


def _recorded(plan: Plan) -> Recorded:
    """The record, refused unless it is complete and every model faced the same days and budgets."""
    record, names = plan.recorded(), {"a0"} | plan.simpler
    if not plan.simpler or set(record.daily) != names:
        raise Refused("the simpler models are not exactly the expected ones")
    if plan.kind == "real" and (plan.simpler != SIMPLER or record.bootstrap_sha256 != BOOTSTRAP_SHA256):
        raise Refused("the seven simpler models or the day samples are not the approved ones")
    if set(record.queue_sha256) != set(CAPACITIES) or not _share(record.average_precision):
        raise Refused("the released model's record is incomplete")
    for capacity in CAPACITIES:
        models = {name: daily[capacity] for name, daily in record.daily.items()}
        _comparable(models, range(plan.first_day, plan.last_day + 1))
        volumes = [sum(day[k] for k in COUNTS) for day in models["a0"]]
        if (sum(volumes) != plan.scored_rows
                or sum(day["tp"] + day["fn"] for day in models["a0"]) != plan.positives
                or any(day["tp"] + day["fp"] != int(Decimal(capacity) * n)
                       for day, n in zip(models["a0"], volumes))):
            raise Refused("the record disagrees with the payments, frauds or review budget")
    return record


COUNTS = ("tp", "fp", "fn", "tn")


def _share(value: object) -> bool:
    return isinstance(value, float) and math.isfinite(value) and 0 <= value <= 1


def _comparable(models: Mapping[str, Sequence[Mapping[str, int]]], days: Sequence[int]) -> None:
    """Same days in time order, and each day the same payments, frauds and reviews for every model."""
    days, first = list(days), None
    if not days or days != sorted(set(days)):
        raise Refused("the days are missing, repeated or out of order")
    for name, daily in models.items():
        if [set(day) for day in daily] != [{"day", *COUNTS}] * len(days) or [day["day"] for day in daily] != days:
            raise Refused(f"{name} does not have the expected days")
        if any(type(day[k]) is not int or day[k] < 0 for day in daily for k in COUNTS):
            raise Refused(f"{name} has an invalid count")
        shape = [(day["tp"] + day["fp"], day["tp"] + day["fn"], sum(day[k] for k in COUNTS)) for day in daily]
        first = first or shape
        if shape != first:
            raise Refused(f"{name} had different payments, frauds or reviews")


def _publish(directory: Path, files: Mapping[str, bytes]) -> None:
    """Write a folder completely or not at all. Never overwrite one."""
    if directory.exists():
        raise Refused(f"{directory.name} already exists")
    directory.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory.parent, prefix=".m4b-") as temporary:
        building = Path(temporary) / "stage"
        building.mkdir()
        for name, data in files.items():
            (building / name).write_bytes(data)
        os.rename(building, directory)


def _json(value: object) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def _publish_file(plan: Plan, name: str, value: object) -> None:
    """Write a public file completely or not at all. Never overwrite one."""
    with tempfile.TemporaryDirectory(dir=plan.work, prefix=".m4b-") as temporary:
        ready = Path(temporary) / name
        ready.write_bytes(_json(value))
        os.link(ready, plan.public / name)  # Fails if the file exists.


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


# ---- data ----------------------------------------------------------------------------------

def _check_training_rows(plan: Plan) -> None:
    expected = source.verify_training_source(plan.training_directory, plan.training)["files_sha256"]
    size = plan.raw.stat().st_size
    if plan.training.source_bytes is not None and size != plan.training.source_bytes:
        raise SourceRejected("the raw source size disagrees with the contract")
    lines = source.training_lines(plan.raw, plan.training.rows)
    header = next(csv.reader([next(lines)]))
    if any(header.count(name) != 1 for name in PAYMENT_COLUMNS + ("isFraud",)):
        raise SourceRejected("the source is missing a unique required column")
    at = [header.index(name) for name in PAYMENT_COLUMNS]
    digest, line = hashlib.sha256(), io.StringIO(newline="")
    writer = csv.writer(line, lineterminator="\n")
    writer.writerow(PAYMENT_COLUMNS)
    for text in lines:
        cells = source._cells(text, len(header))
        writer.writerow([cells[i] for i in at])
        digest.update(line.getvalue().encode())
        line.seek(0), line.truncate()
    if digest.hexdigest() != expected["payments.csv"]:
        raise SourceRejected("the raw training rows differ from the approved training-only file")


def _raw_rows(plan: Plan, audit: dict[str, int]) -> Iterator[tuple[int, list[str], dict[str, int]]]:
    """Every raw row up to the last scored one, with its time checked before anything else is used.

    First the training rows are read alone and must rebuild the approved file. Only then is a
    later row requested. Each scored row must also fall on the day its place in the file implies.
    """
    plan.boundary(plan)
    daily = _recorded(plan).daily["a0"][PRIMARY]
    day_at = np.repeat([day["day"] for day in daily], [sum(day[k] for k in COUNTS) for day in daily])
    _check_training_rows(plan)
    first_scored = plan.training.rows + plan.history_rows
    lines = source.training_lines(plan.raw, plan.rows, audit)
    header = next(csv.reader([next(lines)]))
    needed = PAYMENT_COLUMNS + ("isFraud",)
    if any(header.count(name) != 1 for name in needed):
        raise SourceRejected("the source is missing a unique required column")
    at = {name: header.index(name) for name in needed}
    previous = -1
    for position, line in enumerate(lines):
        cells = source._cells(line, len(header))
        when = int(cells[at["TransactionDT"]])
        training = position < plan.training.rows
        history = not training and position < first_scored
        inside = (when <= plan.training.train_end if training else
                  plan.training.train_end < when < plan.first_day * SECONDS if history else
                  when // SECONDS == day_at[position - first_scored])
        if when < previous or not inside:
            raise SourceRejected("a row is out of order or outside its period")
        if position == plan.training.rows and when != plan.first_time:
            raise SourceRejected("the first payment after training is not the recorded one")
        previous = when
        yield position, cells, at


def extract_payments(plan: Plan) -> dict[str, object]:
    """Save payments after the training cut. The label column is not read, kept or counted.

    The whole raw file cannot be hashed without reading the final period. Instead, its training
    rows must rebuild the approved training-only payments file exactly.
    """
    _allow(plan)
    identity = _identity(plan)
    audit: dict[str, int] = {}
    output, seen = io.StringIO(newline=""), set()
    later = csv.writer(output, lineterminator="\n")
    later.writerow(PAYMENT_COLUMNS)
    for position, cells, at in _raw_rows(plan, audit):
        row = [cells[at[name]] for name in PAYMENT_COLUMNS]
        if row[0] in seen:
            raise SourceRejected("duplicate TransactionID")
        seen.add(row[0])
        if position >= plan.training.rows:
            later.writerow(row)
    data = output.getvalue().encode()
    manifest = {
        "kind": "validation payments, no labels", "history_rows": plan.history_rows,
        "scored_rows": plan.scored_rows, "scored_days": [plan.first_day, plan.last_day],
        "time_limit_exclusive": plan.end, "columns": list(PAYMENT_COLUMNS),
        "payments_sha256": hashlib.sha256(data).hexdigest(),
        "raw_bytes_read": audit["bytes_read"], "raw_bytes_total": plan.raw.stat().st_size,
        "identity": _unchanged(plan, identity)}
    _publish(plan.work / "payments", {"payments.csv": data, "manifest.json": _json(manifest)})
    return manifest


def _payments(plan: Plan) -> list[dict[str, str]]:
    """The saved payments after training, checked again. There is no label in them."""
    directory = plan.work / "payments"
    if not directory.is_dir():
        raise Refused("run extract-payments first")
    if {entry.name for entry in directory.iterdir()} != {"payments.csv", "manifest.json"}:
        raise SourceRejected("unexpected files beside the payments")
    if file_sha256(directory / "payments.csv") != _read(directory / "manifest.json")["payments_sha256"]:
        raise SourceRejected("the payments file changed")
    rows = [dict(zip(PAYMENT_COLUMNS, cells))
            for cells in source._rows(directory / "payments.csv", PAYMENT_COLUMNS)]
    times = [int(row["TransactionDT"]) for row in rows]
    if (len(rows) != plan.history_rows + plan.scored_rows or times != sorted(times)
            or not plan.training.train_end < times[0] or times[-1] >= plan.end
            or sum(map(plan.scored, times)) != plan.scored_rows
            or len({row["TransactionID"] for row in rows}) != len(rows)):
        raise SourceRejected("the payments leave their period or their counts are wrong")
    return rows


# ---- fit and score -------------------------------------------------------------------------

def _save_encoder(encoder: FittedEncoder) -> bytes:
    return _json({"released_fields": encoder.released_fields, "recent_names": encoder.recent_names,
                  "names": encoder.names, "categorical": encoder.categorical,
                  "vocabularies": {name: asdict(v) for name, v in encoder.vocabularies.items()}})


def _load_encoder(path: Path) -> FittedEncoder:
    saved = _read(path)
    return FittedEncoder("native", *(tuple(saved[name]) for name in (
        "released_fields", "recent_names", "names", "categorical")), None,
        {name: _Vocabulary(**value) for name, value in saved["vocabularies"].items()})


def _model_settings(text: str) -> dict[str, str]:
    return dict(line[1:-1].split(": ", 1) for line in text.splitlines()
                if line.startswith("[") and line.endswith("]") and ": " in line)


def _check_inputs(names: Sequence[str], categorical: Sequence[int]) -> None:
    if len(names) != len(INPUTS) or set(names) != INPUTS or {names[i] for i in categorical} != set(CATEGORIES):
        raise Refused("the inputs are not the approved 38")


def fit(plan: Plan, run: int) -> dict[str, object]:
    """Learn category codes and the model from the training period. No later payment is opened."""
    _allow(plan)
    import lightgbm

    started, identity = time.perf_counter(), _identity(plan)
    data = runner.load_data(plan.training_directory, plan.training, "training_only")
    rows, setup, t = np.arange(len(data.table.ids)), plan.setup, plan.setup.training
    encoder = fit_encoder(setup.encoding, data.table, rows, setup.families,
                          without_inputs=setup.without_inputs)
    _check_inputs(encoder.names, encoder.categorical)
    encoded = encoder.transform(data.table, rows)
    fitting = time.perf_counter()
    model = _classifier(LightGBMConfiguration(t.leaves, t.depth, t.rate, t.leaf_rows),
                        n_estimators=t.trees)
    model.fit(encoded.values, data.labels, categorical_feature=list(encoder.categorical))
    fitted = time.perf_counter()
    facts = LightGBMTrainer._inspect(model.booster_, encoded)
    text = model.booster_.model_to_string(num_iteration=-1)
    settings = _model_settings(text)
    wanted = {"boosting": "gbdt", "objective": "binary", "num_iterations": t.trees,
              "num_leaves": t.leaves, "max_depth": t.depth, "learning_rate": t.rate,
              "min_data_in_leaf": t.leaf_rows, "bagging_fraction": 1, "feature_fraction": 1,
              "lambda_l1": 0, "lambda_l2": 0, "deterministic": 1, "num_threads": THREADS,
              **dict.fromkeys(("seed", "data_random_seed", "feature_fraction_seed", "bagging_seed", "drop_seed"),
                              setup.seed)}
    wrong = {name: settings.get(name) for name, value in wanted.items()
             if settings.get(name) != str(value)}
    if wrong or facts["trees_built"] != t.trees or model.booster_.num_feature() != len(INPUTS):
        raise Refused(f"LightGBM did not use the approved settings: {wrong}")
    sample = encoded.values[:10_000]
    if model.booster_.predict(sample).tobytes() != lightgbm.Booster(model_str=text).predict(
            sample, num_threads=THREADS).tobytes():
        raise Refused("saving the model as text changes its scores")
    files = {"model.txt": text.encode(), "encoder.json": _save_encoder(encoder)}
    meta = {
        "fit_rows": len(rows), "fit_positives": int(data.labels.sum()), "inputs": list(encoder.names),
        "training_files_sha256": data.identity, "encoder_sha256": encoder.describe()["sha256"],
        "files_sha256": {name: hashlib.sha256(value).hexdigest() for name, value in files.items()},
        "seconds": {"fit": fitted - fitting, "all": time.perf_counter() - started},
        "peak_bytes": peak_memory_bytes(), "identity": _unchanged(plan, identity)}
    _publish(plan.work / f"fit-{run}", {**files, "meta.json": _json(meta)})
    return meta


def queue(days: np.ndarray, times: np.ndarray, ids: np.ndarray, scores: np.ndarray, capacity: str) -> list[int]:
    from core.review_policy import allocate_daily

    rows = ({"TransactionID": i, "TransactionDT": t, "score": s}
            for i, t, s in zip(ids.tolist(), times.tolist(), scores.tolist()))
    return [item.transaction_id for item in
            allocate_daily(rows, capacity, closed_before=(int(days.max()) + 1) * SECONDS)]


def score(plan: Plan, who: str, run: int) -> dict[str, object]:
    """Score the evaluation days from payments alone, and check the reasons for selected ones."""
    _allow(plan)
    if who not in ("n3", "a0"):
        raise Refused("only N3 and the released model may be scored")
    identity = _identity(plan)
    later = _payments(plan)
    table = build_table([*source.stream_payments(plan.training_directory, plan.training), *later])
    rows = np.flatnonzero((table.days >= plan.first_day) & (table.days <= plan.last_day))
    ids, times = table.ids[rows], table.times[rows]
    if len(rows) != plan.scored_rows:
        raise SourceRejected("the scored rows disagree with the plan")
    extra: dict[str, object] = {}
    if who == "a0":
        started = time.perf_counter()
        scores = plan.a0([table.released[i] for i in rows])
        seconds = time.perf_counter() - started
        files = {"scores.f8": np.asarray(scores, "<f8").tobytes()}
    else:
        import lightgbm

        fitted = plan.work / f"fit-{run}"
        meta = _stage(plan, f"fit-{run}")
        if meta["identity"] != identity:
            raise Refused("code, packages or protocol changed after fitting")
        started = time.perf_counter()
        encoder = _load_encoder(fitted / "encoder.json")
        booster = lightgbm.Booster(model_str=(fitted / "model.txt").read_text(encoding="utf-8"))
        encoded = encoder.transform(table, rows)
        scores = np.asarray(booster.predict(encoded.values, num_threads=THREADS), dtype=float)
        seconds = time.perf_counter() - started
        _check_inputs(encoder.names, encoder.categorical)
        if encoder.describe()["sha256"] != meta["encoder_sha256"]:
            raise Refused("the saved category codes changed")
        raw = np.asarray(booster.predict(encoded.values, raw_score=True, num_threads=THREADS), dtype=float)
        chosen = np.isin(ids, queue(times // SECONDS, times, ids, scores, PRIMARY))
        parts = np.asarray(booster.predict(encoded.values[chosen], pred_contrib=True, num_threads=THREADS), dtype=float)
        files = {"scores.f8": np.asarray(scores, "<f8").tobytes(), "raw.f8": np.asarray(raw, "<f8").tobytes(),
                 "reasons.f8": np.asarray(parts, "<f8").tobytes()}
        if not np.isfinite(raw).all() or not np.isfinite(parts).all():
            raise Refused("a raw score or a reason is missing or not finite")
        extra = {"explained": int(chosen.sum()), "reasons_per_payment": int(parts.shape[1] - 1),
                 "largest_explanation_error": float(np.abs(parts.sum(axis=1) - raw[chosen]).max()),
                 "fit_files_sha256": meta["files_sha256"], "encoder_sha256": meta["encoder_sha256"]}
    if len(scores) != len(ids) or not np.isfinite(scores).all() or scores.min() < 0 or scores.max() > 1:
        raise Refused("a score is missing or not finite")
    result = {"rows": len(ids), "score_sha256": _digest_scores(ids.tolist(), scores),
              "files_sha256": {name: hashlib.sha256(value).hexdigest() for name, value in files.items()},
              "seconds": seconds, "peak_bytes": peak_memory_bytes(), **extra,
              "payments_sha256": file_sha256(plan.work / "payments/payments.csv"),
              "identity": _unchanged(plan, identity)}
    _publish(plan.work / f"score-{who}-{run}", {**files, "meta.json": _json(result)})
    return result


# ---- before labels -------------------------------------------------------------------------

STAGES = {"payments": {"payments.csv", "manifest.json"},
          **dict.fromkeys(("fit-1", "fit-2"), {"model.txt", "encoder.json", "meta.json"}),
          **dict.fromkeys(("score-n3-1", "score-n3-2"), {"scores.f8", "raw.f8", "reasons.f8", "meta.json"}),
          "score-a0-1": {"scores.f8", "meta.json"}}
CHECKS = {"P1_same_code_and_packages", "P2_fits_identical", "P3_scores_identical",
          "P4_released_model_reproduced", "P5_same_days_payments_and_reviews", "P6_reasons_add_up",
          "P7_time_and_memory"}


def _stage(plan: Plan, name: str) -> dict:
    """The stage's own record, after its folder and the bytes of every file are checked against it."""
    folder = plan.work / name
    if not folder.is_dir():
        raise Refused(f"unfinished stages: {name}")
    if {entry.name for entry in folder.iterdir()} != STAGES[name]:
        raise Refused(f"{name} has missing or unexpected files")
    meta = _read(folder / ("manifest.json" if name == "payments" else "meta.json"))
    written = {"payments.csv": meta["payments_sha256"]} if name == "payments" else meta["files_sha256"]
    if {file: file_sha256(folder / file) for file in STAGES[name] - {"meta.json", "manifest.json"}} != written:
        raise Refused(f"a file of {name} changed after it was saved")
    return meta


def _artifacts(plan: Plan) -> tuple[dict[str, dict], dict[str, str]]:
    """Every stage record, and the hash of every private file. Refuses a score of another model."""
    meta = {name: _stage(plan, name) for name in STAGES}
    hashes = {f"{name}/{file}": file_sha256(plan.work / name / file)
              for name, files in STAGES.items() for file in sorted(files)}
    for name in ("score-n3-1", "score-n3-2", "score-a0-1"):
        if meta[name]["payments_sha256"] != hashes["payments/payments.csv"]:
            raise Refused(f"{name} used other payments")
    for run in ("1", "2"):
        fitted, scored = meta[f"fit-{run}"], meta[f"score-n3-{run}"]
        encoder = _load_encoder(plan.work / f"fit-{run}" / "encoder.json")
        _check_inputs(encoder.names, encoder.categorical)
        if (scored["fit_files_sha256"] != fitted["files_sha256"]
                or not encoder.describe()["sha256"] == scored["encoder_sha256"] == fitted["encoder_sha256"]
                or list(encoder.names) != fitted["inputs"]):
            raise Refused(f"score-n3-{run} does not belong to fit-{run}")
    training = source.verify_training_source(plan.training_directory, plan.training)["files_sha256"]
    if any(meta[f"fit-{run}"]["training_files_sha256"] != training for run in ("1", "2")):
        raise Refused("a model was fitted on other training files")
    if plan.kind == "real":
        for path in PINNED:
            _pinned(path)
    return meta, hashes


def _scored_payments(plan: Plan) -> tuple[list[dict[str, str]], np.ndarray, np.ndarray]:
    rows = [row for row in _payments(plan) if plan.scored(int(row["TransactionDT"]))]
    return (rows, np.array([int(row["TransactionID"]) for row in rows], np.int64),
            np.array([int(row["TransactionDT"]) for row in rows], np.int64))


def _numbers(plan: Plan, name: str, file: str = "scores.f8") -> np.ndarray:
    values = np.frombuffer((plan.work / f"score-{name}" / file).read_bytes(), "<f8")
    if file != "reasons.f8" and len(values) != plan.scored_rows or not np.isfinite(values).all():
        raise Refused(f"{file} of {name} is incomplete or not finite")
    return values


def _queues(plan: Plan, meta: Mapping[str, dict], ids: np.ndarray, times: np.ndarray) -> dict:
    """The review lists, made again from the saved scores, which must match their own digests."""
    lists = {}
    for name in ("n3", "a0"):
        scores = _numbers(plan, f"{name}-1")
        if _digest_scores(ids.tolist(), scores) != meta[f"score-{name}-1"]["score_sha256"]:
            raise Refused(f"the scores of {name} do not belong to these payments")
        lists[name] = {c: queue(times // SECONDS, times, ids, scores, c) for c in CAPACITIES}
    return lists


def _explanation_error(plan: Plan, run: int, ids: np.ndarray, chosen: Sequence[int]) -> float:
    """Add the saved reasons up again. Infinite if one is missing."""
    raw, scores = _numbers(plan, f"n3-{run}", "raw.f8"), _numbers(plan, f"n3-{run}")
    if np.abs(1 / (1 + np.exp(-raw)) - scores).max() > 1e-12:
        raise Refused("the raw scores do not belong to the scores")
    parts, mask = _numbers(plan, f"n3-{run}", "reasons.f8"), np.isin(ids, chosen)
    if not mask.any() or parts.size != mask.sum() * (len(INPUTS) + 1):
        return math.inf
    return float(np.abs(parts.reshape(int(mask.sum()), -1).sum(axis=1) - raw[mask]).max())


def freeze(plan: Plan) -> dict[str, object]:
    """Compare the repeats, list the reviews and decide every check that needs no label."""
    _allow(plan)
    if (plan.public / "m4b_frozen.json").exists():
        raise Refused("the frozen record already exists")
    missing = [name for name in STAGES if not (plan.work / name).is_dir()]
    if missing:
        raise Refused(f"unfinished stages: {missing}")
    identity, recorded = _identity(plan), _recorded(plan)
    meta, hashes = _artifacts(plan)
    _, ids, times = _scored_payments(plan)
    days = times // SECONDS
    first, second, a0 = meta["score-n3-1"], meta["score-n3-2"], meta["score-a0-1"]
    queues = _queues(plan, meta, ids, times)
    errors = [_explanation_error(plan, run, ids, queues["n3"][PRIMARY]) for run in (1, 2)]
    day_of = dict(zip(ids.tolist(), days.tolist()))
    same_work = all(
        [(int(d), int(n)) for d, n in zip(*np.unique(days, return_counts=True))]
        == [(d["day"], sum(d[k] for k in COUNTS)) for d in recorded.daily["a0"][c]]
        and all(np.bincount([day_of[i] for i in queues[name][c]], minlength=plan.last_day + 1)[d["day"]]
                == d["tp"] + d["fp"] for name in queues for d in recorded.daily["a0"][c])
        for c in CAPACITIES)
    n3 = (first, second)
    same = lambda one, two, files: all(hashes[f"{one}/{f}"] == hashes[f"{two}/{f}"] for f in files)
    checks = {
        "P1_same_code_and_packages": all(m["identity"] == identity for m in meta.values()),
        "P2_fits_identical": same("fit-1", "fit-2", ("model.txt", "encoder.json")),
        "P3_scores_identical": same("score-n3-1", "score-n3-2", ("scores.f8", "raw.f8", "reasons.f8")),
        "P4_released_model_reproduced": a0["score_sha256"] == recorded.score_sha256 and all(
            _digest_ids(queues["a0"][c]) == recorded.queue_sha256[c] for c in CAPACITIES),
        "P5_same_days_payments_and_reviews": bool(same_work),
        "P6_reasons_add_up": all(error <= EXPLANATION_ERROR for error in errors),
        "P7_time_and_memory": all(
            m["seconds"] <= SCORING_SECONDS and m["peak_bytes"] is not None and m["peak_bytes"] <= SCORING_BYTES
            for m in n3),
    }
    frozen = {
        "checks": checks, "passed": set(checks) == CHECKS and all(v is True for v in checks.values()),
        "identity": identity, "artifacts": hashes, "training": meta["fit-1"]["training_files_sha256"],
        "n3": {"inputs": meta["fit-1"]["inputs"], "encoder": meta["fit-1"]["encoder_sha256"],
               "scores": first["score_sha256"],
               "largest_explanation_error": max(errors) if math.isfinite(max(errors)) else None},
        "a0": {"scores": a0["score_sha256"]},
        "review_lists": {name: {c: _digest_ids(v) for c, v in lists.items()} for name, lists in queues.items()},
        "seconds": {name: m["seconds"] for name, m in meta.items() if "seconds" in m},
        "peak_bytes": {name: m["peak_bytes"] for name, m in meta.items() if "peak_bytes" in m}}
    if _artifacts(plan)[1] != hashes:
        raise Refused("a saved file changed while the record was being made")
    _unchanged(plan, identity)
    _publish_file(plan, "m4b_frozen.json", frozen)
    return frozen


def _frozen(plan: Plan, ids: np.ndarray, times: np.ndarray) -> tuple[dict[str, object], dict]:
    """The frozen record and its review lists, after every byte behind them is checked again."""
    path = plan.public / "m4b_frozen.json"
    if not path.is_file():
        raise Refused("nothing is frozen yet")
    frozen = _read(path)
    if frozen["passed"] is not True or set(frozen["checks"]) != CHECKS \
            or any(value is not True for value in frozen["checks"].values()):
        raise Refused("a check failed before labels. The released model stays and labels stay closed")
    if plan.kind == "real":
        saved = subprocess.run(["git", "show", f"HEAD:{path.relative_to(ROOT).as_posix()}"], cwd=ROOT,
                               capture_output=True, encoding="utf-8")
        if saved.returncode or json.loads(saved.stdout) != frozen:
            raise Refused("commit the frozen record before labels are opened")
    if frozen["identity"] != _identity(plan):
        raise Refused("code, packages, rules or protocol changed after freezing")
    meta, hashes = _artifacts(plan)
    if hashes != frozen["artifacts"]:
        raise Refused("a saved file changed after freezing")
    queues = _queues(plan, meta, ids, times)
    if {name: {c: _digest_ids(v) for c, v in lists.items()} for name, lists in queues.items()} \
            != frozen["review_lists"]:
        raise Refused("a review list differs from the frozen record")
    return frozen, queues


# ---- labels, once --------------------------------------------------------------------------

def open_labels(plan: Plan) -> dict[str, object]:
    """The single label opening. Only labels of the scored days are read."""
    _allow(plan)
    if (plan.work / "labels").exists():
        raise Refused("the labels were already opened")
    if (plan.public / "m4b_result.json").exists():
        raise Refused("a result already exists")
    if not (plan.public / "m4b_frozen.json").is_file():
        raise Refused("nothing is frozen yet")
    rows, ids, times = _scored_payments(plan)
    frozen, _ = _frozen(plan, ids, times)
    labels, skip = [], plan.training.rows + plan.history_rows
    for position, cells, at in _raw_rows(plan, {}):
        if position >= skip:
            if any(cells[at[name]] != value for name, value in rows[position - skip].items()):
                raise SourceRejected("the raw file no longer holds the payments that were scored")
            labels.append((int(cells[at["TransactionID"]]), cells[at["isFraud"]]))
    if [i for i, _ in labels] != ids.tolist() or {v for _, v in labels} != {"0", "1"}:
        raise SourceRejected("the labels do not belong to the scored payments")
    if sum(v == "1" for _, v in labels) != plan.positives:
        raise SourceRejected("the number of frauds disagrees with the record")
    data = ("TransactionID,isFraud\n" + "".join(f"{i},{v}\n" for i, v in labels)).encode()
    _publish(plan.work / "labels", {"labels.csv": data, "manifest.json": _json(
        {"labels_sha256": hashlib.sha256(data).hexdigest(), "rows": len(labels),
         "frozen_sha256": hashlib.sha256(_json(frozen)).hexdigest()})})
    return {"rows": len(labels), "labels_sha256": hashlib.sha256(data).hexdigest()}


def _labels(plan: Plan, frozen: Mapping[str, object], ids: np.ndarray) -> np.ndarray:
    """The saved labels. A0's recorded result, checked next in `evaluate`, ties down each of them."""
    folder = plan.work / "labels"
    if {entry.name for entry in folder.iterdir()} != {"labels.csv", "manifest.json"}:
        raise SourceRejected("unexpected files beside the labels")
    manifest = _read(folder / "manifest.json")
    if manifest["frozen_sha256"] != hashlib.sha256(_json(frozen)).hexdigest():
        raise Refused("the labels were opened for another frozen record")
    if file_sha256(folder / "labels.csv") != manifest["labels_sha256"]:
        raise SourceRejected("the labels file changed")
    labels = list(source._rows(folder / "labels.csv", source.LABEL_COLUMNS))
    if ([int(i) for i, _ in labels] != ids.tolist() or not {v for _, v in labels} <= {"0", "1"}
            or sum(v == "1" for _, v in labels) != plan.positives):
        raise SourceRejected("the labels do not match the scored payments or the recorded frauds")
    return np.array([v == "1" for _, v in labels])


def daily_counts(days: np.ndarray, fraud: np.ndarray, chosen: np.ndarray) -> list[dict[str, int]]:
    count = lambda mask, day: int((mask & (days == day)).sum())
    return [{"day": int(day), "tp": count(chosen & fraud, day), "fp": count(chosen & ~fraud, day),
             "fn": count(~chosen & fraud, day), "tn": count(~chosen & ~fraud, day)}
            for day in np.unique(days)]


def result_rules(n3: Sequence[Mapping[str, int]], recorded: Mapping[str, Sequence[Mapping[str, int]]],
                 n3_ap: float, a0_ap: float, second_half: int, simpler: frozenset[str],
                 bootstrap_sha256: str | None = None) -> dict[str, object]:
    """Every rule that needs labels. `recorded` holds A0 and the simpler models, day by day."""
    if not simpler or set(recorded) != {"a0"} | simpler:
        raise Refused("the simpler models are not exactly the expected ones")
    _comparable({"n3": n3, **recorded}, [day["day"] for day in recorded["a0"]])
    if not _share(n3_ap) or not _share(a0_ap):
        raise Refused("an average precision is missing or not finite")
    paired = bootstrap_paired_day_metrics({"n3": n3, **recorded}, challenger="n3")
    if bootstrap_sha256 not in (None, paired["sample_indices_sha256"]):
        raise Refused("the day samples differ from the recorded ones")
    gains = {name: paired["paired_differences"][f"n3_minus_{name}"]["recall"] for name in recorded}
    own, a0 = paired["candidates"]["n3"], recorded["a0"]
    halves = {}
    for title, part in (("first", lambda d: d < second_half), ("second", lambda d: d >= second_half)):
        reviews = sum(d["tp"] + d["fp"] for d in a0 if part(d["day"]))
        extra = sum(x["tp"] - y["tp"] for x, y in zip(n3, a0) if part(x["day"]))
        halves[title] = {"reviews": reviews, "extra": extra, "lowest_allowed": -HALF_LOSS_POINTS * reviews / 100}
    if any(h["reviews"] <= 0 for h in halves.values()):
        raise Refused("a half has no reviews")

    def bound(value: Mapping[str, object], side: str) -> float:
        """One end of an interval. Not a number, which passes no rule, unless every draw is defined."""
        whole = value["interval"] is not None and value["defined_replicates"] == paired["draws"]
        return value["interval"][side] if whole and not value["undefined_replicates"] else math.nan

    above = lambda value: bound(value, "lower") > 0
    reviews = sum(d["tp"] + d["fp"] for d in a0)
    extra = sum(x["tp"] - y["tp"] for x, y in zip(n3, a0))
    rules = {
        "R1_more_frauds_than_a0": above(gains["a0"]),
        "R2_precision_floor": bound(own["precision"], "lower") >= PRECISION_FLOOR,
        "R3_false_positive_ceiling": bound(own["false_positives_per_1000"], "upper") <= FALSE_POSITIVE_CEILING,
        "R4_beats_every_simpler_model": all(above(gains[name]) for name in sorted(simpler)),
        "R5_both_halves_hold": all(h["extra"] >= h["lowest_allowed"] for h in halves.values()),
        "R6_average_precision_holds": n3_ap >= a0_ap - AP_LOSS,
    }
    difference = [x["tp"] - y["tp"] for x, y in zip(n3, a0)]
    return {"rules": rules, "passed": all(rules.values()), "found": sum(d["tp"] for d in n3),
            "a0_found": sum(d["tp"] for d in a0), "reviews": reviews, "extra": extra,
            "small_gain": extra < SMALL_GAIN_POINTS * reviews / 100, "halves": halves, "n3": own,
            "recall_gain_over": gains, "average_precision": {"n3": n3_ap, "a0": a0_ap},
            "not_deciding_day_blocks": {str(n): block_bootstrap([difference], n) for n in (3, 7)
                                        if n <= len(difference)}}


def _identity_members(plan: Plan, ids: np.ndarray, expected: int) -> set[int]:
    """Which scored payments have identity data. Only IDs are used and no later row is requested.

    This is safe only if the file is in payment order. No record shows that it is, and a wrong
    order is seen only after the row was read. So the real plan does not use it.
    """
    wanted, last, found, previous = set(ids.tolist()), int(ids.max()), set(), -1
    if not 0 < expected <= len(wanted):
        raise SourceRejected("the expected number of identity rows is not possible")
    with plan.identity.open("rb", buffering=0) as handle:
        header = bytearray()
        while not header.endswith(b"\n"):
            byte = handle.read(1)
            if not byte:
                raise SourceRejected("the identity file ended inside its header")
            header += byte
        columns = header.decode("utf-8-sig").rstrip("\r\n").split(",")
        if columns[0] != "TransactionID" or columns.count("TransactionID") != 1:
            raise SourceRejected("unexpected identity header")
        held = b""
        while len(found) < expected:
            # Each match still missing needs a line of its own, at least one byte per column.
            safe = max(1, (expected - len(found)) * len(columns) - len(held))
            block = handle.read(min(source.CHUNK, safe))
            if not block:
                raise SourceRejected("the identity file ended early")
            *lines, held = (held + block).split(b"\n")
            for line in lines:
                cell = line.split(b",", 1)[0]
                if not cell.isdigit() or line.count(b",") < len(columns) - 1:
                    raise SourceRejected("malformed identity row")
                identifier = int(cell)
                if identifier <= previous or identifier > last:
                    raise SourceRejected("the identity file repeats an ID or is not in payment order")
                previous = identifier
                if identifier in wanted:
                    found.add(identifier)
        if held:
            raise SourceRejected("read past the last scored payment")  # Unreachable by construction.
    return found


def subgroups(plan: Plan, rows, ids, times, fraud, chosen: Mapping[str, np.ndarray], identity_rows) -> dict:
    """Frauds, frauds found and reviews spent. Totals only. Decides nothing."""
    training = list(source.stream_payments(plan.training_directory, plan.training))
    known = source.load_training_labels(plan.training_directory, plan.training)
    between = [row for row in _payments(plan) if not plan.scored(int(row["TransactionDT"]))]
    everything = [*training, *between, *rows]
    cards = [row["card1"] for row in everything]
    all_times = np.array([int(row["TransactionDT"]) for row in everything], np.int64)
    # Labels between the training cut and the first scored day stay unread, so they count as unknown.
    labels = np.array([known[int(row["TransactionID"])] for row in training] + [0] * len(between)
                      + fraud.astype(int).tolist())
    group = {delay: known_history(cards, all_times, labels, delay)[0][-len(rows):] for delay in (0, 28)}
    fitted_cards = {row["card1"] for row in training}
    parts = {
        "first_observed_positive": np.isin(group[0], ("U", "S0")),
        "card_with_earlier_fraud_0_days": group[0] == "S1",
        "card_with_earlier_fraud_28_days": group[28] == "S1",
        "card_unseen_in_training": np.array([row["card1"] not in fitted_cards for row in rows]),
        "product_C": np.array([row["ProductCD"] == "C" for row in rows]),
        "region_missing": np.array([row["addr1"] == "" for row in rows])}
    if plan.identity is not None and identity_rows:
        members = _identity_members(plan, ids, identity_rows)
        parts["identity_present"] = np.array([i in members for i in ids.tolist()])
        parts["identity_missing"] = ~parts["identity_present"]
    return {name: {"payments": int(part.sum()), "frauds": int((part & fraud).sum()),
                   **{who: {"found": int((part & fraud & mask).sum()), "reviews": int((part & mask).sum())}
                      for who, mask in chosen.items()}} for name, part in parts.items()}


def evaluate(plan: Plan) -> dict[str, object]:
    """Apply the frozen rules to the frozen scores. Trains and scores nothing."""
    _allow(plan)
    from sklearn.metrics import average_precision_score, brier_score_loss

    target = plan.public / "m4b_result.json"
    if target.exists():
        raise Refused("the result already exists")
    if not (plan.work / "labels").is_dir():
        raise Refused("run open-labels first")
    rows, ids, times = _scored_payments(plan)
    frozen, queues = _frozen(plan, ids, times)
    recorded, fraud, days = _recorded(plan), _labels(plan, frozen, ids), times // SECONDS
    scores = {name: _numbers(plan, f"{name}-1") for name in ("n3", "a0")}
    chosen = {name: {c: np.isin(ids, listed) for c, listed in lists.items()} for name, lists in queues.items()}
    daily = {name: {c: daily_counts(days, fraud, mask) for c, mask in lists.items()}
             for name, lists in chosen.items()}
    ap = {name: float(average_precision_score(fraud, value)) for name, value in scores.items()}
    if any(daily["a0"][c] != list(recorded.daily["a0"][c]) for c in CAPACITIES) \
            or not abs(ap["a0"] - recorded.average_precision) <= 1e-12:
        raise Refused("the released model's recorded result was not reproduced")
    by_model = lambda c: {name: value[c] for name, value in recorded.daily.items()}
    decision = result_rules(daily["n3"][PRIMARY], by_model(PRIMARY), ap["n3"], ap["a0"],
                            plan.second_half, plan.simpler, recorded.bootstrap_sha256)
    totals = lambda d: {k: sum(day[k] for day in d) for k in ("tp", "fp", "fn", "tn")}
    bins = np.minimum((scores["n3"] * 10).astype(int), 9)
    result = {
        "decision": "N3 may go to the owner" if decision["passed"] else "A0 stays",
        "primary": decision, "checks_before_labels": frozen["checks"],
        "other_budgets": {c: {name: totals(daily[name][c]) for name in daily} for c in CAPACITIES},
        "daily": {name: daily[name][PRIMARY] for name in daily},
        "reviews_in_both_lists": int((chosen["n3"][PRIMARY] & chosen["a0"][PRIMARY]).sum()),
        "brier": {name: float(brier_score_loss(fraud, value)) for name, value in scores.items()},
        "n3_score_bins": [{"bin": b, "payments": int((bins == b).sum()),
                           "mean_score": float(scores["n3"][bins == b].mean()),
                           "fraud_share": float(fraud[bins == b].mean())} for b in np.unique(bins).tolist()],
        "groups": subgroups(plan, rows, ids, times, fraud,
                            {name: chosen[name][PRIMARY] for name in chosen}, recorded.identity_rows)}
    if _frozen(plan, ids, times)[0] != frozen or not np.array_equal(_labels(plan, frozen, ids), fraud):
        raise Refused("the evidence changed during the evaluation")
    _publish_file(plan, "m4b_result.json", result)
    return result


# ---- limits --------------------------------------------------------------------------------

OUTPUTS = {"extract-payments": "payments", "open-labels": "labels", "freeze": "m4b_frozen.json",
           "evaluate": "m4b_result.json"}


def supervised(plan: Plan, words: Sequence[str], arguments: Sequence[str], *, total: float = TOTAL_SECONDS,
               one_fit: float = FIT_SECONDS, memory_bytes: int = MEMORY_BYTES) -> None:
    """Run one stage in a limited worker and keep count of the time used. One stage at a time."""
    _approved(plan)
    name = "-".join(words)
    output = OUTPUTS.get(name, name)
    if ((plan.public if output.endswith(".json") else plan.work) / output).exists():
        raise Refused(f"{output} already exists")
    plan.work.mkdir(parents=True, exist_ok=True)
    with runner._single_run(plan.work):
        _clear_unfinished(plan)
        path = plan.work / "time.json"
        history = _read(path) if path.exists() else []
        left = total - sum(entry["seconds"] for entry in history)
        # One repeat after an interruption. The evaluation only calculates, so it may be repeated.
        if name != "evaluate" and sum(entry["stage"] == name for entry in history) >= 2:
            raise Refused(f"{name} was already tried twice. Stop and report")
        if left <= 0:
            raise Refused("the total time is used up. Stop and report")
        entry = {"stage": name, "seconds": 0.0, "finished": False}

        def note(elapsed: float) -> None:
            entry["seconds"] = round(elapsed, 1)
            ready = plan.work / ".m4b-time.json"
            ready.write_bytes(_json([*history, entry]))
            os.replace(ready, path)

        note(0.0)
        started = time.monotonic()
        try:
            supervisor.supervise(arguments, seconds=min(left, one_fit) if words[0] == "fit" else left,
                                 memory_bytes=memory_bytes, folder=ROOT, tick=note)
            entry["finished"] = True
        finally:
            note(time.monotonic() - started)
            _clear_unfinished(plan)


def _clear_unfinished(plan: Plan) -> None:
    """Remove what a stopped worker was still building. Finished folders have other names."""
    for path in plan.work.glob(".m4b-*"):
        shutil.rmtree(path) if path.is_dir() else path.unlink()


def main(words: Sequence[str]) -> None:
    global _supervised
    words = list(words)
    worker = words[:1] == ["worker"]
    match words[worker:]:
        case [("extract-payments" | "freeze" | "open-labels" | "evaluate") as name]:
            stage = {"extract-payments": extract_payments, "freeze": freeze, "open-labels": open_labels,
                     "evaluate": evaluate}[name]
        case ["fit", ("1" | "2") as run]:
            stage = lambda plan: fit(plan, int(run))
        case ["score", "n3", ("1" | "2") as run]:
            stage = lambda plan: score(plan, "n3", int(run))
        case ["score", "a0", "1"]:
            stage = lambda plan: score(plan, "a0", 1)
        case _:
            raise SystemExit(__doc__)
    if not worker:
        return supervised(REAL, words, ["-m", "experiments.m4b", "worker", *words])
    supervisor.wait_for_signal()
    _supervised = True
    result = stage(REAL)
    print(json.dumps({k: v for k, v in result.items() if k != "identity"}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main(sys.argv[1:])
