"""The private backup on invented files: complete, checked, and never a silent partial copy."""

from contextlib import redirect_stdout
import io
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import private_backup as backup  # noqa: E402


class PrivateBackupTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        quiet = redirect_stdout(io.StringIO())
        quiet.__enter__()
        self.addCleanup(quiet.__exit__, None, None, None)
        self.home = Path(folder.name)
        (self.home / "in/deep").mkdir(parents=True)
        (self.home / "in/model.txt").write_text("model")
        (self.home / "in/deep/scores").write_bytes(b"\x00\x01")
        (self.home / "in/run.lock").touch()
        (self.home / "big").mkdir()
        (self.home / "big/x").write_text("x")
        self.sources = (("a", self.home / "in", True), ("b", self.home / "big", False))

    def test_copy_verify_and_restore_give_the_same_files(self):
        made = backup.create(self.home / "out", self.sources)
        self.assertEqual({"a/model.txt", "a/deep/scores", "b/x"}, set(backup.verify(made)))
        backup.restore(made, self.home / "back")
        self.assertEqual(b"\x00\x01", (self.home / "back/a/deep/scores").read_bytes())
        with self.assertRaisesRegex(backup.Refused, "already exists"):
            backup.restore(made, self.home / "back")
        small = backup.files(self.sources, only_essential=True)
        self.assertEqual({"a/model.txt", "a/deep/scores"}, set(small))

    def test_changed_missing_extra_or_unfinished_copies_are_refused(self):
        made = backup.create(self.home / "out", self.sources)
        file = made / "a/model.txt"
        file.write_text("other")
        with self.assertRaisesRegex(backup.Refused, "changed"):
            backup.verify(made)
        file.unlink()
        with self.assertRaisesRegex(backup.Refused, "missing or extra"):
            backup.verify(made)
        file.write_text("model")
        (made / "extra").write_text("")
        with self.assertRaisesRegex(backup.Refused, "missing or extra"):
            backup.verify(made)
        (made / "extra").unlink()
        backup.verify(made)
        (made / backup.LIST).unlink()
        with self.assertRaisesRegex(backup.Refused, "not a finished backup"):
            backup.verify(made)

    def test_missing_sources_settings_files_and_the_repository_are_refused(self):
        with self.assertRaisesRegex(backup.Refused, "missing"):
            backup.create(self.home / "out", (("a", self.home / "none", True),))
        with self.assertRaisesRegex(backup.Refused, "outside the repository"):
            backup.create(backup.ROOT / "artifacts/copy", self.sources)
        (self.home / "in/.env.local").write_text("")
        with self.assertRaisesRegex(backup.Refused, "never copied"):
            backup.create(self.home / "out", self.sources)
        self.assertFalse((self.home / "out").exists())

    def test_the_raw_dataset_is_not_a_source(self):
        self.assertFalse([name for name, *_ in backup.SOURCES if "data/raw" in name])
