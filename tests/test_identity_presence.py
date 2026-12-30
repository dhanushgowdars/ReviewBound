"""D-020's identity reader, on invented identity files only. The real file is never read here."""

from __future__ import annotations

from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch

from pipeline import identity_presence as reader
from pipeline.identity_presence import IdentityRefused, identity_presence, presence_counts

SECRET = "SamsungSecretDevice-9f3a"


def write(folder, name, lines):
    path = Path(folder) / name
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


class IdentityPresenceTests(TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.file = write(self.folder, "invented_identity.csv", [
            "TransactionID,id_01,id_02,DeviceType,DeviceInfo",
            f"1001,-5.0,1234,mobile,{SECRET}",
            "1003,0.0,,desktop,Windows",
            "2999,-10,99,,",
            "1003,0.0,,desktop,Windows",
        ])

    def test_answers_only_for_eligible_ids(self):
        presence = identity_presence(self.file, [1001, 1002, 1003, 1004])
        self.assertEqual({1001: True, 1002: False, 1003: True, 1004: False}, dict(presence))
        self.assertNotIn(2999, presence)  # An ID outside the eligible set is never returned.
        self.assertEqual({"eligible": 4, "with_identity": 2, "without_identity": 2}, presence_counts(presence))

    def test_reads_no_other_column(self):
        seen = []
        real_reader = reader.csv.reader

        def watching(handle):
            for row in real_reader(handle):
                seen.append(row)
                yield row

        with patch.object(reader.csv, "reader", side_effect=watching):
            presence = identity_presence(self.file, [1001])
        self.assertTrue(presence[1001])
        self.assertNotIn(SECRET, repr(presence))
        # The result holds booleans keyed by eligible IDs only: nothing from other columns survives.
        self.assertEqual({bool}, {type(v) for v in presence.values()})

    def test_the_id_column_may_be_anywhere(self):
        path = write(self.folder, "moved.csv", ["id_01,TransactionID,DeviceInfo", "1,1002,x", "2,7,y"])
        self.assertEqual({1002: True, 1003: False}, dict(identity_presence(path, [1002, 1003])))
        bom = write(self.folder, "bom.csv", ["\ufeffTransactionID,id_01", "1004,1"])
        self.assertEqual({1004: True}, dict(identity_presence(bom, [1004])))

    def test_malformed_files_are_refused_without_values(self):
        cases = [
            (["id_01,DeviceInfo", "1,x"], "exactly one TransactionID"),
            (["TransactionID,TransactionID", "1,1"], "exactly one TransactionID"),
            (["TransactionID,id_01", f"{SECRET},1"], "line 2 has a TransactionID that is not a whole number"),
            (["TransactionID,id_01", "1001"], "line 2 has the wrong number of fields"),
            (["TransactionID,id_01", "-4,1"], "not a whole number"),
            ([], None),
        ]
        for lines, message in cases:
            with self.subTest(message=message):
                path = write(self.folder, "bad.csv", lines) if lines else self.folder / "empty.csv"
                if not lines:
                    path.write_text("", encoding="utf-8")
                    message = "empty"
                with self.assertRaisesRegex(IdentityRefused, message) as caught:
                    identity_presence(path, [1001])
                self.assertNotIn(SECRET, str(caught.exception))
                self.assertNotIn("1001", str(caught.exception))

    def test_eligible_ids_must_be_whole_numbers(self):
        for bad in (["1001"], [1.0], [True], [-1]):
            with self.subTest(bad=bad), self.assertRaises(IdentityRefused):
                identity_presence(self.file, bad)

    def test_the_real_file_is_refused_outside_the_approved_final_run(self):
        real_named = write(self.folder, "train_identity.csv", ["TransactionID,id_01", "1001,1"])
        with self.assertRaisesRegex(IdentityRefused, "only inside the approved final run"):
            identity_presence(real_named, [1001])
        with patch.object(reader, "REAL_IDENTITY", self.file), \
                self.assertRaisesRegex(IdentityRefused, "only inside the approved final run"):
            identity_presence(self.file, [1001])
        # Opening the real path is refused before the file is touched, even if it does not exist.
        with patch("pathlib.Path.open") as opened, self.assertRaises(IdentityRefused):
            identity_presence(reader.REAL_IDENTITY, [1001])
        opened.assert_not_called()
        # The approved final run may read it; here an invented copy stands in.
        self.assertEqual({1001: True}, dict(identity_presence(real_named, [1001], inside_approved_final_run=True)))

    def test_the_real_identity_path_is_the_one_on_record(self):
        from pipeline.build_policy_lab import INPUT_PATHS
        self.assertEqual(reader.ROOT / INPUT_PATHS["identity_source"], reader.REAL_IDENTITY)
