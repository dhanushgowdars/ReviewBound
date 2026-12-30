"""Set up and run ReviewBound locally.

  python scripts/local_app.py demo               One command from a clean copy: database, demo data,
                                                 API and website, then print the address to open.
  python scripts/local_app.py setup              Start PostgreSQL and create the database.
  python scripts/local_app.py import-historical  Copy preserved replays (needs the private local data).
  python scripts/local_app.py setup-demo         Create the synthetic demo in its own database.
  python scripts/local_app.py run                Start the API and website together.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import time
from urllib.request import urlopen

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from api.db import apply_migrations  # noqa: E402
from pipeline.prepare_demo import (  # noqa: E402
    DEMO_DATABASE, check_demo_target, setup_demo_database,
)

ENV_FILE = ROOT / ".env.local"
# Set to an admin connection string to use a PostgreSQL that is already running, such as CI's
# service, instead of starting the Docker one. Only its host, port, user and password are used.
EXTERNAL_SERVER = "REVIEWBOUND_LOCAL_POSTGRES_URL"
# The only inherited ReviewBound values passed on: per-address start limits, so a browser test
# on one machine can start more than six demos a minute. They hold no secret.
PASSED_DEMO_LIMITS = (
    "REVIEWBOUND_DEMO_MAX_STARTS_PER_ADDRESS_PER_MINUTE",
    "REVIEWBOUND_DEMO_MAX_STARTS_PER_ADDRESS_PER_HOUR",
)
RELEASE = ROOT / "artifacts/p4_t6_policy_lab/release.json"
# The API answers here once it is serving, in every configuration.
READY_PATH = "/evaluations/research-evidence"
APP_DATABASE = "reviewbound_app"
ACCEPTANCE_DATABASE = "reviewbound_acceptance"
SOURCE_CONTAINER = "reviewbound-p3-postgres"

ACTIVE_REPLAY = "936e3e35-601d-5599-ad4d-a941108f12f8"
COMPLETED_REPLAY = "1c928ba1-8e4f-549f-a6f6-95882cc4cee9"
# Target database -> (preserved source database, replay). Sources are only ever read.
HISTORICAL_COPIES = {
    # Active run with 3 decisions already saved, plus a completed run.
    APP_DATABASE: (
        ("reviewbound_p3_t7_acceptance_final", ACTIVE_REPLAY),
        ("reviewbound_p3_t9_smoke_gate", COMPLETED_REPLAY),
    ),
    # The same active run before any decision. Browser tests change this copy.
    ACCEPTANCE_DATABASE: (("reviewbound_p3_t6_fix_acceptance", ACTIVE_REPLAY),),
}
# Parents before children.
REPLAY_TABLES = (
    "replay_runs", "replay_transactions", "score_records", "policy_versions",
    "case_recommendations", "restricted_transaction_outcomes", "analyst_decisions",
    "outcome_reveals", "audit_events", "idempotency_requests", "model_explanations",
)


def local_settings() -> dict[str, str]:
    """Read .env.local, creating it with random local-only secrets when absent."""
    if not ENV_FILE.exists():
        ENV_FILE.write_text(
            "# Local-only values created by scripts/local_app.py. Never commit this file.\n"
            f"REVIEWBOUND_LOCAL_POSTGRES_PASSWORD={secrets.token_hex(24)}\n"
            "REVIEWBOUND_LOCAL_POSTGRES_PORT=55441\n"
            f"REVIEWBOUND_LOCAL_WEBHOOK_SECRET={secrets.token_hex(24)}\n",
            encoding="utf-8",
        )
    pairs = (line.split("=", 1) for line in ENV_FILE.read_text(encoding="utf-8").splitlines()
             if "=" in line and not line.startswith("#"))
    return {name.strip(): value.strip() for name, value in pairs}


def local_dsn(settings: dict[str, str], database: str) -> str:
    external = os.environ.get(EXTERNAL_SERVER)
    if external:
        return make_conninfo(external, dbname=database, connect_timeout=5)
    return make_conninfo(
        host="127.0.0.1", port=settings["REVIEWBOUND_LOCAL_POSTGRES_PORT"],
        user="reviewbound_local", password=settings["REVIEWBOUND_LOCAL_POSTGRES_PASSWORD"],
        dbname=database, connect_timeout=5,
    )


def database_exists(admin_dsn: str, name: str) -> bool:
    with psycopg.connect(admin_dsn) as connection:
        return connection.execute(
            "SELECT 1 FROM pg_database WHERE datname=%s", (name,)
        ).fetchone() is not None


def create_database(admin_dsn: str, name: str) -> None:
    with psycopg.connect(admin_dsn, autocommit=True) as connection:
        connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))


def start_database(settings: dict[str, str]) -> None:
    """Start the local PostgreSQL container, or wait for the server named in EXTERNAL_SERVER."""
    if not os.environ.get(EXTERNAL_SERVER):
        if not shutil.which("docker"):
            raise SystemExit("Docker is needed to start the local database. Install Docker Desktop "
                             f"or set {EXTERNAL_SERVER} to a PostgreSQL you already run.")
        started = subprocess.run(
            ["docker", "compose", "-f", str(ROOT / "compose.local.yml"), "up", "-d", "--wait"],
            env={**os.environ, **settings},
        )
        if started.returncode:
            raise SystemExit("\nDocker could not start the local database; its own message is above. "
                             "Open Docker Desktop, wait until it says it is running, then run the "
                             "same command again.")
    deadline = time.monotonic() + 60
    while True:
        try:
            with psycopg.connect(local_dsn(settings, "postgres")):
                return
        except psycopg.OperationalError as error:
            if "password authentication failed" in str(error):
                # Waiting cannot help. Every copy on a computer shares one Docker volume, but each
                # new copy writes its own .env.local. Nothing is deleted here to work around that.
                raise SystemExit(
                    "The local database refused this copy's password. It was probably created by "
                    "another copy of ReviewBound on this computer. Copy that copy's .env.local into "
                    f"this folder, or set {EXTERNAL_SERVER} to another PostgreSQL.") from None
            if time.monotonic() > deadline:
                raise SystemExit("PostgreSQL did not answer within 60 seconds.") from None
            time.sleep(1)


def setup(settings: dict[str, str]) -> None:
    start_database(settings)
    admin = local_dsn(settings, "postgres")
    if not database_exists(admin, APP_DATABASE):
        create_database(admin, APP_DATABASE)
    for result in apply_migrations(local_dsn(settings, APP_DATABASE)):
        print(f"migration {result.version} {result.status}")


def setup_demo(settings: dict[str, str], replace: bool) -> None:
    """Fill the demo database, and touch no other. Needs no private file."""
    admin, target = local_dsn(settings, "postgres"), local_dsn(settings, DEMO_DATABASE)
    if replace and database_exists(admin, DEMO_DATABASE):
        check_demo_target(target)
        with psycopg.connect(admin, autocommit=True) as connection:
            connection.execute(
                sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(DEMO_DATABASE))
            )
    if not database_exists(admin, DEMO_DATABASE):
        create_database(admin, DEMO_DATABASE)
    saved = setup_demo_database(target)
    print(f"{DEMO_DATABASE}: synthetic replay {saved.replay_id} "
          f"{'already present' if saved.existing else 'created'}")


def preserved_dsn(database: str) -> str:
    """Connect to the preserved container with a server-enforced read-only session."""
    output = subprocess.run(
        ["docker", "exec", SOURCE_CONTAINER, "env"],
        check=True, capture_output=True, text=True,
    ).stdout
    values = dict(line.split("=", 1) for line in output.splitlines() if "=" in line)
    port = subprocess.run(
        ["docker", "port", SOURCE_CONTAINER, "5432/tcp"],
        check=True, capture_output=True, text=True,
    ).stdout.strip().rsplit(":", 1)[1]
    return make_conninfo(
        host="127.0.0.1", port=port, user=values["POSTGRES_USER"],
        password=values["POSTGRES_PASSWORD"], dbname=database,
        options="-c default_transaction_read_only=on",
    )


def table_digest(connection, table: str, replay_id: str) -> tuple[int, str]:
    return connection.execute(
        sql.SQL(
            "SELECT count(*), coalesce(md5(string_agg(md5(t::text), '' ORDER BY md5(t::text))), '')"
            " FROM {} AS t WHERE replay_id=%s"
        ).format(sql.Identifier(table)), (replay_id,),
    ).fetchone()


def copy_replay(source_dsn: str, target_dsn: str, replay_id: str) -> None:
    """Copy one stored replay unchanged, then prove every table matches its source."""
    with psycopg.connect(source_dsn) as source, psycopg.connect(target_dsn) as target:
        source.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
        # Restoring saved history: insert triggers describe new runs, not copies.
        target.execute("SET LOCAL session_replication_role = replica")
        for table in REPLAY_TABLES:
            name = sql.Identifier(table)
            read = sql.SQL(
                "COPY (SELECT * FROM {} WHERE replay_id={}) TO STDOUT (FORMAT BINARY)"
            ).format(name, sql.Literal(replay_id))
            write = sql.SQL("COPY {} FROM STDIN (FORMAT BINARY)").format(name)
            with source.cursor().copy(read) as reader, target.cursor().copy(write) as writer:
                for block in reader:
                    writer.write(block)
        for table in REPLAY_TABLES:
            expected = table_digest(source, table, replay_id)
            if table_digest(target, table, replay_id) != expected:
                raise RuntimeError(f"copied {table} does not match its source")
            print(f"  {table}: {expected[0]} rows match")
        target.execute(
            "SELECT setval(pg_get_serial_sequence('audit_events','audit_event_id'),"
            " (SELECT max(audit_event_id) FROM audit_events))"
        )


def import_historical(settings: dict[str, str], databases: list[str], replace: bool) -> None:
    admin = local_dsn(settings, "postgres")
    for database in databases:
        copies = HISTORICAL_COPIES[database]
        target = local_dsn(settings, database)
        if database_exists(admin, database):
            with psycopg.connect(target) as connection:
                has_table = connection.execute(
                    "SELECT to_regclass('replay_runs') IS NOT NULL"
                ).fetchone()[0]
                has_rows = has_table and connection.execute(
                    "SELECT EXISTS (SELECT 1 FROM replay_runs)"
                ).fetchone()[0]
            if has_rows and not replace:
                print(f"{database} already has replays. Use --replace to rebuild it.")
                continue
            with psycopg.connect(admin, autocommit=True) as connection:
                connection.execute(
                    sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(database))
                )
        create_database(admin, database)
        apply_migrations(target)
        for source_database, replay_id in copies:
            print(f"{source_database} -> {database}: replay {replay_id}")
            copy_replay(preserved_dsn(source_database), target, replay_id)


def ensure_web_packages() -> None:
    """Install the website's locked packages once. Later runs find them and do nothing."""
    if (ROOT / "web/node_modules/vite/bin/vite.js").exists():
        return
    npm = shutil.which("npm")
    if not npm:
        raise SystemExit("Node.js 24 with npm is needed for the website.")
    subprocess.run([npm, "ci", "--prefix", str(ROOT / "web")], check=True)


