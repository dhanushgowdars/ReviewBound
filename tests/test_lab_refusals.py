"""Release plan 11.4: every refusal of the lab answers is listed for its screen, and the committed results are pinned.

Reads source files and committed files only. No database.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
ROUTES = ("api/routes/replays.py", "api/routes/cases.py", "api/routes/policies.py", "api/routes/research_evidence.py", "api/main.py")
TABLE = ROOT / "docs/api/LAB_REFUSALS.md"

# Each committed result file and the SHA-256 recorded when it was made: final_result.json as locked in
# experiments/final_test.py, bridge_result.json as recorded in docs/phases/s3-bridge-local-check.md.
COMMITTED_RESULTS = {
    "docs/results/final-test/final_result.json": "8067976acc64a6cfab76e64f082bbe93e5ef9f6351fedb7be3abd8224f1a934a",
    "docs/results/final-test/final_frozen.json": "80ddd0618b22f3b1584cb33158fc160b5a73d2a3cf2afc15c9cfb5df3086608a",
    "docs/results/bridge-test/bridge_result.json": "618c2afef798e1a45affc83f16a4a2b42ba3989eca6508e9d8f86daa916a5b27",
}


class LabRefusalTableTests(unittest.TestCase):
    def test_every_refusal_in_the_lab_routes_is_listed_with_its_status(self):
        table = TABLE.read_text(encoding="utf-8")
        found = []
        for name in ROUTES:
            source = (ROOT / name).read_text(encoding="utf-8")
            found += re.findall(r'HTTPException\((\d{3}),\s*"([^"]+)"\)', source)
        self.assertGreater(len(found), 20)
        for status, detail in found:
            with self.subTest(status=status, detail=detail):
                rows = [line for line in table.splitlines() if f"`{detail}`" in line]
                self.assertTrue(rows, f"{detail!r} is not in LAB_REFUSALS.md")
                self.assertTrue(any(f"| {status} |" in row for row in rows), f"{detail!r} is not listed with {status}")


class CommittedResultTests(unittest.TestCase):
    def test_the_committed_result_files_are_the_ones_recorded(self):
        for name, digest in COMMITTED_RESULTS.items():
            with self.subTest(file=name):
                self.assertEqual(digest, hashlib.sha256((ROOT / name).read_bytes()).hexdigest())

    def test_the_pinned_final_result_is_the_one_the_final_test_lock_holds(self):
        from experiments.final_test import COMPLETED_RESULT_SHA256
        self.assertEqual(COMMITTED_RESULTS["docs/results/final-test/final_result.json"], COMPLETED_RESULT_SHA256)


if __name__ == "__main__":
    unittest.main()
