"""Measure what one demo visitor costs, using a throwaway database.

  python scripts/measure_demo.py [--runs 60]

The default limits in api/config.py rest on this. It never touches reviewbound_demo.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import os
import secrets
import statistics
import time

import psycopg
from psycopg import sql

import local_app

from api.config import DemoSettings
from api.services.demo_sessions import DemoSessionService
from pipeline.prepare_demo import setup_demo_database


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=60)
    runs = parser.parse_args().runs
    settings = local_app.local_settings()
    admin = local_app.local_dsn(settings, "postgres")
    name = f"reviewbound_test_measure_{os.getpid()}"
    local_app.create_database(admin, name)
    dsn = local_app.local_dsn(settings, name)

    def size() -> int:
        with psycopg.connect(dsn, autocommit=True) as connection:
            connection.execute("VACUUM FULL")
            return connection.execute("SELECT pg_database_size(current_database())").fetchone()[0]

    def timed(action) -> float:
        started = time.perf_counter()
        action()
        return time.perf_counter() - started

    try:
        setup_demo_database(dsn, expected_database=name)
        service = DemoSessionService(DemoSettings(
            url=dsn, expected_database=name, max_starts_per_minute=100_000,
            max_active_sessions=100_000, max_stored_runs=100_000))
        visitors = []

        def begin() -> None:
            visitors.append(service.start(None, secrets.token_urlsafe(32))[0])

        begin()
        empty = size()
        alone = [timed(begin) for _ in range(runs // 3)]
        started = time.perf_counter()
        with ThreadPoolExecutor(12) as pool:
            together = list(pool.map(lambda _: timed(begin), range(runs - runs // 3)))
        elapsed = time.perf_counter() - started
        stored = size() - empty
        reads = [timed(lambda: service.view(visitors[0])) for _ in range(20)]
        print(f"start, one at a time: median {statistics.median(alone):.2f}s, max {max(alone):.2f}s")
        print(f"start, 12 at once: median {statistics.median(together):.2f}s, "
              f"max {max(together):.2f}s, {len(together) / elapsed:.1f} per second")
        print(f"read a session: median {statistics.median(reads) * 1000:.0f} ms")
        print(f"storage: {stored / runs / 1024:.0f} KB per run after compaction")
        print(f"1,000 runs: about {stored / runs * 1000 / 1024 ** 2:.0f} MB")
    finally:
        with psycopg.connect(admin, autocommit=True) as connection:
            connection.execute(
                sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


if __name__ == "__main__":
    main()
