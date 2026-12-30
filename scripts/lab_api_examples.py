"""One example answer for every lab route, from invented data only (step 2 of D-028).

    python scripts/lab_api_examples.py --write

Needs REVIEWBOUND_DATABASE_URL and REVIEWBOUND_DEMO_DATABASE_URL, both to scratch databases: it empties
them. It refuses the application's own databases. The examples go to docs/api/lab-examples.json, and
tests/test_api_contracts.py checks that every lab route has a typed answer and an example, and that the
API still gives that shape. The historical routes are shown with an invented run: no dataset row, trained
model or measured result is in the file. The Policy Lab figures are invented too.
"""

from __future__ import annotations

import argparse
import asyncio
from decimal import Decimal
import json
import math
import os
from pathlib import Path
import re
import sys
from unittest.mock import patch

from psycopg.conninfo import conninfo_to_dict

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts"), str(ROOT / "tests")]

import local_app  # noqa: E402
import tempfile  # noqa: E402
import api.services.research_evidence as research_evidence_service  # noqa: E402
from test_research_evidence import invented_results  # noqa: E402
from api.config import DemoSettings  # noqa: E402
from api.db import apply_migrations, connect  # noqa: E402
from api.main import create_app  # noqa: E402
from api.repositories.explanations import ExplanationRecord, ExplanationRepository  # noqa: E402
from api.repositories.replay import persist_snapshot  # noqa: E402
from api.services.policy_lab import PolicyLabService  # noqa: E402
from core.explanations import explain_native_contributions  # noqa: E402
from core.review_policy import allocate_daily  # noqa: E402
from merchant_api_examples import normalize, shape  # noqa: E402,F401  (shape is used by the test)
from pipeline.build_policy_lab import CAPACITIES, RANKERS, RELEASE_ID  # noqa: E402
from pipeline.prepare_demo import DEMO_DATABASE, setup_demo_database  # noqa: E402
from pipeline.prepare_replay import Provenance, ReplayDeclaration, ReplayEvent  # noqa: E402

OUTPUT = ROOT / "docs/api/lab-examples.json"
PREFIXES = ("/replays", "/cases", "/policies", "/evaluations", "/demo")
ORIGIN, HOST = "http://127.0.0.1:4173", "127.0.0.1:4173"
OWN_DATABASES = {DEMO_DATABASE, *local_app.HISTORICAL_COPIES}


def lab_routes(app) -> set[tuple[str, str]]:
    return {(method.upper(), path) for path, methods in app.openapi()["paths"].items()
            if path.startswith(PREFIXES) for method in methods}


class Client:
    """One browser: keeps its cookie, and sends what a browser sends."""

    def __init__(self, app):
        self.app, self.cookie, self.steps = app, None, []

    def __call__(self, name: str | None, method: str, path: str, body=None, **headers):
        """Send one request. A named one is kept as an example."""
        raw = b"" if body is None else json.dumps(body).encode()
        sent = {"host": HOST, "origin": ORIGIN, "content-type": "application/json", "content-length": str(len(raw)),
                **{key.replace("_", "-"): value for key, value in headers.items()}}
        if self.cookie:
            sent["cookie"] = self.cookie
        route, _, query = path.partition("?")
        messages = []

        async def receive():
            return {"type": "http.request", "body": raw, "more_body": False}

        async def send(message):
            messages.append(message)

        asyncio.run(self.app({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": method, "scheme": "http",
            "path": route, "raw_path": route.encode(), "query_string": query.encode(), "root_path": "",
            "headers": [(key.encode(), value.encode()) for key, value in sent.items()],
            "client": ("127.0.0.1", 1), "server": ("127.0.0.1", 80)}, receive, send))
        start = next(message for message in messages if message["type"] == "http.response.start")
        for key, value in start["headers"]:
            if key == b"set-cookie":
                self.cookie = value.decode().split(";")[0]
        answer = json.loads(b"".join(m.get("body", b"") for m in messages if m["type"] == "http.response.body") or b"null")
        if name:
            self.steps.append({"name": name, "method": method, "path": path, "request": body,
                               "status": start["status"], "response": answer})
        elif start["status"] != 200:
            raise RuntimeError(f"{method} {route} answered {start['status']}")
        return answer


