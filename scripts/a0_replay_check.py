"""Check the historical replay with the real A0 model and development payments. The owner's computer only.

  python scripts/a0_replay_check.py full     Days 102 to 140: saved scores, order, daily queues
  python scripts/a0_replay_check.py smoke    Days 102 and 103: later payments, interruption, reasons

It uses the product's own path: the loader, the feature engine, `prepare_replay`, the allocator and
PostgreSQL. What the database then holds is compared with M4B's saved A0 scores and its recorded 1%
review list, so research and product must agree exactly.

Read: the frozen training payments, and M4B's saved payments and labels of days 102 to 140, which were
opened on 25 December 2026. The raw dataset, which also holds the final-test days, is never opened. Labels
before day 102 are written as blank, so reading one would stop the run. No model is fitted and N3 is not
loaded. It works in a new database that it removes again, and a temporary folder. It prints PASS or FAIL,
counts and hashes. It never prints a payment, an ID, a score or a label.
"""

from __future__ import annotations

import argparse
from collections.abc import Iterable, Iterator
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile
import time

import numpy as np
import psycopg
from psycopg import sql

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import local_app  # noqa: E402
from api.db import apply_migrations, connect  # noqa: E402
from api.model_loader import A0_DIRECTORY  # noqa: E402
from core.model_catalog import HISTORICAL, KNOWN_SOURCES, ModelRefused  # noqa: E402
from experiments import m4b, source  # noqa: E402
from pipeline import prepare_replay as replay  # noqa: E402
from pipeline.evaluate_stability import _digest_ids, _digest_scores  # noqa: E402

DAY = 86_400
COLUMNS = (*source.PAYMENT_COLUMNS, "isFraud")
SMOKE_DAYS, SMOKE_PAYMENTS = (102, 103), 6_267
FROZEN = ROOT / "docs/research/m4-model-selection/m4b_frozen.json"
results: list[bool] = []


def check(passed: bool, text: str) -> None:
    results.append(bool(passed))
    print(f"{'PASS' if passed else 'FAIL'} {text}", flush=True)


def development_labels(plan: m4b.Plan) -> dict[str, str]:
    folder = plan.work / "labels"
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    if source.file_sha256(folder / "labels.csv") != manifest["labels_sha256"]:
        raise source.SourceRejected("the saved development labels changed")
    labels = {identifier: value for identifier, value in source._rows(folder / "labels.csv", source.LABEL_COLUMNS)}
    if len(labels) != plan.scored_rows or sum(value == "1" for value in labels.values()) != plan.positives:
        raise source.SourceRejected("the saved development labels do not match the plan")
    return labels


def development_rows(plan: m4b.Plan) -> Iterator[dict[str, str]]:
    """Training payments, then the payments up to day 140. Only scored days have a label."""
    labels = development_labels(plan)
    for row in source.stream_payments(plan.training_directory, plan.training):
        yield {**row, "isFraud": ""}
    for row in m4b._payments(plan):
        yield {**row, "isFraud": labels[row["TransactionID"]] if plan.scored(int(row["TransactionDT"])) else ""}


def write_source(folder: Path, rows: Iterable[dict[str, str]]) -> tuple[Path, Path]:
    payments, identity = folder / "development.csv", folder / "identity.csv"
    with payments.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    identity.write_text("TransactionID\n", encoding="utf-8")  # A0 uses no identity field.
    return payments, identity


def up_to_smoke_with_changed_later_payments(rows: Iterable[dict[str, str]]) -> Iterator[dict[str, str]]:
    """Every payment to day 103 unchanged, then day 104 with other amounts, and nothing after it."""
    for row in rows:
        day = int(row["TransactionDT"]) // DAY
        if day > SMOKE_DAYS[1] + 1:
            return
        yield {**row, "TransactionAmt": "99999"} if day > SMOKE_DAYS[1] else row


