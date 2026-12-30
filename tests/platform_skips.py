"""Explicit skips for tests that need an operating system feature which only Windows has.

scripts/run_tests.py accepts this reason only for the tests it lists by name, only in a public
run and only on a system that is not Windows. A full local run on Windows still allows no skip.
"""

import os
import unittest

WINDOWS_ONLY = "platform not supported: needs Windows job objects"


def windows_only(item):
    return unittest.skipUnless(os.name == "nt", WINDOWS_ONLY)(item)
