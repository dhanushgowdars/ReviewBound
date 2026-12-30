"""Stage 2 (S4): the final test, once. D-008, D-019, D-020, D-023.

LOCKED. The real plan refuses every stage until the owner approves an exact protocol by its hash
(S5), and refuses for good once a result exists. Tests and the rehearsal use invented payments.
The stages are one process each, in this order:

  python -m experiments.final_test check        model, code and package hashes; then, real plan only,
                                                the source files. Nothing else is opened before this
  python -m experiments.final_test extract      payments up to day 181. The label column is not kept
  python -m experiments.final_test score        N3, A0 and the amount rule, and their 1% review lists
  python -m experiments.final_test freeze       hashes and counts. The owner commits the record
  python -m experiments.final_test open-labels  once: labels of the scored payments only
  python -m experiments.final_test evaluate     D-008 for N3, A0 and the rule beside it, identity groups
  python -m experiments.final_test receipt      hashes of every file the result rests on

Rules kept as approved: days 142 to 181 are scored, 112,780 payments in 40 days. Day 141 is history
only and never scored or labelled; no row after day 181 is kept. The review list is M4B's daily
1% list (`m4b.queue`, `core.review_policy.allocate_daily`): same share, ranking, rounding and ties.
D-008: N3's precision interval must reach at least 40% at its lower end, and its false positives
per 1,000 at most 6 at its upper end, from 2,000 day draws with seed 20261126. Pass or fail is
published. A0 and the amount rule are comparisons only (D-019). Identity groups decide nothing
(D-020). A stage that stops is started again from its own beginning; a finished stage never runs
again; nothing is overwritten.

`python -m experiments.final_test replay-m4b` is rehearsal step 2 (LC-6), on the owner's computer:
M4B's saved scores and labels for days 102 to 140 go through `judge`, which must give M4B's
published totals and intervals. It opens nothing after day 140 and fits nothing.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
import csv
from dataclasses import dataclass
import hashlib
import io
import json
import math
from pathlib import Path
import subprocess
import sys

import numpy as np

from experiments import m4b, source
from experiments.source import PAYMENT_COLUMNS, SourceRejected, file_sha256
from pipeline.bootstrap import bootstrap_paired_day_metrics
from pipeline.evaluate_stability import _digest_ids, _digest_scores
from pipeline.identity_presence import identity_presence

ROOT = source.ROOT
SECONDS = m4b.SECONDS
FIRST_DAY, LAST_DAY, HISTORY_ONLY_DAY = 142, 181, 141
PAYMENTS, DAYS = 112_780, 40
CAPACITY = m4b.PRIMARY                                   # "0.01", D-008's budget.
PRECISION_FLOOR, FALSE_POSITIVE_CEILING = m4b.PRECISION_FLOOR, m4b.FALSE_POSITIVE_CEILING
DRAWS, SEED = 2_000, 20_261_126
MODELS = ("n3", "a0", "amount_rule")                     # N3 decides. The others are comparisons.
PROTOCOL = ROOT / "docs/phases/s5-final-test-protocol.md"
APPROVED_PROTOCOL_SHA256: str | None = "cdf20350b2e6c31fa154ba0c89b37a62f1662a4415c552ec2efe3ad679638e0e"  # Set only by the commit that records the owner's S5 approval.
COMPLETED_RESULT_SHA256: str | None = "8067976acc64a6cfab76e64f082bbe93e5ef9f6351fedb7be3abd8224f1a934a"  # final_result.json. While this is set, nothing real runs.
CODE = tuple(sorted(path.relative_to(ROOT).as_posix() for folder in ("core", "pipeline", "experiments", "api")
                    for path in (ROOT / folder).glob("*.py")))
FILES = {"check": {"record.json"}, "extract": {"payments.csv", "manifest.json"},
         "score": {"scores.f8", "queues.json", "meta.json"}, "labels": {"labels.csv", "manifest.json"}}
FROZEN, RESULT, RECEIPT = "final_frozen.json", "final_result.json", "final_receipt.json"
Refused = m4b.Refused
_json, _read, _publish = m4b._json, m4b._read, m4b._publish


def _pinned_models() -> dict[str, dict[str, str]]:
    """The exact files named in D-019. Read from where they are already pinned, never typed again."""
    from core.n3_package import N3_ENCODER_SHA256, N3_MODEL_SHA256

    # A0: the rebuilt encoding file that M4B ran, as D-019 says, not D-009's historical one.
    return {"n3": {"model": N3_MODEL_SHA256, "codes": N3_ENCODER_SHA256},
            "a0": {"model": m4b.PINNED[m4b.RELEASED / "lightgbm_selected.joblib"],
                   "preprocessor": m4b.PINNED[m4b.RELEASED / "full_preprocessor.joblib"]}}


def _pinned_sources() -> dict[str, str]:
    from pipeline.build_policy_lab import EXPECTED_HASHES

    return {"raw": EXPECTED_HASHES["transaction_source"], "identity": EXPECTED_HASHES["identity_source"]}


def _real_models() -> dict[str, object]:
    from api.model_loader import load_model
    from core.model_catalog import A0_FEATURE_VERSION, HISTORICAL, N3_FEATURE_VERSION

    return {"n3": load_model("N3", data_source=HISTORICAL, feature_version=N3_FEATURE_VERSION),
            "a0": load_model("A0", data_source=HISTORICAL, feature_version=A0_FEATURE_VERSION)}


@dataclass(frozen=True)
class Plan:
    kind: str                                  # "real" or "invented"
    raw: Path                                  # Raw-format payments with an isFraud column.
    identity: Path | None
    work: Path                                 # Private: payments, scores, labels.
    public: Path                               # Hashes, counts and the result.
    models: Callable[[], Mapping[str, object]]  # Each with name, hashes, check_amounts and score.
    pinned_models: Mapping[str, Mapping[str, str]]
    pinned_sources: Mapping[str, str] | None   # Real plan: checked only after the models pass.
    payments: int = PAYMENTS
    days: int = DAYS
    first_day: int = FIRST_DAY
    last_day: int = LAST_DAY

    def scored(self, when: int) -> bool:
        return self.first_day * SECONDS <= when < (self.last_day + 1) * SECONDS


REAL = Plan(kind="real", raw=source.RAW_SOURCE, identity=ROOT / "data/raw/train_identity.csv",
            work=ROOT / "data/processed/final_test", public=ROOT / "docs/results/final-test",
            models=_real_models, pinned_models={}, pinned_sources={})  # Pins are read when used.


def _pins(plan: Plan) -> tuple[Mapping[str, Mapping[str, str]], Mapping[str, str] | None]:
    if plan.kind == "real":
        return _pinned_models(), _pinned_sources()
    return plan.pinned_models, plan.pinned_sources


# ---- permission ----------------------------------------------------------------------------

def _approved(plan: Plan) -> None:
    if plan.kind == "invented":
        real = {source.RAW_SOURCE.resolve(), REAL.identity.resolve()}
        if plan.raw.resolve() in real or plan.raw.name == source.RAW_SOURCE.name or (
                plan.identity is not None and (plan.identity.resolve() in real
                                               or plan.identity.name == REAL.identity.name)):
            raise Refused("an invented plan may not name the real data")
        return
    if plan is not REAL:
        raise Refused("only the approved plan may use real data")
    if COMPLETED_RESULT_SHA256 is not None:
        raise Refused("the final test is closed: it ran once and its result is final")
    if APPROVED_PROTOCOL_SHA256 is None or not PROTOCOL.is_file() \
            or file_sha256(PROTOCOL) != APPROVED_PROTOCOL_SHA256:
        raise Refused("the final test is locked: the owner has not approved this exact protocol")
    if m4b._software() != m4b.SOFTWARE:
        raise Refused("a package version is not the approved one")
    state = subprocess.run(["git", "status", "--porcelain", "--", *("core", "pipeline", "experiments", "api"),
                            PROTOCOL.relative_to(ROOT).as_posix()], cwd=ROOT, capture_output=True)
    if state.returncode or state.stdout.strip():
        raise Refused("commit the code and the protocol first")


def _allow(plan: Plan) -> None:
    _approved(plan)
    if plan.kind == "real" and not _supervised:
        raise Refused("start real stages with python -m experiments.final_test, which enforces the limits")
    if (plan.public / RESULT).exists():
        raise Refused("a result already exists. The final test runs once")


def _code() -> dict[str, str]:
    return {name: file_sha256(ROOT / name) for name in CODE}


# ---- stage records ------------------------------------------------------------------------

def _stage(plan: Plan, name: str) -> dict:
    """A finished stage folder, after its files are checked against its own record."""
    folder = plan.work / name
    if not folder.is_dir():
        raise Refused(f"run {name} first")
    if {entry.name for entry in folder.iterdir()} != FILES[name]:
        raise Refused(f"{name} has missing or unexpected files")
    record = _read(folder / ("record.json" if name == "check" else
                             "meta.json" if name == "score" else "manifest.json"))
    for file, digest in record.get("files_sha256", {}).items():
        if file_sha256(folder / file) != digest:
            raise Refused(f"a file of {name} changed after it was saved")
    return record


def _artifacts(plan: Plan) -> dict[str, str]:
    return {f"{name}/{file}": file_sha256(plan.work / name / file)
            for name in ("check", "extract", "score") for file in sorted(FILES[name])}


def _same_check(plan: Plan, record: Mapping[str, object]) -> None:
    """Code and packages must be the ones the check saw."""
    if record["code_sha256"] != _code() or record["software"] != m4b._software():
        raise Refused("code or packages changed after the check")


# ---- check: hashes before any data -------------------------------------------------------

def check(plan: Plan) -> dict[str, object]:
    _allow(plan)
    if (plan.work / "check").exists():
        raise Refused("check already finished")
    pinned_models, pinned_sources = _pins(plan)
    models = plan.models()
    if set(models) != {"n3", "a0"}:
        raise Refused("the check needs exactly N3 and A0")
    hashes = {name: dict(model.hashes) for name, model in models.items()}
    for name, wanted in pinned_models.items():
        if any(hashes[name].get(key) != value for key, value in wanted.items()):
            raise Refused(f"{name} is not the exact model named in D-019")
    sources = {}
    if pinned_sources is not None:  # Only after every model hash passed.
        sources = {"raw": file_sha256(plan.raw)}
        if plan.identity is not None:
            sources["identity"] = file_sha256(plan.identity)
        if any(sources[name] != value for name, value in pinned_sources.items() if name in sources):
            raise Refused("a source file is not the recorded one")
    record = {"plan": plan.kind, "models": hashes, "sources": sources, "code_sha256": _code(),
              "software": m4b._software(), "capacity": CAPACITY,
              "days": [plan.first_day, plan.last_day], "payments": plan.payments}
    plan.work.mkdir(parents=True, exist_ok=True)
    _publish(plan.work / "check", {"record.json": _json(record)})
    return record


# ---- extract: payments, no labels -------------------------------------------------------

def _source_rows(plan: Plan):
    """Raw rows up to the end of the last scored day, in time order. Stops at the first later row."""
    with plan.raw.open("r", newline="", encoding="utf-8") as handle:
        reader = csv.reader(handle)
        header = next(reader, [])
        needed = PAYMENT_COLUMNS + ("isFraud",)
        if any(header.count(name) != 1 for name in needed):
            raise SourceRejected("the source is missing a unique required column")
        at = {name: header.index(name) for name in needed}
        previous, end = -1, (plan.last_day + 1) * SECONDS
        for cells in reader:
            if len(cells) != len(header):
                raise SourceRejected("the source has a malformed row")
            when = int(cells[at["TransactionDT"]])
            if when < previous:
                raise SourceRejected("the source is not in time order")
            if when >= end:
                return  # Day 182 and later: not kept, not counted.
            previous = when
            yield cells, at


def extract(plan: Plan) -> dict[str, object]:
    _allow(plan)
    if (plan.work / "extract").exists():
        raise Refused("extract already finished")
    record = _stage(plan, "check")
    _same_check(plan, record)
    output, seen, per_day = io.StringIO(newline=""), set(), {}
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(PAYMENT_COLUMNS)
    for cells, at in _source_rows(plan):
        row = [cells[at[name]] for name in PAYMENT_COLUMNS]  # isFraud is not among them.
        if row[0] in seen:
            raise SourceRejected("duplicate TransactionID")
        seen.add(row[0])
        writer.writerow(row)
        day = int(row[1]) // SECONDS
        if plan.first_day <= day:
            per_day[day] = per_day.get(day, 0) + 1
    days = sorted(per_day)
    if days != list(range(plan.first_day, plan.last_day + 1)) or len(days) != plan.days:
        raise SourceRejected("the scored days are not the expected ones")
    if sum(per_day.values()) != plan.payments:
        raise SourceRejected("the number of scored payments disagrees with the published count")
    data = output.getvalue().encode()
    manifest = {"kind": "payments up to the last scored day, no labels", "rows": len(seen),
                "scored_rows": plan.payments, "scored_per_day": {str(d): per_day[d] for d in days},
                "files_sha256": {"payments.csv": hashlib.sha256(data).hexdigest()},
                "check_sha256": file_sha256(plan.work / "check/record.json")}
    _publish(plan.work / "extract", {"payments.csv": data, "manifest.json": _json(manifest)})
    return manifest


def _payments(plan: Plan) -> list[dict[str, str]]:
    manifest = _stage(plan, "extract")
    rows = [dict(zip(PAYMENT_COLUMNS, cells))
            for cells in source._rows(plan.work / "extract/payments.csv", PAYMENT_COLUMNS)]
    if len(rows) != manifest["rows"] or sum(plan.scored(int(r["TransactionDT"])) for r in rows) != plan.payments:
        raise SourceRejected("the saved payments disagree with their manifest")
    return rows


# ---- score: three rankings and their review lists ----------------------------------------

def _vectors(payments: Sequence[Mapping[str, str]], plan: Plan) -> tuple[np.ndarray, np.ndarray, dict]:
    """A0's and N3's inputs for the scored payments, built as LC-5 checked them."""
    from itertools import groupby

    from core.n3_features import N3FeatureReplay
    from experiments.table import build_table

    table = build_table(payments)
    scored = np.flatnonzero((table.days >= plan.first_day) & (table.days <= plan.last_day))
    n3, replay, position = [], N3FeatureReplay(), 0
    for _, group in groupby(payments, key=lambda row: int(row["TransactionDT"])):
        for vector in replay.process_timestamp(list(group)):
            if plan.first_day <= table.days[position] <= plan.last_day:
                n3.append(vector)
            position += 1
    return table.ids[scored], table.times[scored], {"a0": [table.released[i] for i in scored], "n3": n3}


def score(plan: Plan) -> dict[str, object]:
    from core.rules import RULE_VERSION, rank_rule

    _allow(plan)
    if (plan.work / "score").exists():
        raise Refused("score already finished")
    record = _stage(plan, "check")
    _same_check(plan, record)
    payments = _payments(plan)
    models = plan.models()
    if {name: dict(model.hashes) for name, model in models.items()} != record["models"]:
        raise Refused("a model differs from the one the check saw")
    models["n3"].check_amounts(row.get("TransactionAmt") for row in payments)  # D-023, every payment.
    ids, times, vectors = _vectors(payments, plan)
    scores = {"n3": np.asarray(models["n3"].score(vectors["n3"]), "<f8"),
              "a0": np.asarray(models["a0"].score(vectors["a0"]), "<f8"),
              "amount_rule": np.asarray([rank_rule(v).score for v in vectors["a0"]], "<f8")}
    if any(len(v) != plan.payments or not np.isfinite(v).all() for v in scores.values()):
        raise Refused("a score is missing or not finite")
    queues = {name: m4b.queue(times // SECONDS, times, ids, value, CAPACITY) for name, value in scores.items()}
    stacked = np.concatenate([scores[name] for name in MODELS]).astype("<f8").tobytes()
    lists = _json(queues)
    meta = {"models": list(MODELS), "rule_version": RULE_VERSION, "rows": plan.payments,
            "ids_sha256": _digest_ids(ids.tolist()),
            "score_digests": {name: _digest_scores(ids.tolist(), value) for name, value in scores.items()},
            "reviews": {name: len(value) for name, value in queues.items()},
            "files_sha256": {"scores.f8": hashlib.sha256(stacked).hexdigest(),
                             "queues.json": hashlib.sha256(lists).hexdigest()},
            "payments_sha256": file_sha256(plan.work / "extract/payments.csv")}
    _publish(plan.work / "score", {"scores.f8": stacked, "queues.json": lists, "meta.json": _json(meta)})
    return meta


def _scored(plan: Plan) -> tuple[np.ndarray, np.ndarray, dict[str, np.ndarray], dict[str, list[int]]]:
    """Saved scores and lists, after the lists are made again from the scores and must agree."""
    meta = _stage(plan, "score")
    rows = [r for r in _payments(plan) if plan.scored(int(r["TransactionDT"]))]
    ids = np.array([int(r["TransactionID"]) for r in rows], np.int64)
    times = np.array([int(r["TransactionDT"]) for r in rows], np.int64)
    values = np.frombuffer((plan.work / "score/scores.f8").read_bytes(), "<f8").reshape(len(MODELS), -1)
    scores = dict(zip(MODELS, values))
    queues = _read(plan.work / "score/queues.json")
    if meta["payments_sha256"] != file_sha256(plan.work / "extract/payments.csv") \
            or meta["ids_sha256"] != _digest_ids(ids.tolist()):
        raise Refused("the scores belong to other payments")
    for name in MODELS:
        if _digest_scores(ids.tolist(), scores[name]) != meta["score_digests"][name] \
                or m4b.queue(times // SECONDS, times, ids, scores[name], CAPACITY) != queues[name]:
            raise Refused(f"the review list of {name} does not follow from its scores")
    return ids, times, scores, queues


# ---- freeze, then labels once -----------------------------------------------------------

def freeze(plan: Plan) -> dict[str, object]:
    _allow(plan)
    if (plan.public / FROZEN).exists():
        raise Refused("the frozen record already exists")
    record = _stage(plan, "check")
    _same_check(plan, record)
    ids, times, _, queues = _scored(plan)
    days = times // SECONDS
    frozen = {"plan": plan.kind, "check": record, "artifacts": _artifacts(plan),
              "payments": int(len(ids)), "per_day": {str(d): int(n) for d, n in zip(*np.unique(days, return_counts=True))},
              "review_lists": {name: _digest_ids(value) for name, value in queues.items()},
              "reviews_per_day": {name: {str(d): int(n) for d, n in zip(*np.unique(
                  days[np.isin(ids, value)], return_counts=True))} for name, value in queues.items()},
              "rules": {"capacity": CAPACITY, "precision_floor": PRECISION_FLOOR,
                        "false_positive_ceiling": FALSE_POSITIVE_CEILING, "draws": DRAWS, "seed": SEED,
                        "deciding_model": "n3", "comparisons": ["a0", "amount_rule"]}}
    if len({json.dumps(v, sort_keys=True) for v in frozen["reviews_per_day"].values()}) != 1:
        raise Refused("the three review lists do not spend the same reviews each day")
    if _artifacts(plan) != frozen["artifacts"]:
        raise Refused("a saved file changed while the record was being made")
    plan.public.mkdir(parents=True, exist_ok=True)
    m4b._publish_file(plan, FROZEN, frozen)
    return frozen


def _frozen(plan: Plan) -> dict:
    path = plan.public / FROZEN
    if not path.is_file():
        raise Refused("nothing is frozen yet")
    frozen = _read(path)
    if plan.kind == "real":
        saved = subprocess.run(["git", "show", f"HEAD:{path.relative_to(ROOT).as_posix()}"], cwd=ROOT,
                               capture_output=True, encoding="utf-8")
        if saved.returncode or json.loads(saved.stdout) != frozen:
            raise Refused("commit the frozen record before labels are opened")
    if frozen["artifacts"] != _artifacts(plan):
        raise Refused("a saved file changed after freezing")
    _same_check(plan, frozen["check"])
    return frozen


def open_labels(plan: Plan) -> dict[str, object]:
    """The single label opening. Only labels of the scored payments are kept."""
    _allow(plan)
    if (plan.work / "labels").exists():
        raise Refused("the labels were already opened")
    frozen = _frozen(plan)
    rows = [r for r in _payments(plan) if plan.scored(int(r["TransactionDT"]))]
    labels, position = [], 0
    for cells, at in _source_rows(plan):
        if not plan.scored(int(cells[at["TransactionDT"]])):
            continue
        if position >= len(rows) or any(cells[at[n]] != v for n, v in rows[position].items()):
            raise SourceRejected("the source no longer holds the payments that were scored")
        labels.append((rows[position]["TransactionID"], cells[at["isFraud"]]))
        position += 1
    if position != len(rows) or not {v for _, v in labels} <= {"0", "1"}:
        raise SourceRejected("the labels do not belong to the scored payments")
    data = ("TransactionID,isFraud\n" + "".join(f"{i},{v}\n" for i, v in labels)).encode()
    manifest = {"rows": len(labels), "files_sha256": {"labels.csv": hashlib.sha256(data).hexdigest()},
                "frozen_sha256": hashlib.sha256(_json(frozen)).hexdigest()}
    _publish(plan.work / "labels", {"labels.csv": data, "manifest.json": _json(manifest)})
    return {"rows": len(labels)}


def _labels(plan: Plan, frozen: Mapping[str, object], ids: np.ndarray) -> np.ndarray:
    manifest = _stage(plan, "labels")
    if manifest["frozen_sha256"] != hashlib.sha256(_json(frozen)).hexdigest():
        raise Refused("the labels were opened for another frozen record")
    labels = list(source._rows(plan.work / "labels/labels.csv", source.LABEL_COLUMNS))
    if [int(i) for i, _ in labels] != ids.tolist():
        raise SourceRejected("the labels do not match the scored payments")
    return np.array([v == "1" for _, v in labels])


# ---- the decision -----------------------------------------------------------------------

def _bound(value: Mapping[str, object], side: str) -> float:
    """One end of an interval, or not a number, which passes no limit, unless every draw is defined."""
    if value["interval"] is None or value["undefined_replicates"] or value["defined_replicates"] != DRAWS:
        return math.nan
    return value["interval"][side]


def judge(daily: Mapping[str, Sequence[Mapping[str, int]]]) -> dict[str, object]:
    """D-008 for N3 from day totals; A0 and the amount rule beside it. Labels enter only as totals."""
    if set(daily) != set(MODELS):
        raise Refused("the decision needs exactly N3, A0 and the amount rule")
    m4b._comparable(daily, [day["day"] for day in daily["n3"]])
    paired = bootstrap_paired_day_metrics({name: daily[name] for name in MODELS}, challenger="n3",
                                          draws=DRAWS, seed=SEED)
    own = paired["candidates"]["n3"]
    limits = {"precision_lower_at_least_40_percent": _bound(own["precision"], "lower") >= PRECISION_FLOOR,
              "false_positives_upper_at_most_6": _bound(own["false_positives_per_1000"], "upper")
              <= FALSE_POSITIVE_CEILING}
    found = {name: sum(day["tp"] for day in daily[name]) for name in MODELS}
    passed = all(limits.values())
    if passed and found["n3"] >= found["a0"]:
        outcome = "N3 passed and found at least as many frauds as A0. N3 may become the lab's main model"
    elif passed:
        outcome = "N3 passed but found fewer frauds than A0. A0 stays and N3 is not called an improvement"
    else:
        outcome = "N3 failed. The failure is published and A0 stays, without being called the winner"
    return {"passed": passed, "limits": limits, "outcome": outcome, "found": found,
            "reviews": sum(day["tp"] + day["fp"] for day in daily["n3"]),
            "frauds": sum(day["tp"] + day["fn"] for day in daily["n3"]),
            "days": len(daily["n3"]), "candidates": paired["candidates"],
            "paired_differences": paired["paired_differences"],
            "sample_indices_sha256": paired["sample_indices_sha256"]}


def _groups(daily_of: Callable[[np.ndarray], dict], present: np.ndarray) -> dict[str, object]:
    """With and without an identity record. Counts always; intervals only where every draw is defined."""
    result = {}
    for name, mask in (("identity_present", present), ("identity_missing", ~present)):
        daily = daily_of(mask)
        counts = {model: {"found": sum(d["tp"] for d in daily[model]),
                          "reviews": sum(d["tp"] + d["fp"] for d in daily[model])} for model in MODELS}
        group = {"payments": int(mask.sum()), "frauds": sum(d["tp"] + d["fn"] for d in daily["n3"]),
                 "counts": counts, "intervals": None}
        if mask.any():
            paired = bootstrap_paired_day_metrics(daily, challenger="n3", draws=DRAWS, seed=SEED)
            whole = all(not math.isnan(_bound(paired["candidates"][m][k], "lower"))
                        for m in MODELS for k in ("precision", "recall", "false_positives_per_1000"))
            if whole:
                group["intervals"] = {m: paired["candidates"][m] for m in MODELS}
        result[name] = group
    return result


def evaluate(plan: Plan) -> dict[str, object]:
    _allow(plan)
    frozen = _frozen(plan)
    ids, times, _, queues = _scored(plan)
    fraud = _labels(plan, frozen, ids)
    days = times // SECONDS
    chosen = {name: np.isin(ids, value) for name, value in queues.items()}

    def daily_of(mask: np.ndarray) -> dict:
        return {name: _daily(days, fraud, chosen[name], mask) for name in MODELS}

    daily = daily_of(np.ones(len(ids), bool))
    result = {"plan": plan.kind, "frozen_sha256": hashlib.sha256(_json(frozen)).hexdigest(),
              **judge(daily), "daily": daily}
    if plan.identity is not None:
        presence = identity_presence(plan.identity, ids.tolist(), inside_approved_final_run=plan.kind == "real")
        result["identity_groups"] = _groups(daily_of, np.array([presence[i] for i in ids.tolist()]))
    if _artifacts(plan) != frozen["artifacts"]:
        raise Refused("a saved file changed during the evaluation")
    m4b._publish_file(plan, RESULT, result)
    return result


def _daily(days: np.ndarray, fraud: np.ndarray, chosen: np.ndarray, mask: np.ndarray) -> list[dict[str, int]]:
    """M4B's day totals, kept to `mask`. Every scored day stays, even with no payment in the group."""
    count = lambda part, day: int((part & mask & (days == day)).sum())
    return [{"day": int(d), "tp": count(chosen & fraud, d), "fp": count(chosen & ~fraud, d),
             "fn": count(~chosen & fraud, d), "tn": count(~chosen & ~fraud, d)} for d in np.unique(days)]