def child_environment(settings: dict[str, str], database: str, api_port: int) -> dict[str, str]:
    """Drop inherited ReviewBound values so real provider keys never reach the local app."""
    environment = {
        name: value for name, value in os.environ.items() if not name.startswith("REVIEWBOUND_")
    }
    environment.update({
        "REVIEWBOUND_DATABASE_URL": local_dsn(settings, database),
        "REVIEWBOUND_POLICY_LAB_RELEASE_PATH": str(RELEASE),
        "REVIEWBOUND_TEST_MODE_EVIDENCE_SOURCE": "local_fixture",
        "REVIEWBOUND_TEST_MODE_ENVIRONMENT": "test",
        "REVIEWBOUND_TEST_MODE_ACCOUNT_FINGERPRINT": "0" * 64,
        "REVIEWBOUND_RAZORPAY_WEBHOOK_SECRET": settings["REVIEWBOUND_LOCAL_WEBHOOK_SECRET"],
        "REVIEWBOUND_API_TARGET": f"http://127.0.0.1:{api_port}",
    })
    if database_exists(local_dsn(settings, "postgres"), DEMO_DATABASE):
        environment.update({
            "REVIEWBOUND_DEMO_DATABASE_URL": local_dsn(settings, DEMO_DATABASE),
            "REVIEWBOUND_DEMO_COOKIE_SECURE": "false",  # Local HTTP. The API refuses other hosts.
        })
        environment.update({name: os.environ[name] for name in PASSED_DEMO_LIMITS if name in os.environ})
    return environment


