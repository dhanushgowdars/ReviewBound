"""Which skips the backend test runner accepts, checked on invented unittest output."""

from pathlib import Path
import sys
from unittest import TestCase

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import run_tests  # noqa: E402
from tests.platform_skips import WINDOWS_ONLY  # noqa: E402
from tests.private_artifacts import PRIVATE_SKIP_PREFIX  # noqa: E402

WINDOWS_TEST = "test_experiment_m4b.SupervisorTests.test_memory_limit_ends_the_worker"
PRIVATE = PRIVATE_SKIP_PREFIX + "analysis.json"


def output(*results, ran=None, summary=None):
    """Invented stderr of `python -m unittest -v`. Each result is (test id, outcome)."""
    lines = [f"{test.rsplit('.', 1)[1]} ({test}) ... {outcome}" for test, outcome in results]
    skipped = sum(outcome.startswith("skipped ") for _, outcome in results)
    if summary is None:
        summary = f"OK (skipped={skipped})" if skipped else "OK"
    count = len(results) if ran is None else ran
    return "\n".join([*lines, "", "-" * 70, f"Ran {count} tests in 0.010s", "", summary, ""])


def skip(reason):
    return f"skipped {reason!r}"


class SkipRuleTests(TestCase):
    def classify(self, stderr, *, public=True, os_name="posix"):
        return run_tests.classify_skips(stderr, public=public, os_name=os_name)

    def test_the_runner_and_the_test_helpers_use_the_same_reasons(self):
        self.assertEqual(WINDOWS_ONLY, run_tests.WINDOWS_ONLY_SKIP)
        self.assertEqual(PRIVATE_SKIP_PREFIX, run_tests.PRIVATE_SKIPS[0])

    def test_exactly_four_named_tests_may_skip_for_their_platform(self):
        allowed = run_tests.AUTHORIZED_PLATFORM_SKIPS
        self.assertEqual({WINDOWS_ONLY}, set(allowed))
        self.assertEqual(4, len(allowed[WINDOWS_ONLY]))
        self.assertNotIn("test_experiment_m4b.UnsupervisedWorkerTests.test_a_worker_without_a_supervisor_does_nothing",
                         allowed[WINDOWS_ONLY])

    def test_no_skips_pass(self):
        self.assertEqual(({"private": 0, "platform": 0}, []), self.classify(output(("m.C.test_a", "ok"))))

    def test_a_private_file_skip_passes_only_in_a_public_run(self):
        stderr = output(("m.C.test_a", skip(PRIVATE)), ("m.C.test_b", "ok"))
        self.assertEqual(({"private": 1, "platform": 0}, []), self.classify(stderr))
        accepted, problems = self.classify(stderr, public=False)
        self.assertEqual(0, sum(accepted.values()))
        self.assertEqual([f"unexpected skip: m.C.test_a: {PRIVATE}"], problems)

    def test_a_listed_windows_skip_passes_in_a_public_run_off_windows(self):
        stderr = output((WINDOWS_TEST, skip(WINDOWS_ONLY)))
        self.assertEqual(({"private": 0, "platform": 1}, []), self.classify(stderr))

    def test_a_windows_skip_on_windows_fails(self):
        _, problems = self.classify(output((WINDOWS_TEST, skip(WINDOWS_ONLY))), os_name="nt")
        self.assertEqual([f"unexpected skip: {WINDOWS_TEST}: {WINDOWS_ONLY}"], problems)

    def test_a_windows_skip_in_a_full_local_run_fails(self):
        _, problems = self.classify(output((WINDOWS_TEST, skip(WINDOWS_ONLY))), public=False)
        self.assertEqual(1, len(problems))

    def test_the_windows_reason_on_an_unlisted_test_fails(self):
        for test in ("test_experiment_m4b.SupervisorTests.test_new_case",
                     "test_experiment_m4b.UnsupervisedWorkerTests.test_a_worker_without_a_supervisor_does_nothing",
                     "test_other.SupervisorTests.test_memory_limit_ends_the_worker"):
            with self.subTest(test):
                _, problems = self.classify(output((test, skip(WINDOWS_ONLY))))
                self.assertEqual([f"unexpected skip: {test}: {WINDOWS_ONLY}"], problems)

    def test_a_listed_test_with_another_reason_fails(self):
        for reason in ("the limits are enforced on Windows only", WINDOWS_ONLY + " for now", "needs Windows"):
            with self.subTest(reason):
                _, problems = self.classify(output((WINDOWS_TEST, skip(reason))))
                self.assertEqual(1, len(problems))

    def test_unknown_reasons_fail_including_the_old_m4b_wording(self):
        for reason in ("needs the private released record", "not ready", "private artifact missing"):
            with self.subTest(reason):
                _, problems = self.classify(output(("m.C.test_a", skip(reason))))
                self.assertEqual([f"unexpected skip: m.C.test_a: {reason}"], problems)

    def test_a_skip_that_cannot_be_read_fails(self):
        # A test printed in the middle of its result line, so the line no longer parses.
        stderr = ("test_a (m.C.test_a) ... noise from the test\nskipped 'private artifact not present: x'\n\n"
                  "Ran 1 test in 0.010s\n\nOK (skipped=1)\n")
        accepted, problems = self.classify(stderr)
        self.assertEqual(0, sum(accepted.values()))
        self.assertEqual(["unittest reported 1 skips, but 0 could be read"], problems)

    def test_skip_lines_without_a_matching_total_fail(self):
        stderr = output(("m.C.test_a", skip(PRIVATE)), summary="OK")
        _, problems = self.classify(stderr)
        self.assertEqual(["unittest reported 0 skips, but 1 could be read"], problems)

    def test_a_failed_module_still_counts_its_skips(self):
        stderr = output(("m.C.test_a", skip(PRIVATE)), ("m.C.test_b", "FAIL"),
                        summary="FAILED (failures=1, skipped=1)")
        self.assertEqual(({"private": 1, "platform": 0}, []), self.classify(stderr))

    def test_a_docstring_line_between_name_and_result_is_read(self):
        stderr = ("test_a (m.C.test_a)\nWhat the test checks. ... skipped 'private artifact not present: x'\n\n"
                  "Ran 1 test in 0.010s\n\nOK (skipped=1)\n")
        self.assertEqual(({"private": 1, "platform": 0}, []), self.classify(stderr))

    def test_mixed_skips_are_each_judged(self):
        stderr = output((WINDOWS_TEST, skip(WINDOWS_ONLY)), ("m.C.test_a", skip(PRIVATE)),
                        ("m.C.test_b", skip("needs the private released record")))
        accepted, problems = self.classify(stderr)
        self.assertEqual({"private": 1, "platform": 1}, accepted)
        self.assertEqual(["unexpected skip: m.C.test_b: needs the private released record"], problems)
