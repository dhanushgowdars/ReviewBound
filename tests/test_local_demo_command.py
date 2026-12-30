"""The one-command demo setup (wp06): what it touches, and what it refuses."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from unittest import TestCase, mock

import psycopg
from psycopg.conninfo import conninfo_to_dict

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import local_app  # noqa: E402

SETTINGS = {
    "REVIEWBOUND_LOCAL_POSTGRES_PASSWORD": "local-only",
    "REVIEWBOUND_LOCAL_POSTGRES_PORT": "55441",
    "REVIEWBOUND_LOCAL_WEBHOOK_SECRET": "local-only-secret",
}
SERVER = "postgresql://ci_user:throwaway@127.0.0.1:5999/postgres"


class LocalDemoCommandTests(TestCase):
    def test_an_existing_server_replaces_docker_and_keeps_the_database_name(self):
        with mock.patch.dict(os.environ, {local_app.EXTERNAL_SERVER: SERVER}):
            parts = conninfo_to_dict(local_app.local_dsn(SETTINGS, local_app.DEMO_DATABASE))
        self.assertEqual((parts["host"], parts["port"], parts["user"], parts["dbname"]),
                         ("127.0.0.1", "5999", "ci_user", "reviewbound_demo"))

    def test_without_a_server_setting_the_docker_database_is_used(self):
        environment = {k: v for k, v in os.environ.items() if k != local_app.EXTERNAL_SERVER}
        with mock.patch.dict(os.environ, environment, clear=True):
            parts = conninfo_to_dict(local_app.local_dsn(SETTINGS, "postgres"))
        self.assertEqual((parts["port"], parts["user"]), ("55441", "reviewbound_local"))

    def test_an_existing_server_is_waited_for_and_docker_is_never_started(self):
        with mock.patch.dict(os.environ, {local_app.EXTERNAL_SERVER: SERVER}), \
                mock.patch.object(local_app.subprocess, "run") as run, \
                mock.patch.object(local_app.psycopg, "connect") as connect:
            local_app.start_database(SETTINGS)
        run.assert_not_called()
        connect.assert_called_once()

    def without_a_server_setting(self):
        environment = {k: v for k, v in os.environ.items() if k != local_app.EXTERNAL_SERVER}
        return mock.patch.dict(os.environ, environment, clear=True)

    def test_docker_that_is_installed_but_not_running_gives_a_plain_message(self):
        stopped = subprocess.CompletedProcess(args=[], returncode=1)
        with self.without_a_server_setting(), \
                mock.patch.object(local_app.shutil, "which", return_value="docker"), \
                mock.patch.object(local_app.subprocess, "run", return_value=stopped), \
                mock.patch.object(local_app.psycopg, "connect") as connect:
            with self.assertRaises(SystemExit) as refused:
                local_app.start_database(SETTINGS)
        connect.assert_not_called()
        self.assertIn("Docker Desktop", str(refused.exception))
        self.assertIn("run the same command again", str(refused.exception))
        self.assertNotIn(SETTINGS["REVIEWBOUND_LOCAL_POSTGRES_PASSWORD"], str(refused.exception))

    def test_a_database_made_by_another_copy_is_named_at_once(self):
        """The volume is shared by every copy on a computer; each new copy makes its own password."""
        started = subprocess.CompletedProcess(args=[], returncode=0)
        wrong = psycopg.OperationalError('FATAL:  password authentication failed for user "reviewbound_local"')
        with self.without_a_server_setting(), \
                mock.patch.object(local_app.shutil, "which", return_value="docker"), \
                mock.patch.object(local_app.subprocess, "run", return_value=started), \
                mock.patch.object(local_app.time, "sleep") as sleep, \
                mock.patch.object(local_app.psycopg, "connect", side_effect=wrong) as connect:
            with self.assertRaises(SystemExit) as refused:
                local_app.start_database(SETTINGS)
        connect.assert_called_once()
        sleep.assert_not_called()
        self.assertIn(".env.local", str(refused.exception))
        self.assertIn(local_app.EXTERNAL_SERVER, str(refused.exception))

    def test_the_demo_api_uses_only_the_demo_database_for_both_of_its_databases(self):
        with mock.patch.object(local_app, "database_exists", return_value=True):
            environment = local_app.child_environment(SETTINGS, local_app.DEMO_DATABASE, 8000)
        main = conninfo_to_dict(environment["REVIEWBOUND_DATABASE_URL"])["dbname"]
        demo = conninfo_to_dict(environment["REVIEWBOUND_DEMO_DATABASE_URL"])["dbname"]
        self.assertEqual((main, demo), ("reviewbound_demo", "reviewbound_demo"))
        self.assertEqual(environment["REVIEWBOUND_DEMO_COOKIE_SECURE"], "false")

    def test_inherited_reviewbound_values_never_reach_the_local_app(self):
        with mock.patch.dict(os.environ, {"REVIEWBOUND_RAZORPAY_KEY_SECRET": "real-looking"}), \
                mock.patch.object(local_app, "database_exists", return_value=True):
            environment = local_app.child_environment(SETTINGS, local_app.DEMO_DATABASE, 8000)
        self.assertNotIn("REVIEWBOUND_RAZORPAY_KEY_SECRET", environment)

    def test_only_the_per_address_start_limits_pass_through(self):
        limits = {"REVIEWBOUND_DEMO_MAX_STARTS_PER_ADDRESS_PER_MINUTE": "60",
                  "REVIEWBOUND_DEMO_MAX_STARTS_PER_ADDRESS_PER_HOUR": "200",
                  "REVIEWBOUND_DEMO_MAX_ACTIVE_SESSIONS": "999999"}
        with mock.patch.dict(os.environ, limits), \
                mock.patch.object(local_app, "database_exists", return_value=True):
            environment = local_app.child_environment(SETTINGS, local_app.DEMO_DATABASE, 8000)
        self.assertEqual(environment["REVIEWBOUND_DEMO_MAX_STARTS_PER_ADDRESS_PER_MINUTE"], "60")
        self.assertEqual(environment["REVIEWBOUND_DEMO_MAX_STARTS_PER_ADDRESS_PER_HOUR"], "200")
        self.assertNotIn("REVIEWBOUND_DEMO_MAX_ACTIVE_SESSIONS", environment)

    def test_installed_website_packages_are_not_installed_again(self):
        with mock.patch.object(local_app.subprocess, "run") as run:
            with mock.patch.object(Path, "exists", return_value=True):
                local_app.ensure_web_packages()
        run.assert_not_called()

    def test_demo_runs_setup_without_replace_so_a_second_run_changes_nothing(self):
        calls = []
        with mock.patch.object(local_app, "start_database", lambda s: calls.append("database")), \
                mock.patch.object(local_app, "setup_demo", lambda s, replace: calls.append(("demo", replace))), \
                mock.patch.object(local_app, "ensure_web_packages", lambda: calls.append("web")), \
                mock.patch.object(local_app, "start", side_effect=SystemExit("stop here")):
            with self.assertRaises(SystemExit):
                local_app.demo(SETTINGS, 8000, 4173)
        self.assertEqual(calls, ["database", ("demo", False), "web"])

    def test_run_still_refuses_the_demo_database_and_names_the_demo_command(self):
        with self.assertRaises(SystemExit) as refused:
            local_app.run(SETTINGS, local_app.DEMO_DATABASE, 8000, 4173)
        self.assertIn("local_app.py demo", str(refused.exception))

    def test_the_command_is_listed_in_the_help(self):
        result = subprocess.run([sys.executable, str(ROOT / "scripts/local_app.py"), "--help"],
                                capture_output=True, text=True, check=True, cwd=ROOT,
                                env={**os.environ, local_app.EXTERNAL_SERVER: SERVER})
        self.assertIn("demo", result.stdout)
