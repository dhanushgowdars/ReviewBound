import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from experiments import source as module
from experiments.source import (
    PAYMENT_COLUMNS, SourceRejected, extract_training_source, file_sha256, load_training_labels,
    stream_payments, training_lines, verify_training_source,
)
from tests.experiment_fixtures import contract_for, make_source, payment, random_payments, raw_source


class BoundedReadTests(TestCase):
    def setUp(self):
        self.folder = TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / "raw.csv"

    def test_not_one_byte_after_the_training_rows_is_requested(self):
        rows = random_payments(1, 80)
        end = raw_source(self.path, rows, [0] * 80, tail=b"LATER ROWS AND LABELS" * 500)
        for chunk in (1, 7, 64, 1 << 20):
            with self.subTest(chunk=chunk), patch.object(module, "CHUNK", chunk):
                positions = []
                real_open = Path.open

                def watched(path, *args, **kwargs):
                    handle = real_open(path, *args, **kwargs)
                    read = handle.read

                    class Watch:
                        def __enter__(self): return self
                        def __exit__(self, *a): handle.close()
                        def read(self, size):
                            positions.append(handle.tell() + size)  # What is asked for.
                            return read(size)
                    return Watch()

                audit = {}
                with patch.object(Path, "open", watched):
                    lines = list(training_lines(self.path, 80, audit))
                self.assertEqual(81, len(lines))
                self.assertEqual(end, audit["bytes_read"])
                self.assertLessEqual(max(positions), end)

    def test_short_source_and_time_after_the_period_are_rejected(self):
        rows = [payment(i, 90_000 + i) for i in range(5)]
        raw_source(self.path, rows, [0, 1, 0, 0, 0])
        target = Path(self.folder.name) / "out"
        for contract in (contract_for(rows, [0, 1, 0, 0, 0], rows=6),
                         contract_for(rows, [0, 1, 0, 0, 0], train_end=90_003),
                         contract_for(rows, [0, 1, 0, 0, 0], positives=2),
                         contract_for(rows, [0, 1, 0, 0, 0], last_time=90_009),
                         contract_for(rows, [0, 1, 0, 0, 0], source_bytes=1)):
            with self.assertRaises(SourceRejected):
                extract_training_source(self.path, target, contract)
            self.assertFalse(target.exists())

    def test_disorder_duplicates_and_bad_labels_are_rejected(self):
        good = [payment(1, 90_000), payment(2, 90_001), payment(3, 90_002)]
        cases = (([good[1], good[0], good[2]], [0, 1, 0]),
                 ([good[0], good[0], good[2]], [0, 1, 0]), (good, [0, 1, 2]))
        for rows, labels in cases:
            raw_source(self.path, rows, labels)
            with self.assertRaises(SourceRejected):
                extract_training_source(self.path, Path(self.folder.name) / "out",
                                        contract_for(rows, labels))


class VerificationTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.rows = random_payments(2, 40)
        self.labels = [int(i % 9 == 0) for i in range(40)]
        self.source, self.contract = make_source(Path(folder.name), self.rows, self.labels)

    def rejected(self):
        for use in (verify_training_source, load_training_labels,
                    lambda *a: list(stream_payments(*a))):
            with self.assertRaises(SourceRejected):
                use(self.source, self.contract)

    def test_round_trip_keeps_text_exactly_and_keeps_labels_apart(self):
        self.assertEqual(self.rows, list(stream_payments(self.source, self.contract)))
        self.assertNotIn("isFraud", (self.source / "payments.csv").read_text().split("\n")[0])
        self.assertEqual({int(r["TransactionID"]): y for r, y in zip(self.rows, self.labels)},
                         load_training_labels(self.source, self.contract))

    def test_existing_source_is_never_overwritten(self):
        with self.assertRaises(FileExistsError):
            extract_training_source(self.source.parent / "raw.csv", self.source, self.contract)

    def test_missing_and_unexpected_files(self):
        extra = self.source / "validation.csv"
        extra.write_text("x")
        self.rejected()
        extra.unlink()
        (self.source / "manifest.json").rename(self.source.parent / "elsewhere.json")
        self.rejected()

    def test_changed_data_is_rejected_even_if_the_manifest_is_updated_to_match(self):
        path, manifest = self.source / "payments.csv", self.source / "manifest.json"
        pinned = contract_for(self.rows, self.labels, payments_sha256=file_sha256(path),
                              labels_sha256=file_sha256(self.source / "labels.csv"))
        verify_training_source(self.source, pinned)
        path.write_text(path.read_text().replace("debit", "other", 1))
        self.rejected()
        value = json.loads(manifest.read_text())
        value["files_sha256"]["payments.csv"] = file_sha256(path)
        manifest.write_text(json.dumps(value))
        with self.assertRaises(SourceRejected):
            verify_training_source(self.source, pinned)

    def test_every_manifest_claim_is_checked(self):
        manifest = self.source / "manifest.json"
        original = json.loads(manifest.read_text())
        for key in original:
            for change in ("drop", "alter"):
                value = json.loads(json.dumps(original))
                if change == "drop":
                    del value[key]
                else:
                    value[key] = "altered"
                manifest.write_text(json.dumps(value))
                with self.subTest(key=key, change=change), self.assertRaises(SourceRejected):
                    verify_training_source(self.source, self.contract)

    def test_the_raw_file_cannot_be_used_as_a_source(self):
        with self.assertRaises(SourceRejected):
            verify_training_source(self.source.parent / "raw.csv", self.contract)

    def test_allowlist_has_no_masked_or_identity_columns(self):
        self.assertEqual(14, len(PAYMENT_COLUMNS))
        self.assertFalse([n for n in PAYMENT_COLUMNS
                          if n[0] in "CDMV" and n[1:].isdigit() or n.startswith(("id_", "dist", "Device"))])
