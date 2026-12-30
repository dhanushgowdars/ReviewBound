"""Run every backend test module in parallel, each with its own throwaway databases.

  python scripts/run_tests.py            Full local run. Any skipped test fails the run.
  python scripts/run_tests.py --public   Run without private files, as CI does. Only tests
                                         that name a missing private file may skip.

Uses the local application server from scripts/local_app.py, or the server in
REVIEWBOUND_CI_POSTGRES_URL. It never reads the caller's other REVIEWBOUND_ settings.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import os
import re
import subprocess
import sys
import time

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

import local_app

ROOT = local_app.ROOT
# The second reason is an older test that names its private folder by variable.
PRIVATE_SKIPS = ("private artifact not present: ", "set REVIEWBOUND_P3_T5_ARTIFACT_DIRECTORY")
# Same text as tests/platform_skips.py. tests/test_run_tests.py checks that they match.
WINDOWS_ONLY_SKIP = "platform not supported: needs Windows job objects"
# The only tests that may skip for their platform, by full test id, and only in a public run
# on a system that is not Windows. They need Windows job objects and tasklist. Approved in D1B.
AUTHORIZED_PLATFORM_SKIPS = {
    WINDOWS_ONLY_SKIP: frozenset(
        f"test_experiment_m4b.SupervisorTests.{name}" for name in (
            "test_memory_limit_ends_the_worker",
            "test_no_worker_survives_a_killed_supervisor",
            "test_the_worker_has_the_approved_packages_and_marks_itself_supervised",
            "test_time_limit_ends_the_worker_and_what_it_started",
        )
    ),
}
# One `unittest -v` result line: "name (module.Class.name) ... skipped 'reason'". A docstring,
# when a test has one, is printed on its own line between the two parts.
SKIP_LINE = re.compile(
    r"\((?P<test>[\w.]+)\)(?:\n[^\n]*)? \.\.\. skipped (?P<quote>['\"])(?P<reason>.*)(?P=quote)$",
    re.MULTILINE,
)
SKIP_TOTAL = re.compile(r"^(?:OK|FAILED) \((?:[^)]*\s)?skipped=(\d+)", re.MULTILINE)
DATABASE_VARIABLE = re.compile(r"REVIEWBOUND_(?:[A-Z0-9]+_)*TEST_DATABASE_URL")
EXPLANATION_FILES = ROOT / "artifacts/p2_t2_lightgbm_full"


def classify_skips(stderr: str, *, public: bool, os_name: str = os.name
                   ) -> tuple[dict[str, int], list[str]]:
    """Return the accepted skips by kind, and every problem. Any problem fails the module.

    A skip is accepted only when its reason and test id can both be read, and only in a public
    run: a private-file skip anywhere, or a listed platform skip on a system that is not Windows.
    If unittest reports more or fewer skips than could be read, that is a problem too, so output
    this function cannot parse never lets a skip through.
    """
    found = [(match["test"], match["reason"]) for match in SKIP_LINE.finditer(stderr)]
    totals = SKIP_TOTAL.findall(stderr)
    reported = int(totals[-1]) if totals else 0
    accepted = {"private": 0, "platform": 0}
    problems = []
    if reported != len(found):
        problems.append(f"unittest reported {reported} skips, but {len(found)} could be read")
    for test, reason in found:
        if public and reason.startswith(PRIVATE_SKIPS):
            accepted["private"] += 1
        elif public and os_name != "nt" and test in AUTHORIZED_PLATFORM_SKIPS.get(reason, ()):
            accepted["platform"] += 1
        else:
            problems.append(f"unexpected skip: {test}: {reason}")
    return accepted, problems


def run_module(module: str, base: str, public: bool) -> tuple[str, bool, int, str]:
    source = (ROOT / "tests" / f"{module}.py").read_text(encoding="utf-8")
    environment = {
        name: value for name, value in os.environ.items() if not name.startswith("REVIEWBOUND_")
    }
    environment["REVIEWBOUND_POLICY_LAB_RELEASE_PATH"] = str(local_app.RELEASE)
    if EXPLANATION_FILES.exists() and not public:
        environment["REVIEWBOUND_P3_T5_ARTIFACT_DIRECTORY"] = str(EXPLANATION_FILES)
    databases = []
    for variable in sorted(set(DATABASE_VARIABLE.findall(source))):
        name = f"reviewbound_test_{module}_{len(databases)}_{os.getpid()}"[:63]
        local_app.create_database(base, name)
        databases.append(name)
        environment[variable] = make_conninfo(base, dbname=name)
    try:
        result = subprocess.run(
            [sys.executable, "-B", "-m", "unittest", "discover", "-v", "-s", "tests",
             "-p", f"{module}.py"],
            cwd=ROOT, env=environment, capture_output=True, text=True, timeout=600,
        )
    finally:
        with psycopg.connect(base, autocommit=True) as connection:
            for name in databases:
                connection.execute(
                    sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name))
                )
    ran = re.search(r"^Ran (\d+) tests?", result.stderr, re.MULTILINE)
    accepted, problems = classify_skips(result.stderr, public=public)
    passed = result.returncode == 0 and ran is not None and not problems
    summary = (f"{ran.group(1) if ran else 0} tests, {sum(accepted.values())} skipped "
               f"({accepted['private']} private, {accepted['platform']} platform)")
    if not passed:
        summary += "\n" + "\n".join(problems) + "\n" + result.stderr
    return module, passed, int(ran.group(1)) if ran else 0, summary


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--public", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    arguments = parser.parse_args()
    base = os.environ.get("REVIEWBOUND_CI_POSTGRES_URL") or local_app.local_dsn(
        local_app.local_settings(), "postgres"
    )
    modules = sorted(path.stem for path in (ROOT / "tests").glob("test_*.py"))
    started = time.monotonic()
    with ThreadPoolExecutor(arguments.workers) as pool:
        results = list(pool.map(lambda name: run_module(name, base, arguments.public), modules))
    for module, passed, _, summary in results:
        print(f"{'PASS' if passed else 'FAIL'} {module}: {summary}")
    failed = [module for module, passed, _, _ in results if not passed]
    print(f"{sum(count for _, _, count, _ in results)} tests in {len(modules)} modules, "
          f"{len(failed)} modules failed, {time.monotonic() - started:.0f}s")
    raise SystemExit(bool(failed))


if __name__ == "__main__":
    main()
