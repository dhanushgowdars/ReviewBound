"""Step 2 (D-028): one invented payment from the feature engine, through the loader, to a saved queue.

The model is the invented 626-iteration stand-in of tests/test_model_loader.py, with its own manifests,
so the loader and `FrozenModelRuntime` check it exactly as they check A0. No real payment or model.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from api.db import apply_migrations, connect
from api.model_runtime import FEATURE_VERSION, MODEL_VERSION
from core.features import batch_features
from core.model_catalog import HISTORICAL, MESSAGES, ModelRefused
from pipeline import prepare_replay as replay
from tests.test_model_loader import make_a0_stand_in, sha

DSN = os.environ.get("REVIEWBOUND_S2_INFERENCE_TEST_DATABASE_URL")
DAY = 86_400
FIRST = 102
COLUMNS = ("TransactionID", "TransactionDT", "isFraud", "TransactionAmt", "ProductCD", "card1", "card2",
           "card3", "card4", "card5", "card6", "addr1", "addr2", "P_emaildomain", "R_emaildomain")


def payment(identifier: int, when: int, **changes) -> dict[str, str]:
    row = dict.fromkeys(COLUMNS, "")
    row.update(TransactionID=str(identifier), TransactionDT=str(when), isFraud=str(int(identifier % 37 == 0)),
               TransactionAmt=str(10 + identifier * 7 % 400), ProductCD="WCH"[identifier % 3],
               card1=str(1000 + identifier % 9), addr1=str(10 + identifier % 4),
               P_emaildomain=("a.test", "b.test")[identifier % 2])
    row.update(changes)
    return row


def day_of(day: int, count: int, start: int) -> list[dict[str, str]]:
    return [payment(start + i, day * DAY + i) for i in range(count)]


HISTORY = [payment(i, i * 5_000) for i in range(1, 121)]
BASE = [*HISTORY, *day_of(102, 200, 1_000), *day_of(103, 150, 2_000)]


@dataclass(frozen=True)
class Saved:
    replay_id: object
    existing: bool
    rows: list[tuple]   # transaction, day, ordinal, facts, score, model version, model hash, feature version
    queue: list[tuple]  # day, rank, transaction, capacity, reason


def write(folder: Path, name: str, rows) -> tuple[Path, Path]:
    source, identity = folder / f"{name}.csv", folder / "identity.csv"
    with source.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    identity.write_text("TransactionID\n", encoding="utf-8")
    return source, identity


class StandIn(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.home = Path(cls.temporary.name)
        cls.root, cls.model = make_a0_stand_in(cls.home, batch_features(BASE))

    def load(self, data_source: str = HISTORICAL):
        return replay.load_replay_model(data_source, self.model, root=self.root)


class LoadingTests(StandIn):
    def test_the_replay_model_is_a0_and_carries_its_verified_identity(self):
        runtime = self.load()
        self.assertEqual((MODEL_VERSION, FEATURE_VERSION), (runtime.model_version, runtime.feature_version))
        self.assertEqual(sha(self.model / "lightgbm_selected.joblib"), runtime.model_hash)

    def test_data_of_another_kind_is_refused_before_any_model_opens(self):
        for data_source in ("synthetic", "merchant", "test_mode", "", None):
            with self.subTest(source=data_source), \
                    patch("api.model_runtime.FrozenModelRuntime") as runtime, patch("joblib.load") as opened:
                with self.assertRaises(ModelRefused) as refused:
                    self.load(data_source)
                self.assertEqual("unsuitable_data_source", refused.exception.code)
                self.assertEqual(MESSAGES["unsuitable_data_source"], str(refused.exception))
                runtime.assert_not_called()
                opened.assert_not_called()

    def test_a_changed_model_file_is_refused(self):
        with patch("api.model_runtime.sha256_file", return_value="0" * 64), patch("joblib.load") as opened:
            with self.assertRaises(ModelRefused) as refused:
                self.load()
        self.assertEqual("model_files_refused", refused.exception.code)
        opened.assert_not_called()

    def test_a_model_made_for_other_inputs_is_refused_before_the_source_is_read(self):
        class Other:
            feature_version = "n3-feature-contract-v2"

            def score(self, vectors):
                raise AssertionError("scored")

        declaration = replay.ReplayDeclaration("other-inputs", "smoke", 102, 103, 2, 350, 350)
        with patch.object(replay, "_csv_rows", side_effect=AssertionError("read")):
            with self.assertRaises(ModelRefused) as refused:
                replay.prepare_replay("unused", declaration, Path("missing"), Path("missing"),
                                      replay.SourceHashes("0" * 64, "0" * 64), Other())
        self.assertEqual("feature_version_mismatch", refused.exception.code)

    def test_the_command_refuses_other_files_in_one_plain_line(self):
        source, identity = write(self.home, "not-the-dataset", BASE)
        arguments = ["prepare_replay", "--database-url", "unused", "--replay-key", "k", "--kind", "smoke",
                     "--start-day", "102", "--end-day", "103", "--expected-events", "350", "--transactions",
                     str(source), "--identity", str(identity), "--artifacts", str(self.model)]
        with patch("sys.argv", arguments), patch("api.model_runtime.FrozenModelRuntime") as runtime:
            with self.assertRaises(SystemExit) as refused:
                replay.main()
        runtime.assert_not_called()
        self.assertEqual(f"REFUSED unsuitable_data_source: {MESSAGES['unsuitable_data_source']}",
                         refused.exception.code)


@unittest.skipUnless(DSN, "set REVIEWBOUND_S2_INFERENCE_TEST_DATABASE_URL")
class SavedReplayTests(StandIn):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        apply_migrations(DSN)

    def setUp(self):
        with connect(DSN, autocommit=True) as connection:
            connection.execute("TRUNCATE replay_runs CASCADE")

    def prepare(self, key: str, rows, last_day: int = 103, **options) -> Saved:
        source, identity = write(self.home, key, rows)
        count = sum(FIRST <= int(row["TransactionDT"]) // DAY <= last_day for row in rows)
        result = replay.prepare_replay(
            DSN, replay.ReplayDeclaration(key, "smoke", FIRST, last_day, last_day - FIRST + 1, count, count),
            source, identity, replay.SourceHashes.from_paths(source, identity), self.load(), **options)
        with connect(DSN) as connection:
            saved = connection.execute(
                """SELECT rt.transaction_id, rt.relative_day, rt.event_ordinal, rt.permitted_facts, sr.risk_score,
                          sr.model_version, sr.model_hash, sr.feature_version
                     FROM replay_transactions rt JOIN score_records sr USING (replay_id, transaction_id)
                    WHERE rt.replay_id=%s ORDER BY rt.event_ordinal""", (result.replay_id,)).fetchall()
            queue = connection.execute(
                """SELECT rt.relative_day, cr.daily_rank, cr.transaction_id, cr.daily_capacity, cr.selection_reason
                     FROM case_recommendations cr JOIN replay_transactions rt USING (replay_id, transaction_id)
                    WHERE cr.replay_id=%s ORDER BY 1, 2""", (result.replay_id,)).fetchall()
        return Saved(result.replay_id, result.existing, saved, queue)

    def test_one_payment_from_the_feature_engine_to_the_queue(self):
        saved = self.prepare("one-payment", BASE)
        chosen = saved.queue[0][2]
        position = next(i for i, row in enumerate(BASE) if int(row["TransactionID"]) == chosen)
        vector = batch_features(BASE)[position]
        row = next(item for item in saved.rows if item[0] == chosen)
        self.assertEqual([row[4]], self.load().score([vector]))
        self.assertEqual({name: vector[name] for name in row[3]}, row[3])
        # The model named in the run is the file that scored.
        self.assertEqual({(MODEL_VERSION, sha(self.model / "lightgbm_selected.joblib"), FEATURE_VERSION)},
                         {item[5:] for item in saved.rows})
        best = max(item[4] for item in saved.rows if item[1] == FIRST)
        self.assertEqual((FIRST, 1, best), (*saved.queue[0][:2], row[4]))

    def test_later_payments_change_nothing_saved_about_earlier_ones(self):
        """Adding, changing or removing payments after day 102 leaves day 102 exactly as it was."""
        def first_day(saved):
            return [row for row in saved.rows if row[1] == FIRST], [row for row in saved.queue if row[0] == FIRST]

        expected = first_day(self.prepare("later-base", BASE))
        later = BASE[-150:]
        changed = [*BASE[:-150], *({**row, "TransactionAmt": "9999", "card1": "1001"} for row in later)]
        added = [*BASE, *(payment(9_000 + i, 103 * DAY + 500 + i, TransactionAmt="8888") for i in range(60))]
        self.assertEqual(expected, first_day(self.prepare("later-changed", changed)))
        self.assertEqual(expected, first_day(self.prepare("later-added", added)))
        self.assertEqual(expected, first_day(self.prepare("later-removed", BASE[:-150], last_day=102)))

    def test_an_earlier_payment_does_change_a_later_score(self):
        """The check above could not fail if history were ignored. It is not."""
        before = self.prepare("earlier-base", BASE).rows
        changed = [{**BASE[0], "TransactionAmt": "90000"}, *BASE[1:]]
        self.assertNotEqual([row[4] for row in before], [row[4] for row in self.prepare("earlier-changed", changed).rows])

    def test_each_closed_day_fills_exactly_its_capacity_with_a_reason(self):
        sizes = {102: 99, 103: 100, 104: 199, 105: 200, 106: 3_000}
        rows = [*HISTORY, *(row for day, count in sizes.items() for row in day_of(day, count, day * 10_000))]
        saved = self.prepare("capacity", rows, last_day=106)
        for day, count in sizes.items():
            with self.subTest(payments=count):
                queue = [row for row in saved.queue if row[0] == day]
                slots = count // 100
                self.assertEqual(slots, len(queue))
                self.assertEqual(list(range(1, slots + 1)), [row[1] for row in queue])
                # The same order worked out here without the allocator: score, then time, then ID.
                ranked = sorted((row for row in saved.rows if row[1] == day), key=lambda row: (-row[4], row[2]))
                self.assertEqual([row[0] for row in ranked[:slots]], [row[2] for row in queue])
                for _, rank, _, capacity, reason in queue:
                    self.assertEqual(slots, capacity)
                    self.assertIn(f"Relative day {day}: rank {rank} within {slots} slots from {count} transactions", reason)

    def test_a_preparation_that_stops_leaves_nothing_and_the_same_command_finishes_it(self):
        def stop_at(stage):
            def hook(reached):
                if reached == stage:
                    raise ConnectionError(stage)
            return hook

        for stage in ("after_scores", "before_seal"):
            with self.subTest(stage=stage):
                with self.assertRaises(ConnectionError):
                    self.prepare("stopped", BASE, failure_hook=stop_at(stage))
                with connect(DSN) as connection:
                    for table in ("replay_runs", "replay_transactions", "score_records", "case_recommendations",
                                  "restricted_transaction_outcomes", "audit_events"):
                        self.assertEqual(0, connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0], table)
        finished = self.prepare("stopped", BASE)
        again = self.prepare("stopped", BASE)
        self.assertEqual((False, True), (finished.existing, again.existing))
        self.assertEqual((finished.replay_id, finished.rows, finished.queue), (again.replay_id, again.rows, again.queue))
        whole = self.prepare("not-stopped", BASE)
        self.assertEqual((whole.rows, whole.queue), (finished.rows, finished.queue))


if __name__ == "__main__":
    unittest.main()