def receipt(plan: Plan) -> dict[str, object]:
    """Hashes of every file the result rests on, written once beside it."""
    _approved(plan)
    if (plan.public / RECEIPT).exists():
        raise Refused("the receipt already exists")
    if not (plan.public / RESULT).is_file():
        raise Refused("there is no result yet")
    result = _read(plan.public / RESULT)
    frozen = _frozen(plan)
    if result["frozen_sha256"] != hashlib.sha256(_json(frozen)).hexdigest():
        raise Refused("the result belongs to another frozen record")
    files = {**_artifacts(plan), **{f"labels/{f}": file_sha256(plan.work / "labels" / f) for f in FILES["labels"]},
             FROZEN: file_sha256(plan.public / FROZEN), RESULT: file_sha256(plan.public / RESULT)}
    value = {"plan": plan.kind, "passed": result["passed"], "outcome": result["outcome"],
             "files_sha256": files, "code_sha256": frozen["check"]["code_sha256"],
             "models": frozen["check"]["models"], "sources": frozen["check"]["sources"]}
    m4b._publish_file(plan, RECEIPT, value)
    return value


# ---- rehearsal step 2 (LC-6): M4B's saved days through the same decision ----------------

def replay_m4b_daily(labels: np.ndarray, ids: np.ndarray, times: np.ndarray,
                     scores: Mapping[str, np.ndarray]) -> dict[str, list[dict[str, int]]]:
    """Day totals of N3 and A0 from saved scores and labels, through the same list and count code."""
    days = times // SECONDS
    if int(days.max()) > m4b.REAL.last_day:
        raise Refused("rehearsal step 2 stops at day 140")
    everyone = np.ones(len(ids), bool)
    return {name: _daily(days, labels, np.isin(ids, m4b.queue(days, times, ids, scores[name], CAPACITY)), everyone)
            for name in ("n3", "a0")}


