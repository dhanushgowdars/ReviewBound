"""Run the real-data browser tests on the disposable copy, restarting the app between them.

  python scripts/browser_acceptance.py

Rebuilds only the reviewbound_acceptance database. Needs the private local replay data.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from urllib.request import urlopen

import local_app

API_PORT, WEB_PORT = 8001, 4174
STAGES = (
    ("decision_reveal", "restart recovery"),
    ("decision_reveal", "fresh application processes"),
    ("missed_cases", "active review stays"),
    ("missed_cases", "fresh application processes"),
)


def port_answers(port: int) -> bool:
    try:
        with urlopen(f"http://127.0.0.1:{port}/", timeout=1):
            return True
    except OSError as error:
        return hasattr(error, "code")  # An HTTP error still means something is listening.


def main() -> None:
    if port_answers(API_PORT) or port_answers(WEB_PORT):
        raise SystemExit(f"Ports {API_PORT} and {WEB_PORT} must be free.")
    settings = local_app.local_settings()
    database = local_app.ACCEPTANCE_DATABASE
    local_app.import_historical(settings, [database], replace=True)
    dsn = local_app.local_dsn(settings, database)
    parts = dict(item.split("=", 1) for item in dsn.split())
    url = "postgresql://{user}:{password}@{host}:{port}/{dbname}".format(**parts)
    environment = {
        **os.environ, "REVIEWBOUND_WEB_URL": f"http://127.0.0.1:{WEB_PORT}",
        "REVIEWBOUND_P3_T7_DATABASE_URL": url, "REVIEWBOUND_P3_T8_DATABASE_URL": url,
        "REVIEWBOUND_P3_T7_REPLAY_ID": local_app.ACTIVE_REPLAY,
        "REVIEWBOUND_P3_T8_REPLAY_ID": local_app.ACTIVE_REPLAY,
        "REVIEWBOUND_BROWSER_PROVENANCE_MODE": "historical",
    }
    node = shutil.which("node")
    playwright = local_app.ROOT / "web/node_modules/@playwright/test/cli.js"
    for spec, title in STAGES:
        processes = local_app.start(settings, database, API_PORT, WEB_PORT)
        print(f"== {spec}: {title} (processes {[p.pid for p in processes]})", flush=True)
        try:
            # Completion advances about 3,100 events one at a time, hence the long limit.
            subprocess.run(
                [node, str(playwright), "test", spec, "-g", title, "--timeout=300000",
                 "--output=node_modules/.cache/browser-acceptance"],
                cwd=local_app.ROOT / "web", env=environment, check=True,
            )
        finally:
            local_app.stop(processes)
        if port_answers(API_PORT) or port_answers(WEB_PORT):
            raise SystemExit("The app was still running after it was stopped.")
    print("All browser acceptance stages passed.")


if __name__ == "__main__":
    main()
