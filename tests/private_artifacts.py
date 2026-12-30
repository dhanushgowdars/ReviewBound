"""Explicit skips for tests that need local files which are never committed."""

from pathlib import Path
import unittest

PRIVATE_SKIP_PREFIX = "private artifact not present: "


def requires_private(*paths: Path):
    missing = [path.name for path in paths if not path.exists()]
    return unittest.skipIf(missing, PRIVATE_SKIP_PREFIX + ", ".join(missing))
