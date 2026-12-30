"""Check every released case of a replay against its saved records (step 3 of D-028).

    python scripts/investigation_check.py                      the local app database, every replay
    python scripts/investigation_check.py --database reviewbound_acceptance
    python scripts/investigation_check.py --replay <replay id>

For each released case it builds the investigation answer the API gives and runs its twelve
checks (core/investigation.py): the facts shown as missing, the saved missing_fields, the saved
values and the missing count agree; the explanation is of the one version its source saves, is
the only version saved for the case, and belongs to the case; its digest and parts add up; its top
reasons are its strongest saved parts, in order; the shown score equals its total; the facts equal
its inputs; every other input it carries agrees with this case's own saved records (for A0, the
card1 and proxy history against this run's earlier payments and the saved history of the run's
other cases with the same card; for the demo, every part of the points formula worked out again); and its missing parts agree with the facts shown as missing. Prints counts and
case IDs, never a fact, a score or an outcome.

A replay passes only with complete coverage: every released case of the replay, counted on its own
from the saved records, was checked exactly once; every one of the twelve checks ran for it, once
each, and passed; for A0 (its feature version) all four history values of its input contract were
compared; and for the demo, every part of the points formula was worked out again from the run, not
only the payment's own parts. A replay with no released case is INCOMPLETE, not a pass, and so is a replay not played to its end, unless --released-only is given.

A database named with --database always wins. Without one, REVIEWBOUND_DATABASE_URL is used when it is
set, else reviewbound_app. The first line names the database that answered, and every connection is
read-only on the server.
Exit 0 when every selected replay passes with complete coverage, 1 otherwise. CI runs the same
checks on invented runs; this is for the real A0 replays on the owner's computer.
"""

from __future__ import annotations

import argparse
from collections import Counter
import os
from pathlib import Path
import sys
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import psycopg  # noqa: E402
from psycopg.conninfo import conninfo_to_dict, make_conninfo  # noqa: E402

from api.db import connect  # noqa: E402
from api.services.case_queries import CaseQueryService  # noqa: E402
from api.services.investigation import InvestigationService  # noqa: E402
from core.investigation import REQUIRED_CHECKS  # noqa: E402

PAGE = 200
DEFAULT_DATABASE = "reviewbound_app"
READ_ONLY = "-c default_transaction_read_only=on"


def target_dsn(database: str | None) -> str:
    """Where to look: the named local database, else the environment's, else the local app database."""
    dsn = None if database else os.environ.get("REVIEWBOUND_DATABASE_URL")
    if not dsn:
        import local_app
        dsn = local_app.local_dsn(local_app.local_settings(), database or DEFAULT_DATABASE)
    options = f"{conninfo_to_dict(dsn).get('options') or ''} {READ_ONLY}".strip()
    return make_conninfo(dsn, options=options)


def opened_database(dsn: str) -> str:
    """The name the server itself gives for the database that was opened."""
    with connect(dsn) as connection:
        return connection.execute("SELECT current_database()").fetchone()[0]


def released_cases(service: InvestigationService, replay_id: UUID) -> set[UUID]:
    """Every released case of the replay, read on its own: each recommendation whose day has been
    played to its last payment, as the case list releases them."""
    with connect(service.cases.dsn) as connection:
        connection.execute("SET TRANSACTION READ ONLY")
        rows = connection.execute("""
            SELECT cr.recommendation_id
              FROM case_recommendations cr
              JOIN replay_transactions rt
                ON rt.replay_id = cr.replay_id AND rt.transaction_id = cr.transaction_id
              JOIN replay_runs rr ON rr.replay_id = cr.replay_id
             WHERE cr.replay_id = %s
               AND (SELECT max(day_events.event_ordinal) FROM replay_transactions day_events
                     WHERE day_events.replay_id = cr.replay_id
                       AND day_events.relative_day = rt.relative_day) <= rr.playback_cursor
        """, (replay_id,)).fetchall()
    return {row[0] for row in rows}


def saved_case_count(service: InvestigationService, replay_id: UUID) -> int:
    """Every saved recommendation of the replay, released or not."""
    with connect(service.cases.dsn) as connection:
        connection.execute("SET TRANSACTION READ ONLY")
        return connection.execute("SELECT count(*) FROM case_recommendations WHERE replay_id = %s",
                                  (replay_id,)).fetchone()[0]


def _note(failures: Counter, examples: list[str], case_id, name: str, detail: str) -> None:
    failures[name] += 1
    if len(examples) < 10:
        examples.append(f"{case_id}: {name} ({detail})")