def invented_run(dsn: str) -> str:
    """One closed day of 200 invented payments, scored by an invented number, with invented reasons."""
    facts = {"TransactionAmt": 10.0, "ProductCD": "W", "card1": "1000", "card2": None, "card3": None, "card4": None,
             "card5": None, "card6": None, "addr1": "10", "addr2": None, "P_emaildomain": "example.test",
             "R_emaildomain": None}
    missing = tuple(name for name, value in facts.items() if value is None)
    events = [ReplayEvent(5001 + i, 102 * 86_400 + i, 102, {**facts, "TransactionAmt": float(i + 1)}, missing, {},
                          int(i in (0, 50)), i + 1, 0.9 if i == 0 else 0.8 if i == 1 else 0.1) for i in range(200)]
    selections = allocate_daily(({"TransactionID": e.transaction_id, "TransactionDT": e.transaction_dt,
                                  "score": e.risk_score} for e in events), "0.01", closed_before=103 * 86_400)
    provenance = Provenance("a" * 64, "b" * 64, "invented-inputs", "c" * 64, "invented-preprocessor", "d" * 64,
                            "invented-model", "e" * 64, "f" * 64)
    saved = persist_snapshot(dsn, ReplayDeclaration("invented-example", "smoke", 102, 102, 1, 200, 200),
                             "invented-example", events, selections, provenance)
    repository = ExplanationRepository(dsn)
    names = ("source_hash", "feature_version", "feature_hash", "preprocessor_version", "preprocessor_hash",
             "model_version", "model_hash")
    by_id = {event.transaction_id: event for event in events}

    def reasons(event):
        # The case's own inputs, and a total that gives its saved score (step 3 checks both).
        margin = math.log(event.risk_score / (1 - event.risk_score))
        vector = {**event.permitted_facts, "card1_prior_count": event.ordinal - 1}
        return explain_native_contributions(
            ("numeric__TransactionAmt", "numeric__card1_prior_count"), (0.75, -0.25, margin - 0.5),
            vector, raw_margin=margin)
    repository.persist([ExplanationRecord.from_explanation(
        target.replay_id, target.recommendation_id, target.score_id, reasons(by_id[target.transaction_id]),
        **{name: getattr(target, name) for name in names}) for target in repository.targets(saved.replay_id)])
    return str(saved.replay_id)


def invented_release() -> dict:
    """The Policy Lab release's shape with small invented totals. Not a result."""
    def interval(point):
        return {"point": point, "lower": point / 2, "upper": point * 2, "defined_draws": 100}

    def amounts(count):
        return {"known_count": count, "missing_count": 0, "known_amount_sum_dataset_usd": count * 10.5}

    cells = []
    for ranker, found in zip(RANKERS, (1, 2)):
        for step, capacity in enumerate(CAPACITIES, 1):
            reviewed = int(Decimal(capacity) * 1000)
            tp = min(found * step, reviewed)
            cells.append({
                "ranker_id": ranker, "capacity": capacity, "eligible_rows": 1000, "reviewed": reviewed, "tp": tp,
                "fp": reviewed - tp, "fn": 20 - tp, "tn": 980 - reviewed + tp, "precision": interval(tp / reviewed),
                "recall": interval(tp / 20), "false_positives_per_1000": interval(float(reviewed - tp)),
                "capacity_ceiling": {"maximum_found": min(20, reviewed), "ceiling_recall": min(20, reviewed) / 20,
                                     "actual_found_divided_by_maximum": tp / min(20, reviewed)},
                "amount_coverage": {"cohort_positives": amounts(20), "found_positives": amounts(tp),
                                    "missed_positives": amounts(20 - tp), "unnecessary_reviews": amounts(reviewed - tp)}})
    marginals = []
    for ranker in RANKERS:
        own = [cell for cell in cells if cell["ranker_id"] == ranker]
        for left, right in zip(own, own[1:]):
            reviews, tp = right["reviewed"] - left["reviewed"], right["tp"] - left["tp"]
            marginals.append({
                "ranker_id": ranker, "from_capacity": left["capacity"], "to_capacity": right["capacity"],
                "incremental_reviews": reviews, "incremental_tp": tp, "incremental_fp": reviews - tp,
                "marginal_precision": tp / reviews, "incremental_known_found_positive_amount_dataset_usd": tp * 10.5,
                "incremental_missing_found_positive_amount_count": 0})
    digest = "0" * 64
    return {
        "schema_version": 1, "release_id": RELEASE_ID, "result_kind": "development_validation_analysis",
        "analysis_release_choice": "D-009-choice-A", "artifact_digest": digest,
        "cohort": {"first_day": 1, "last_day": 5, "day_count": 5, "eligible_rows": 1000, "positive_labels": 20,
                   "negative_labels": 980},
        "capacities": list(CAPACITIES),
        "rankers": [{"ranker_id": ranker, "implementation": "invented", "version": "invented"} for ranker in RANKERS],
        "cohort_positive_amount_coverage": amounts(20), "cells": cells, "adjacent_capacity_marginals": marginals,
        "ranker_comparisons": [{"capacity": capacity, "reference": RANKERS[0], "challenger": RANKERS[1],
                                "difference": {"precision": interval(0.1), "recall": interval(0.05),
                                               "false_positives_per_1000": interval(-1.0)}} for capacity in CAPACITIES],
        "bootstrap": {"draws": 100, "seed": 1, "unique_days": 5, "method": "invented", "sample_indices_sha256": digest,
                      "reused_lightgbm_intervals": True, "derived_rule_and_paired_intervals": True},
        "provenance": {"code_sha256": {"builder": digest}, "configuration_sha256": digest,
                       "input_sha256": {"invented": digest}, "model_sha256": digest, "policy_sha256": digest,
                       "preprocessor_sha256": digest, "source_sha256": {"transaction": digest}},
        "limitations": ["Invented figures. This example shows the shape of the answer, not a result."],
    }