def wait_for(url: str, process: subprocess.Popen, seconds: int = 45) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise SystemExit(f"{url} did not start. Is its port already in use?")
        try:
            with urlopen(url, timeout=2):
                return
        except OSError:
            time.sleep(0.3)
    raise SystemExit(f"{url} did not answer within {seconds} seconds")


def stop(processes: list[subprocess.Popen]) -> None:
    for process in processes:
        if process.poll() is None:
            process.terminate()
    for process in processes:
        process.wait(timeout=15)


def start(settings: dict[str, str], database: str, api_port: int,
          web_port: int) -> list[subprocess.Popen]:
    """Start one API and one website process, returning once both answer."""
    ensure_web_packages()
    node, vite = shutil.which("node"), ROOT / "web/node_modules/vite/bin/vite.js"
    if not node or not vite.exists():
        raise SystemExit("Website packages are missing. Run: npm ci --prefix web")
    environment = child_environment(settings, database, api_port)
    processes: list[subprocess.Popen] = []
    try:
        processes.append(subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "api.main:app", "--host", "127.0.0.1",
             "--port", str(api_port), "--no-access-log"], cwd=ROOT, env=environment,
        ))
        # A committed-file answer: served by the lab and by the synthetic demo, which answers
        # no documentation route (TB-11), and reads no database.
        wait_for(f"http://127.0.0.1:{api_port}{READY_PATH}", processes[-1])
        processes.append(subprocess.Popen(
            # Vite allows one server per folder by default. Browser tests need a second.
            [node, str(vite), "--port", str(web_port), "--strictPort", "--bypass-lock"],
            cwd=ROOT / "web", env=environment,
        ))
        wait_for(f"http://127.0.0.1:{web_port}/", processes[-1])
    except BaseException:
        stop(processes)
        raise
    return processes