def check_replay(service: InvestigationService, replay_id: UUID) -> tuple[int, int, Counter, list[str]]:
    """(cases checked, cases passing with complete coverage, failures by name, up to ten examples).

    A case passes only when every required check ran once, in order, and passed, and nothing the
    checks must cover was left out. A released case never checked, or one checked twice, is a
    failure of the replay."""
    released = released_cases(service, replay_id)
    checked, passing, failures, examples, offset, seen = 0, 0, Counter(), [], 0, set()
    while True:
        page = service.cases.list_cases(replay_id, PAGE, offset)
        for case in page.items:
            case_id = case["recommendation_id"]
            if case_id in seen:
                _note(failures, examples, case_id, "case_checked_twice", "listed more than once")
                continue
            seen.add(case_id)
            answer, coverage = service.investigation_with_coverage(replay_id, case_id)
            checked += 1
            ok = bool(answer["consistent"])
            for item in answer["checks"]:
                if not item["passed"]:
                    ok = False
                    _note(failures, examples, case_id, item["check"], item["detail"])
            problems = list(coverage["problems"])
            ran = [item["check"] for item in answer["checks"]]
            if ran != list(REQUIRED_CHECKS) and not any(
                    problem.startswith("required_check_not_run:") for problem in problems):
                problems.append("required_check_not_run: " + ", ".join(
                    name for name in REQUIRED_CHECKS if name not in ran))
            for problem in problems:
                ok = False
                name, _, detail = problem.partition(": ")
                _note(failures, examples, case_id, name, detail)
            passing += ok
        offset += PAGE
        if offset >= page.total or not page.items:
            break
    for case_id in sorted(released - seen, key=str):
        _note(failures, examples, case_id, "released_case_not_checked", "never checked")
    for case_id in sorted(seen - released, key=str):
        _note(failures, examples, case_id, "checked_case_not_released", "not a released case")
    return checked, passing, failures, examples


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--database", help="local database name; wins over REVIEWBOUND_DATABASE_URL "
                                           f"(default without either: {DEFAULT_DATABASE})")
    parser.add_argument("--replay", type=UUID, help="check only this replay")
    parser.add_argument("--released-only", action="store_true",
                        help="accept a replay that is not played to its end: check only its released cases")
    words = parser.parse_args(argv)
    dsn = target_dsn(words.database)
    target = conninfo_to_dict(dsn)
    wanted, place = target.get("dbname"), f"{target.get('host')}:{target.get('port', '5432')}"
    try:
        opened = opened_database(dsn)
    except psycopg.OperationalError:
        print(f"REFUSED could not open database {wanted} on {place}")
        return 1
    if opened != wanted:
        print(f"REFUSED asked for database {wanted} on {place}, but {opened} answered")
        return 1
    print(f"Database: {opened} on {place}, read-only")
    service = InvestigationService(CaseQueryService(dsn))
    with connect(dsn) as connection:
        connection.execute("SET TRANSACTION READ ONLY")
        replays = [row[0] for row in connection.execute(
            "SELECT replay_id FROM replay_runs WHERE intake_sealed ORDER BY replay_id").fetchall()]
    if words.replay:
        replays = [replay for replay in replays if replay == words.replay]
    if not replays:
        print("No sealed replay to check.")
        return 1
    status, total = 0, 0
    for replay_id in replays:
        checked, passing, failures, examples = check_replay(service, replay_id)
        total += checked
        if not checked and not failures:
            print(f"INCOMPLETE replay {replay_id}: no released case to check")
            status = 1
            continue
        saved = saved_case_count(service, replay_id)
        verdict = "PASS" if passing == checked and not failures else "FAIL"
        partial = verdict == "PASS" and checked < saved and not words.released_only
        if partial:
            verdict = "INCOMPLETE"
        unreleased = f", {saved - checked} saved cases not released yet" if checked < saved else ""
        print(f"{verdict} replay {replay_id}: {checked} released cases checked, "
              f"{passing} with every check passing{unreleased}")
        if partial:
            print("  the replay is not played to its end; play it to the end, or pass --released-only "
                  "to accept only its released cases")
            status = 1
        for name, count in sorted(failures.items()):
            print(f"  {name}: {count} cases")
        for line in examples:
            print(f"  {line}")
        if verdict == "FAIL":
            status = 1
    if not total:
        print("No released case was found to check.")
        return 1
    return status


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