def replay_m4b() -> int:
    """LC-6 on the owner's computer. Reads M4B's frozen payments, scores and labels; days 102 to 140 only."""
    print("REHEARSAL ONLY: M4B days 102 to 140, already published. Not a held-out result")
    plan = m4b.REAL
    published = _read(m4b.PROTOCOL.parent / "m4b_result.json")
    frozen = _read(m4b.PROTOCOL.parent / "m4b_frozen.json")
    for name in ("payments/payments.csv", "score-n3-1/scores.f8", "score-a0-1/scores.f8"):
        if file_sha256(plan.work / name) != frozen["artifacts"][name]:
            print(f"REFUSED {name} is not the file in M4B's frozen record")
            return 1
    _, ids, times = m4b._scored_payments(plan)
    fraud = m4b._labels(plan, frozen, ids)
    scores = {name: m4b._numbers(plan, f"{name}-1") for name in ("n3", "a0")}
    daily = replay_m4b_daily(fraud, ids, times, scores)
    same_days = daily == {name: published["daily"][name] for name in ("n3", "a0")}
    paired = bootstrap_paired_day_metrics(daily, challenger="n3", draws=DRAWS, seed=SEED)
    own, wanted = paired["candidates"]["n3"], published["primary"]["n3"]
    same_intervals = all(own[k]["interval"] == wanted[k]["interval"] for k in ("precision", "false_positives_per_1000"))
    print(f"{'PASS' if same_days else 'FAIL'} day totals of N3 and A0 equal M4B's published ones: {len(daily['n3'])} days")
    print(f"{'PASS' if same_intervals else 'FAIL'} N3's precision and false-positive intervals equal M4B's")
    print(f"     precision lower {own['precision']['interval']['lower']:.6f}, "
          f"false positives per 1,000 upper {own['false_positives_per_1000']['interval']['upper']:.6f}")
    return 0 if same_days and same_intervals else 1