def saved_run(dsn: str, replay_id) -> tuple[list[tuple], list[tuple]]:
    with connect(dsn) as connection:
        rows = connection.execute(
            """SELECT rt.transaction_id, rt.transaction_dt, rt.relative_day, rt.event_ordinal, sr.risk_score,
                      sr.model_version, sr.model_hash, sr.preprocessor_hash, sr.feature_version, sr.feature_hash
                 FROM replay_transactions rt JOIN score_records sr USING (replay_id, transaction_id)
                WHERE rt.replay_id=%s ORDER BY rt.event_ordinal""", (replay_id,)).fetchall()
        queue = connection.execute(
            """SELECT rt.relative_day, cr.daily_rank, cr.transaction_id, cr.daily_capacity, cr.selection_reason
                 FROM case_recommendations cr JOIN replay_transactions rt USING (replay_id, transaction_id)
                WHERE cr.replay_id=%s ORDER BY 1, 2""", (replay_id,)).fetchall()
    return rows, queue


def check_run(rows: list[tuple], queue: list[tuple], runtime, wanted: np.ndarray) -> None:
    scores = np.array([row[4] for row in rows], dtype="<f8")
    check(scores.tobytes() == wanted.tobytes(),
          f"scores: {len(rows)} saved in the database, each equal bit for bit to M4B's saved A0 score")
    check({row[5:] for row in rows} == {(runtime.model_version, runtime.model_hash, runtime.preprocessor_hash,
                                         runtime.feature_version, runtime.feature_hash)},
          "every score names the model, preprocessor and feature code that made it")
    keys = [(row[1], row[0]) for row in rows]
    check(keys == sorted(keys) and [row[3] for row in rows] == list(range(1, len(rows) + 1)),
          "events are numbered in time order, without a gap")
    days: dict[int, list[tuple]] = {}
    for row in rows:
        days.setdefault(row[2], []).append(row)
    chosen = {day: [row[2] for row in queue if row[0] == day] for day in days}
    check(all(len(chosen[day]) == len(items) // 100 for day, items in days.items()),
          f"capacity: each of {len(days)} days holds exactly floor(0.01 x its payments), {len(queue)} reviews in all")
    # Worked out again without the allocator: highest score, then earlier time, then lower ID.
    check(all([row[0] for row in sorted(items, key=lambda r: (-r[4], r[1], r[0]))[:len(items) // 100]] == chosen[day]
              for day, items in days.items()), "ranking: each day's reviews are its highest scores, in order")
    check(all(row[3] == len(days[row[0]]) // 100 and
              f"rank {row[1]} within {row[3]} slots from {len(days[row[0]])} transactions" in row[4] for row in queue),
          "every selected case has its reason saved")


def prepare(dsn, key, kind, days, count, files, runtime, **options):
    return replay.prepare_replay(
        dsn, replay.ReplayDeclaration(key, kind, *days, days[1] - days[0] + 1, count, count), *files,
        replay.SourceHashes.from_paths(*files), runtime, **options)


def full(dsn: str, folder: Path, runtime, plan: m4b.Plan, frozen: dict, saved: np.ndarray) -> None:
    files = write_source(folder, development_rows(plan))
    result = prepare(dsn, "a0-check-full", "full", (plan.first_day, plan.last_day), plan.scored_rows, files, runtime)
    rows, queue = saved_run(dsn, result.replay_id)
    check_run(rows, queue, runtime, saved)
    digest = _digest_scores([row[0] for row in rows], np.array([row[4] for row in rows]))
    check(digest == frozen["a0"]["scores"], f"score digest {digest}")
    listed = _digest_ids([row[2] for row in queue])
    check(listed == frozen["review_lists"]["a0"]["0.01"], f"1% review list {listed}")


def stop_at(stage: str):
    def hook(reached: str) -> None:
        if reached == stage:
            raise ConnectionError("stopped on purpose")
    return hook


def stopped(call) -> bool:
    try:
        call()
    except ConnectionError:
        return True
    return False


def smoke(dsn: str, folder: Path, runtime, plan: m4b.Plan, frozen: dict, saved: np.ndarray) -> None:
    files = write_source(folder, up_to_smoke_with_changed_later_payments(development_rows(plan)))
    arguments = (dsn, "a0-check-smoke", "smoke", SMOKE_DAYS, SMOKE_PAYMENTS, files, runtime)
    interrupted = stopped(lambda: prepare(*arguments, failure_hook=stop_at("before_seal")))
    with connect(dsn) as connection:
        left = sum(connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0] for table in
                   ("replay_runs", "replay_transactions", "score_records", "case_recommendations"))
    check(interrupted and left == 0, f"a preparation stopped before its end left {left} rows")
    result = prepare(*arguments)
    rows, queue = saved_run(dsn, result.replay_id)
    check(not result.existing, "the same command then finished it. Day 104 was changed and days 105 to 140 removed:")
    check_run(rows, queue, runtime, saved[:SMOKE_PAYMENTS])
    again = prepare(*arguments)
    check(again.existing and again.replay_id == result.replay_id and saved_run(dsn, result.replay_id) == (rows, queue),
          "repeating it returned the saved replay and changed nothing")

    def explain(**options):
        return replay.prepare_model_explanations_from_csv(
            dsn, result.replay_id, files[0], runtime, folder / "checkpoint.json", batch_size=32, **options)

    interrupted = stopped(lambda: explain(failure_hook=stop_at("after_commit_before_checkpoint")))
    reasons = explain()
    check(interrupted and (reasons.total, reasons.existing, reasons.inserted) == (len(queue), 32, len(queue) - 32),
          f"reasons: stopped after 32, then completed to {reasons.total}")
    check(reasons.maximum_reconciliation_error < 1e-8,
          f"every case's reasons add up to its raw score. Reasons digest {reasons.ordered_digest}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("part", choices=("full", "smoke"))
    part = parser.parse_args().part
    started = time.monotonic()
    settings = local_app.local_settings()
    admin, database = local_app.local_dsn(settings, "postgres"), f"reviewbound_a0_check_{part}_{os.getpid()}"
    try:
        plan, frozen = m4b.REAL, json.loads(FROZEN.read_text(encoding="utf-8"))
        scores_file = plan.work / "score-a0-1/scores.f8"
        if source.file_sha256(scores_file) != frozen["artifacts"]["score-a0-1/scores.f8"]:
            raise source.SourceRejected("M4B's saved A0 scores are not the ones in the frozen record")
        saved = np.fromfile(scores_file, dtype="<f8")
        refused = []
        for kind in KNOWN_SOURCES:
            if kind != HISTORICAL:
                try:
                    replay.load_replay_model(kind, A0_DIRECTORY)
                except ModelRefused as error:
                    refused.append(error.code)
        check(refused == ["unsuitable_data_source"] * 3, "merchant, synthetic and Test Mode data are refused")
        runtime = replay.load_replay_model(HISTORICAL, A0_DIRECTORY)
        check(True, f"loaded A0 {runtime.model_version}, inputs {runtime.feature_version}")
        local_app.create_database(admin, database)
        try:
            dsn = local_app.local_dsn(settings, database)
            apply_migrations(dsn)
            with tempfile.TemporaryDirectory() as folder:
                {"full": full, "smoke": smoke}[part](dsn, Path(folder), runtime, plan, frozen, saved)
        finally:
            with psycopg.connect(admin, autocommit=True) as connection:  # Only the database made above.
                connection.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(database)))
    except (ModelRefused, m4b.Refused, FileNotFoundError, ValueError) as error:
        # These messages name a file, a stage or a count, never a payment value.
        print(f"REFUSED {error}")
        return 1
    print(f"{'PASS' if all(results) else 'FAIL'} {part}: {sum(results)} of {len(results)} checks, "
          f"{time.monotonic() - started:.0f}s")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