def wait_while_running(processes: list[subprocess.Popen]) -> None:
    print("Press Ctrl+C to stop.", flush=True)
    try:
        while all(process.poll() is None for process in processes):
            time.sleep(0.5)
        raise SystemExit("A ReviewBound process stopped unexpectedly.")
    except KeyboardInterrupt:
        print("Stopping.")
    finally:
        stop(processes)


def demo(settings: dict[str, str], api_port: int, web_port: int) -> None:
    """From a clean copy: database, demo data, API and website. Safe to repeat.

    Both of the API's databases point at reviewbound_demo, so no other database is created or
    changed. Historical routes then answer 404, by design (see docs/DEMO_API.md).
    """
    start_database(settings)
    setup_demo(settings, replace=False)
    ensure_web_packages()
    processes = start(settings, DEMO_DATABASE, api_port, web_port)
    try:
        address = f"http://127.0.0.1:{web_port}"
        with urlopen(f"{address}/api/demo/session", timeout=10) as answer:
            status = json.load(answer)["status"]
        print(f"\nReviewBound demo is ready: {address}\n"
              f"Open it and press Start reviewing. Database: {DEMO_DATABASE} only "
              f"(demo session check: {status}).", flush=True)
    except BaseException:
        stop(processes)
        raise
    wait_while_running(processes)


def run(settings: dict[str, str], database: str, api_port: int, web_port: int) -> None:
    if database == DEMO_DATABASE:
        # Historical screens on the demo database would show nothing. The demo has its own command.
        raise SystemExit("run opens historical databases. For the synthetic demo, use: "
                         "python scripts/local_app.py demo")
    processes = start(settings, database, api_port, web_port)
    try:
        with psycopg.connect(local_dsn(settings, database)) as connection:
            replays = connection.execute(
                "SELECT replay_state, replay_id FROM replay_runs ORDER BY replay_state, replay_id"
            ).fetchall()
        print(f"\nReviewBound: http://127.0.0.1:{web_port}\nDatabase: {database}")
        for state, replay_id in replays:
            print(f"  {state} replay: {replay_id}")
        if not replays:
            print("  No replays in this database yet.")
        if not database_exists(local_dsn(settings, "postgres"), DEMO_DATABASE):
            print("  The synthetic demo is off. Create it with: setup-demo")
        if not RELEASE.exists():
            print("  Policy Lab is unavailable: its private results file is not present.")
    except BaseException:
        stop(processes)
        raise
    wait_while_running(processes)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    demo_runner = commands.add_parser("demo", help="database, demo data, API and website in one step")
    demo_runner.add_argument("--api-port", type=int, default=8000)
    demo_runner.add_argument("--web-port", type=int, default=4173)
    commands.add_parser("setup")
    demo_setup = commands.add_parser("setup-demo")
    demo_setup.add_argument("--replace", action="store_true",
                      help="rebuild the demo database, discarding decisions saved in it")
    importer = commands.add_parser("import-historical")
    importer.add_argument("--replace", action="store_true",
                          help="rebuild the local copies, discarding decisions saved in them")
    importer.add_argument("--database", choices=sorted(HISTORICAL_COPIES),
                          help="rebuild only this copy (default: both)")
    runner = commands.add_parser("run")
    runner.add_argument("--database", default=APP_DATABASE)
    runner.add_argument("--api-port", type=int, default=8000)
    runner.add_argument("--web-port", type=int, default=4173)
    arguments = parser.parse_args()
    settings = local_settings()
    if arguments.command == "demo":
        demo(settings, arguments.api_port, arguments.web_port)
    elif arguments.command == "setup":
        setup(settings)
    elif arguments.command == "setup-demo":
        setup_demo(settings, arguments.replace)
    elif arguments.command == "import-historical":
        databases = [arguments.database] if arguments.database else list(HISTORICAL_COPIES)
        import_historical(settings, databases, arguments.replace)
    else:
        run(settings, arguments.database, arguments.api_port, arguments.web_port)


if __name__ == "__main__":
    main()