# ---- running a stage: limits, interruption and the restart rule ----------------------------

STAGES = {"check": check, "extract": extract, "score": score, "freeze": freeze, "open-labels": open_labels,
          "evaluate": evaluate, "receipt": receipt}
OUTPUTS = {"check": "check", "extract": "extract", "score": "score", "freeze": FROZEN,
           "open-labels": "labels", "evaluate": RESULT, "receipt": RECEIPT}
TOTAL_SECONDS, MEMORY_BYTES = 60 * 60, 8 * 10**9  # Proposed for the S5 protocol, which fixes them.
TRIES = 2                                       # One repeat after an interruption, then stop and report.


def _launch(plan: Plan, name: str, seconds: float, memory_bytes: int, note: Callable[[float], None]) -> None:
    """A limited worker on the owner's computer (`experiments.supervisor`)."""
    from experiments import supervisor

    supervisor.supervise(["-m", "experiments.final_test", "worker", name], seconds=seconds,
                         memory_bytes=memory_bytes, folder=ROOT, tick=note)


def _clear_unfinished(plan: Plan) -> None:
    """Remove what a stopped stage was still building. Finished folders and files have other names."""
    import shutil

    for path in plan.work.glob(".m4b-*"):
        shutil.rmtree(path) if path.is_dir() else path.unlink()