def scenario(dsn: str, demo_dsn: str) -> list[dict]:
    """Call every lab route in a fixed order, with a few refusals, and return what each answered."""
    names = [conninfo_to_dict(value)["dbname"] for value in (dsn, demo_dsn)]
    if set(names) & OWN_DATABASES or names[0] == names[1]:
        raise SystemExit("use two scratch databases, never the application's own")
    for value in (dsn, demo_dsn):
        with connect(value, autocommit=True) as connection:
            connection.execute("DROP SCHEMA public CASCADE")
            connection.execute("CREATE SCHEMA public")
    apply_migrations(dsn)
    setup_demo_database(demo_dsn, expected_database=names[1])
    app = create_app(dsn, demo_settings=DemoSettings(url=demo_dsn, expected_database=names[1], cookie_secure=False))
    run, call = invented_run(dsn), Client(app)

    # Historical routes, with an invented run.
    call("Open a prepared run", "POST", "/replays", {"replay_id": run})
    call("Read its payments", "GET", f"/replays/{run}/events?limit=1")
    call("Move forward one payment", "POST", f"/replays/{run}/advance", {"expected_cursor": 0, "target_cursor": 1})
    call("Try to jump forward", "POST", f"/replays/{run}/advance", {"expected_cursor": 1, "target_cursor": 9})
    call("Ask for missed cases too early", "GET", f"/replays/{run}/missed-cases")
    call("Ask for the debrief too early", "GET", f"/replays/{run}/debrief")
    for cursor in range(1, 200):
        call(None, "POST", f"/replays/{run}/advance", {"expected_cursor": cursor, "target_cursor": cursor + 1})
    cases = call("Read the review list of the closed day", "GET", f"/cases?replay_id={run}&limit=1")
    case = cases["items"][0]["recommendation_id"]
    call("Read a case", "GET", f"/cases/{case}?replay_id={run}")
    call("Read the evidence and brief for a case", "GET", f"/cases/{case}/investigation?replay_id={run}")
    call("Find the next undecided case", "GET", f"/cases/next-undecided?replay_id={run}")
    call("Reveal before deciding", "POST", f"/cases/{case}/reveal", {"replay_id": run}, idempotency_key="reveal-early")
    call("Decide", "POST", f"/cases/{case}/decisions",
         {"replay_id": run, "action": "investigate", "reason": "An invented reason."}, idempotency_key="decide-1")
    call("Read what is saved for the case", "GET", f"/cases/{case}/workflow-state?replay_id={run}")
    call("Reveal the outcome", "POST", f"/cases/{case}/reveal", {"replay_id": run}, idempotency_key="reveal-1")
    call("Read the revealed outcome", "GET", f"/cases/{case}/revealed-outcome?replay_id={run}")
    call("Complete the run", "POST", f"/replays/{run}/complete", {"confirm_end_active_review": True})
    call("Read the run summary", "GET", f"/replays/{run}/summary")
    call("Read the missed cases", "GET", f"/replays/{run}/missed-cases?limit=1")
    call("Read the debrief", "GET", f"/replays/{run}/debrief")
    call("Open a run that is not there", "GET", "/replays/00000000-0000-4000-8000-000000000001/summary")

    # The Policy Lab, with invented totals in place of the verified release.
    with patch.object(PolicyLabService, "_load_verified", lambda self: invented_release()), \
            patch.object(PolicyLabService, "__init__", lambda self, settings=None: None), \
            patch("api.config.PolicyLabSettings.from_environment", return_value=None):
        call("Read the policy release", "GET", f"/evaluations/{RELEASE_ID}")
        call("Work out a cost scenario", "POST", "/policies/simulate", {
            "release_id": RELEASE_ID, "ranker_id": RANKERS[1], "capacity": "0.01", "review_cost": "2.00",
            "false_positive_friction": "3.00", "prevention_fraction": "0.5"})
        call("Ask for a release that is not there", "GET", "/evaluations/unknown")

    # Research evidence and the Policy Lab chart, from invented result files with the committed files' shape.
    with tempfile.TemporaryDirectory() as folder:
        cohort = invented_results(Path(folder))
        app.state.research_results_root = folder
        with patch.object(research_evidence_service, "EXPECTED_COHORT", cohort):
            call("Read the research evidence", "GET", "/evaluations/research-evidence")
            call("Read the Policy Lab budget comparison", "GET", "/policies/budget-comparison")
        app.state.research_results_root = None
    call("Work out review economics from your assumptions", "POST", "/policies/review-economics", {
        "assumptions": {"net_loss_per_fraud": {"low": 1000, "high": 2000}, "catch_rate": 0.8, "stoppable_rate": 0.9,
                        "review_cost": 40, "good_order_cost": {"low": 5, "high": 20}}, "fraud_share": 0.1})
    call("Give an impossible review cost", "POST", "/policies/review-economics", {
        "assumptions": {"net_loss_per_fraud": 1000, "catch_rate": 0.8, "stoppable_rate": 0.9,
                        "review_cost": -1, "good_order_cost": 5}})

    # The synthetic demo.
    call("Read the demo session before starting", "GET", "/demo/session")
    call("Read a demo run without a session", "GET", f"/demo/runs/{run}")
    session = call("Start the demo", "POST", "/demo/start", {}, start_key="invented-example-start-key-0000000001")
    demo = session["current_run"]["replay_id"]
    base = f"/demo/runs/{demo}"
    call("Read the demo run", "GET", base)
    call("Read the demo review list", "GET", f"{base}/cases?limit=1")
    for index, item in enumerate(session["current_run"]["cases"]):
        target, first = f"{base}/cases/{item['recommendation_id']}", index == 0
        if first:
            call("Read a demo case", "GET", target)
            call("Read the evidence and brief for a demo case", "GET", f"{target}/investigation")
            call("Find the next undecided demo case", "GET", f"{base}/next-case")
        call("Decide on a demo case" if first else None, "POST", f"{target}/decisions",
             {"action": "investigate", "reason": "An invented reason."}, idempotency_key=f"demo-decide-{index}")
        if first:
            call("Read what is saved for the demo case", "GET", f"{target}/workflow-state")
        call("Reveal the invented outcome" if first else None, "POST", f"{target}/reveal", {},
             idempotency_key=f"demo-reveal-{index}")
        if first:
            call("Read the revealed invented outcome", "GET", f"{target}/revealed-outcome")
    call("Ask for the demo debrief too early", "GET", f"{base}/debrief")
    call("Finish the demo run", "POST", f"{base}/complete", {"confirm_end_active_review": True})
    call("Read the payments the demo list missed", "GET", f"{base}/missed-cases?limit=1")
    call("Read the demo debrief", "GET", f"{base}/debrief")
    call("Start the demo again", "POST", "/demo/start-again", {"after_replay_id": demo, "confirm_new_run": True})
    return [{key: fixed(value, key) for key, value in step.items()} for step in call.steps]


