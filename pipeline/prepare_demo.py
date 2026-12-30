"""Store the invented demo day as a replay, in a database used for nothing else.

prepare_demo_run() makes one independent run per key. T2b gives each visitor a key.
"""

from __future__ import annotations

from dataclasses import astuple
from hashlib import sha256
import json
from pathlib import Path

from api.db import apply_migrations, connect
from api.repositories.explanations import ExplanationRecord, ExplanationRepository
from api.repositories.replay import PersistedReplay, persist_snapshot
from core.demo_scorer import DEMO_MODEL_VERSION, DemoPayment, explain_payment, score_payments
from core.review_policy import allocate_daily
from pipeline.demo_fixture import (
    DEMO_DAY, DEMO_LABELLED_IDS, demo_day, demo_history, fixture_sha256,
)
from pipeline.prepare_replay import CAPACITY, Provenance, ReplayDeclaration, ReplayEvent


ROOT = Path(__file__).resolve().parents[1]
DEMO_DATABASE = "reviewbound_demo"
DEMO_KIND = "synthetic_demo"
DEMO_REPLAY_KEY = "synthetic-demo-base"
# Names the existing replay tables and API use for the same facts.
FACT_NAMES = {
    "TransactionAmt": "amount", "ProductCD": "product", "card1": "card", "card6": "card_type",
    "addr1": "region", "P_emaildomain": "payer_email", "R_emaildomain": "receiver_email",
}


class DemoTargetError(RuntimeError):
    """The database is not one the demo may write to."""


def check_demo_target(dsn: str, expected_database: str = DEMO_DATABASE) -> None:
    """Refuse anything but an empty or demo-only database. Reads only."""
    with connect(dsn) as connection:
        connection.execute("SET TRANSACTION READ ONLY")
        name, has_replays, tables = connection.execute(
            """SELECT current_database(), to_regclass('public.replay_runs') IS NOT NULL,
                      (SELECT count(*) FROM information_schema.tables
                        WHERE table_schema NOT IN ('pg_catalog', 'information_schema'))"""
        ).fetchone()
        if name != expected_database:
            raise DemoTargetError(f"refusing to use {name}: the demo only uses {expected_database}")
        if not has_replays and tables:
            raise DemoTargetError(f"refusing to use {name}: it holds other tables")
        if has_replays and connection.execute(
            "SELECT EXISTS (SELECT 1 FROM replay_runs WHERE replay_kind <> %s)", (DEMO_KIND,)
        ).fetchone()[0]:
            raise DemoTargetError(f"refusing to use {name}: it holds historical runs")


def _source_hash(relative: str) -> str:
    """Hash source text with one line ending, so Windows and Linux agree."""
    return sha256((ROOT / relative).read_text(encoding="utf-8").encode()).hexdigest()


def _event(payment: DemoPayment, ordinal: int, score: int) -> ReplayEvent:
    facts = {name: getattr(payment, field) for name, field in FACT_NAMES.items()}
    return ReplayEvent(
        transaction_id=payment.transaction_id, transaction_dt=payment.transaction_dt,
        relative_day=DEMO_DAY, permitted_facts=facts,
        missing_fields=tuple(name for name, value in facts.items() if value is None),
        features={}, outcome=int(payment.transaction_id in DEMO_LABELLED_IDS),
        ordinal=ordinal, risk_score=float(score),
    )


def prepare_demo_run(
    dsn: str, replay_key: str = DEMO_REPLAY_KEY, *, expected_database: str = DEMO_DATABASE,
) -> PersistedReplay:
    """Store one run and its reasons. Repeating a key returns the saved run unchanged."""
    check_demo_target(dsn, expected_database)
    scored = score_payments(demo_history(), demo_day())
    events = [_event(item.payment, index, item.score) for index, item in enumerate(scored, 1)]
    selections = allocate_daily(
        ({"TransactionID": event.transaction_id, "TransactionDT": event.transaction_dt,
          "score": event.risk_score} for event in events),
        CAPACITY, closed_before=(DEMO_DAY + 1) * 86400,
    )
    formula = _source_hash("core/demo_scorer.py")
    provenance = Provenance(
        transaction_hash=fixture_sha256(), identity_hash="not-used",
        feature_version="demo-inputs-v1", feature_hash=formula,
        preprocessor_version="demo-no-preprocessing-v1", preprocessor_hash=formula,
        model_version=DEMO_MODEL_VERSION, model_hash=formula,
        policy_hash=_source_hash("core/review_policy.py"),
    )
    declaration = ReplayDeclaration(
        replay_key, DEMO_KIND, DEMO_DAY, DEMO_DAY, 1, len(events), len(events))
    source_run_id = sha256(json.dumps(
        [astuple(declaration), astuple(provenance)], separators=(",", ":")
    ).encode()).hexdigest()
    saved = persist_snapshot(
        dsn, declaration, source_run_id, events, selections, provenance)

    # Saved separately, so a stop in between is repaired by running this again.
    repository = ExplanationRepository(dsn)
    by_id = {item.payment.transaction_id: item for item in scored}
    repository.persist([
        ExplanationRecord.from_explanation(
            target.replay_id, target.recommendation_id, target.score_id,
            explain_payment(by_id[target.transaction_id]),
            **{name: getattr(target, name) for name in (
                "source_hash", "feature_version", "feature_hash", "preprocessor_version",
                "preprocessor_hash", "model_version", "model_hash")},
        ) for target in repository.targets(saved.replay_id)
    ])
    return saved


def setup_demo_database(
    dsn: str, *, expected_database: str = DEMO_DATABASE,
) -> PersistedReplay:
    """Check the target, then create the tables and the base run. Safe to repeat."""
    check_demo_target(dsn, expected_database)
    apply_migrations(dsn)
    return prepare_demo_run(dsn, expected_database=expected_database)