def run_stage(plan: Plan, name: str, launch: Callable[..., None] = _launch, *,
              total: float = TOTAL_SECONDS, memory_bytes: int = MEMORY_BYTES) -> None:
    """One stage at a time, under a lock. A stopped stage leaves nothing half-written and may be tried
    once more from its own beginning, with the same settings. A finished stage never runs again."""
    _approved(plan)
    if name not in STAGES:
        raise Refused(f"no stage called {name}")
    output = OUTPUTS[name]
    if ((plan.public if output.endswith(".json") else plan.work) / output).exists():
        raise Refused(f"{output} already exists")
    plan.work.mkdir(parents=True, exist_ok=True)
    with m4b.runner._single_run(plan.work):
        _clear_unfinished(plan)
        path = plan.work / "time.json"
        history = _read(path) if path.exists() else []
        if sum(entry["stage"] == name for entry in history) >= TRIES:
            raise Refused(f"{name} was already tried {TRIES} times. Stop and report")
        left = total - sum(entry["seconds"] for entry in history)
        if left <= 0:
            raise Refused("the total time is used up. Stop and report")
        entry = {"stage": name, "seconds": 0.0, "finished": False}

        def note(elapsed: float) -> None:
            entry["seconds"] = round(elapsed, 1)
            ready = plan.work / ".m4b-time.json"
            ready.write_bytes(_json([*history, entry]))
            ready.replace(path)

        import time

        note(0.0)
        started = time.monotonic()
        try:
            launch(plan, name, left, memory_bytes, note)
            entry["finished"] = True
        finally:
            note(time.monotonic() - started)
            _clear_unfinished(plan)


_supervised = False  # Set only inside a worker that its supervisor has already limited.


def main(words: Sequence[str]) -> int:
    global _supervised
    words = list(words)
    if words == ["replay-m4b"]:
        return replay_m4b()
    worker = words[:1] == ["worker"]
    if len(words) != 1 + worker or words[worker] not in STAGES:
        raise SystemExit(__doc__)
    name = words[worker]
    if not worker:
        run_stage(REAL, name)
        return 0
    from experiments import supervisor

    supervisor.wait_for_signal()
    _supervised = True
    print(json.dumps(STAGES[name](REAL), indent=2, sort_keys=True, default=str)[:4000])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