def fixed(value, key: str = ""):
    """Stand-ins for what changes from run to run."""
    if isinstance(value, dict):
        return {name: fixed(item, name) for name, item in value.items()}
    if isinstance(value, list):
        return [fixed(item, key) for item in value]
    if key == "audit_event_id" or key.endswith("_audit_event_id"):
        return 1 if isinstance(value, int) else value
    if key == "path" and isinstance(value, str):
        return re.sub(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", "00000000-0000-4000-8000-000000000000", value)
    return normalize(value, key)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", action="store_true", help="write docs/api/lab-examples.json")
    words = parser.parse_args(argv)
    dsns = [os.environ.get(name) for name in ("REVIEWBOUND_DATABASE_URL", "REVIEWBOUND_DEMO_DATABASE_URL")]
    if not all(dsns):
        print("set REVIEWBOUND_DATABASE_URL and REVIEWBOUND_DEMO_DATABASE_URL to two scratch databases")
        return 2
    steps = scenario(*dsns)
    text = json.dumps({"note": "Invented data only. Generated by scripts/lab_api_examples.py. The historical routes "
                               "are shown with an invented run, and the Policy Lab with invented totals.",
                       "steps": steps}, indent=1, ensure_ascii=False) + "\n"
    if words.write:
        OUTPUT.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {len(steps)} examples")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
