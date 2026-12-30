"""Prepare an immutable validation-only replay with frozen Phase 2 inference."""

from __future__ import annotations

import argparse
import csv
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, replace
from hashlib import sha256
import json
from pathlib import Path
from typing import Protocol
from uuid import UUID

from api.model_loader import load_model
from api.model_runtime import FEATURE_VERSION, sha256_file
from api.repositories.explanations import ExplanationRecord, ExplanationRepository
from api.repositories.replay import PersistedReplay, persist_snapshot
from core.explanations import explain_vectors
from core.features import ALLOWED_CURRENT_FIELDS, FeatureReplay
from core.model_catalog import HISTORICAL, ModelRefused
from core.review_policy import POLICY_VERSION, allocate_daily


VALIDATION_FIRST_DAY = 102
VALIDATION_LAST_DAY = 140
FINAL_TEST_FIRST_DAY = 142
CAPACITY = "0.01"
FROZEN_TRANSACTION_HASH = "3a5c83ab6b3cc13dcabe5ffa9f522307fd5f7f7b6e6f6a60c32284ca6283d642"
FROZEN_IDENTITY_HASH = "b63c725d8377be90a995268d97f347c17d456b95db45807adcf9f59cd603c37c"


class Runtime(Protocol):
    model_hash: str
    preprocessor_hash: str
    feature_hash: str
    model_version: str
    preprocessor_version: str
    feature_version: str

    def score(self, vectors): ...


@dataclass(frozen=True)
class ReplayDeclaration:
    replay_key: str
    kind: str
    start_day: int
    end_day: int
    expected_day_count: int
    expected_event_count: int
    expected_scored_row_count: int

    def validate(self) -> None:
        if not self.replay_key.strip():
            raise ValueError("replay key must be nonblank")
        if self.kind not in {"smoke", "full"}:
            raise ValueError("replay kind must be smoke or full")
        if not VALIDATION_FIRST_DAY <= self.start_day <= self.end_day <= VALIDATION_LAST_DAY:
            raise ValueError("declared replay period must be inside validation days 102-140")
        if self.expected_day_count != self.end_day - self.start_day + 1:
            raise ValueError("expected day count must match declared bounds")
        if self.expected_event_count != self.expected_scored_row_count:
            raise ValueError("expected event and scored-row counts must match")
        if self.kind == "smoke" and self.expected_day_count >= 39:
            raise ValueError("smoke replay must be a proper validation-period subset")
        if self.kind == "full" and (
            self.start_day, self.end_day, self.expected_day_count,
            self.expected_event_count,
        ) != (102, 140, 39, 115790):
            raise ValueError("full replay must declare days 102-140 and 115790 rows")


@dataclass(frozen=True)
class SourceHashes:
    transaction: str
    identity: str

    @classmethod
    def from_paths(cls, transaction: Path, identity: Path) -> "SourceHashes":
        return cls(sha256_file(transaction), sha256_file(identity))

    def verify(self, transaction: Path, identity: Path) -> None:
        if sha256_file(transaction) != self.transaction:
            raise ValueError("transaction source hash mismatch")
        if sha256_file(identity) != self.identity:
            raise ValueError("identity source hash mismatch")


@dataclass(frozen=True)
class ReplayEvent:
    transaction_id: int
    transaction_dt: int
    relative_day: int
    permitted_facts: dict[str, object]
    missing_fields: tuple[str, ...]
    features: dict[str, object]
    outcome: int
    ordinal: int = 0
    risk_score: float = 0.0


@dataclass(frozen=True)
class Provenance:
    transaction_hash: str
    identity_hash: str
    feature_version: str
    feature_hash: str
    preprocessor_version: str
    preprocessor_hash: str
    model_version: str
    model_hash: str
    policy_hash: str


@dataclass(frozen=True)
class ExplanationPreparationResult:
    replay_id: UUID
    offset: int
    limit: int | None
    total: int
    inserted: int
    existing: int
    ordered_digest: str
    maximum_reconciliation_error: float


def _integer(value: object, name: str) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be integer text")
    number = int(value)
    if str(value).strip() != str(number):
        raise ValueError(f"{name} must be integer text")
    return number


def _outcome(row: Mapping[str, object]) -> int:
    value = row["isFraud"]  # Called only after period eligibility is known.
    if str(value).strip() not in {"0", "1"}:
        raise ValueError("eligible historical outcome must be binary")
    return int(value)


def stream_replay_rows(
    rows: Iterable[Mapping[str, object]], start_day: int, end_day: int
) -> Iterator[list[ReplayEvent]]:
    """Update unlabeled history and yield complete eligible timestamp groups."""
    replay = FeatureReplay()
    current_time = None
    group: list[Mapping[str, object]] = []

    def process() -> list[ReplayEvent] | None:
        if not group:
            return None
        assert current_time is not None
        day = current_time // 86400
        if day > end_day:
            return None
        vectors = replay.process_timestamp(group)
        if day < start_day:
            return []
        ordered = sorted(zip(group, vectors), key=lambda item: int(item[0]["TransactionID"]))
        events = []
        for row, vector in ordered:
            facts = {name: vector[name] for name in ALLOWED_CURRENT_FIELDS}
            missing = tuple(name for name, value in facts.items() if value is None)
            events.append(ReplayEvent(
                _integer(row["TransactionID"], "TransactionID"), current_time, day,
                facts, missing, vector, _outcome(row),
            ))
        return events

    last_time = None
    for row in rows:
        timestamp = _integer(row["TransactionDT"], "TransactionDT")
        if last_time is not None and timestamp < last_time:
            raise ValueError("transaction source must be chronological")
        if current_time is not None and timestamp != current_time:
            result = process()
            group.clear()
            if result:
                yield result
            if timestamp // 86400 > end_day:
                return
        current_time = timestamp
        group.append(row)
        last_time = timestamp
    result = process()
    if result:
        yield result


def _csv_rows(path: Path) -> Iterator[Mapping[str, object]]:
    required = ("TransactionID", "TransactionDT", "isFraud") + ALLOWED_CURRENT_FIELDS
    with Path(path).open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.reader(handle)
        header = next(reader, None)
        if header is None or any(header.count(name) != 1 for name in required):
            raise ValueError("transaction CSV is missing a unique required replay column")
        indices = {name: header.index(name) for name in required}

        class RequiredRow(Mapping[str, object]):
            def __init__(self, raw: list[str]):
                self.raw = raw

            def __getitem__(self, name: str) -> object:
                return self.raw[indices[name]]

            def __iter__(self):
                return iter(required)

            def __len__(self) -> int:
                return len(required)

        for raw in reader:
            if len(raw) != len(header):
                raise ValueError("malformed transaction CSV row")
            yield RequiredRow(raw)


def _csv_permitted_rows(path: Path) -> Iterator[Mapping[str, object]]:
    """Read only identifiers, time and permitted model fields; no outcome column."""
    required = ("TransactionID", "TransactionDT") + ALLOWED_CURRENT_FIELDS
    with Path(path).open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.reader(handle)
        header = next(reader, None)
        if header is None or any(header.count(name) != 1 for name in required):
            raise ValueError("transaction CSV is missing a unique permitted replay column")
        indices = {name: header.index(name) for name in required}
        for raw in reader:
            if len(raw) != len(header):
                raise ValueError("malformed transaction CSV row")
            yield {name: raw[index] for name, index in indices.items()}


def _target_vectors(
    rows: Iterable[Mapping[str, object]],
    start_day: int,
    end_day: int,
    target_ids: set[int],
) -> dict[int, dict[str, object]]:
    replay = FeatureReplay()
    current_time: int | None = None
    group: list[Mapping[str, object]] = []
    found: dict[int, dict[str, object]] = {}

    def process() -> bool:
        if not group:
            return False
        assert current_time is not None
        day = current_time // 86400
        if day > end_day:
            return True
        vectors = replay.process_timestamp(group)
        if day >= start_day:
            for row, vector in zip(group, vectors):
                identifier = _integer(row["TransactionID"], "TransactionID")
                if identifier in target_ids:
                    found[identifier] = vector
        return False

    last_time: int | None = None
    for row in rows:
        timestamp = _integer(row["TransactionDT"], "TransactionDT")
        if last_time is not None and timestamp < last_time:
            raise ValueError("transaction source must be chronological")
        if current_time is not None and timestamp != current_time:
            if process():
                break
            group.clear()
            if timestamp // 86400 > end_day:
                break
        current_time = timestamp
        group.append(row)
        last_time = timestamp
    else:
        process()
    missing = target_ids - set(found)
    if missing:
        raise ValueError(f"permitted source is missing {len(missing)} explanation targets")
    return found


def _write_explanation_checkpoint(path: Path, payload: Mapping[str, object]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".pending")
    temporary.write_text(
        json.dumps(payload, sort_keys=True, separators=(",", ":")), encoding="utf-8"
    )
    temporary.replace(path)


def prepare_model_explanations(
    dsn: str,
    replay_id: UUID,
    rows: Iterable[Mapping[str, object]],
    runtime,
    checkpoint_path: Path,
    *,
    offset: int = 0,
    limit: int | None = None,
    batch_size: int = 32,
    expected_source_hash: str | None = None,
    failure_hook: Callable[[str], None] | None = None,
) -> ExplanationPreparationResult:
    """Attach bounded, checkpointed explanations without reading outcome data."""
    if batch_size < 1:
        raise ValueError("batch_size must be positive")
    repository = ExplanationRepository(dsn)
    targets = repository.targets(replay_id, offset=offset, limit=limit)
    if not targets:
        ordered_digest = sha256(b"").hexdigest()
        return ExplanationPreparationResult(
            replay_id, offset, limit, 0, 0, 0, ordered_digest, 0.0
        )
    for target in targets:
        expected = (
            target.feature_version, target.feature_hash,
            target.preprocessor_version, target.preprocessor_hash,
            target.model_version, target.model_hash,
        )
        observed = (
            runtime.feature_version, runtime.feature_hash,
            runtime.preprocessor_version, runtime.preprocessor_hash,
            runtime.model_version, runtime.model_hash,
        )
        if observed != expected:
            raise ValueError("frozen runtime provenance does not match replay score")
        if expected_source_hash is not None and target.source_hash != expected_source_hash:
            raise ValueError("permitted source hash does not match replay score")
    vectors = _target_vectors(
        rows, targets[0].declared_start_day, targets[0].declared_end_day,
        {target.transaction_id for target in targets},
    )
    ordered_vectors = [vectors[target.transaction_id] for target in targets]
    explanations = explain_vectors(runtime, ordered_vectors)
    records = [
        ExplanationRecord.from_explanation(
            target.replay_id, target.recommendation_id, target.score_id, explanation,
            source_hash=target.source_hash,
            feature_version=target.feature_version,
            feature_hash=target.feature_hash,
            preprocessor_version=target.preprocessor_version,
            preprocessor_hash=target.preprocessor_hash,
            model_version=target.model_version,
            model_hash=target.model_hash,
        )
        for target, explanation in zip(targets, explanations)
    ]
    inserted = existing = 0
    for end in range(batch_size, len(records) + batch_size, batch_size):
        batch = records[end - batch_size:end]
        if not batch:
            continue
        added, repeated = repository.persist(batch)
        inserted += added
        existing += repeated
        if failure_hook:
            failure_hook("after_commit_before_checkpoint")
        committed = min(end, len(records))
        _write_explanation_checkpoint(checkpoint_path, {
            "replay_id": str(replay_id), "offset": offset, "limit": limit,
            "explanation_version": records[0].explanation_version,
            "committed": committed,
            "ordered_digest": sha256("".join(
                item.content_digest for item in records[:committed]
            ).encode("ascii")).hexdigest(),
        })
    ordered_digest = sha256("".join(
        item.content_digest for item in records
    ).encode("ascii")).hexdigest()
    return ExplanationPreparationResult(
        replay_id, offset, limit, len(records), inserted, existing, ordered_digest,
        max(item.reconciliation_error for item in explanations),
    )


def prepare_model_explanations_from_csv(
    dsn: str,
    replay_id: UUID,
    transaction_path: Path,
    runtime,
    checkpoint_path: Path,
    **kwargs,
) -> ExplanationPreparationResult:
    expected_hash = kwargs.pop("expected_source_hash", sha256_file(transaction_path))
    if sha256_file(transaction_path) != expected_hash:
        raise ValueError("transaction source hash mismatch before explanation preparation")
    result = prepare_model_explanations(
        dsn, replay_id, _csv_permitted_rows(transaction_path), runtime,
        checkpoint_path, expected_source_hash=expected_hash, **kwargs,
    )
    if sha256_file(transaction_path) != expected_hash:
        raise ValueError("transaction source hash changed during explanation preparation")
    return result


def _digest_payload(payload: object) -> str:
    return sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def load_replay_model(data_source: str, artifacts: Path, *, root: Path | None = None):
    """A0, through the loader's checks (FA-08). The only model a historical replay may use.

    The source and the feature version are checked before any model file is opened.
    """
    return load_model("A0", data_source=data_source, feature_version=FEATURE_VERSION,
                      a0_directory=artifacts, root=root).runtime


def prepare_replay(
    dsn: str,
    declaration: ReplayDeclaration,
    transaction_path: Path,
    identity_path: Path,
    expected_hashes: SourceHashes,
    runtime: Runtime,
    *,
    failure_hook: Callable[[str], None] | None = None,
) -> PersistedReplay:
    declaration.validate()
    if runtime.feature_version != FEATURE_VERSION:  # The inputs below are made by core/features.py.
        raise ModelRefused("feature_version_mismatch")
    transaction_path, identity_path = Path(transaction_path), Path(identity_path)
    expected_hashes.verify(transaction_path, identity_path)

    events = [event for group in stream_replay_rows(
        _csv_rows(transaction_path), declaration.start_day, declaration.end_day
    ) for event in group]
    # Detect replacement during the stream before inference or any database write.
    expected_hashes.verify(transaction_path, identity_path)
    days = {event.relative_day for event in events}
    expected_days = set(range(declaration.start_day, declaration.end_day + 1))
    if days != expected_days:
        raise ValueError("observed replay days do not match the complete declared period")
    if len(events) != declaration.expected_event_count:
        raise ValueError(
            f"expected event count {declaration.expected_event_count}, observed {len(events)}"
        )
    if len(events) != declaration.expected_scored_row_count:
        raise ValueError("expected scored-row count does not match observed rows")

    scores = runtime.score([event.features for event in events])
    if len(scores) != len(events):
        raise ValueError("frozen runtime returned the wrong score count")
    events = [replace(event, ordinal=index, risk_score=float(score))
              for index, (event, score) in enumerate(zip(events, scores), start=1)]
    selections = allocate_daily(
        ({"TransactionID": event.transaction_id, "TransactionDT": event.transaction_dt,
          "score": event.risk_score} for event in events),
        CAPACITY, closed_before=(declaration.end_day + 1) * 86400,
    )
    root = Path(__file__).resolve().parents[1]
    provenance = Provenance(
        expected_hashes.transaction, expected_hashes.identity,
        runtime.feature_version, runtime.feature_hash,
        runtime.preprocessor_version, runtime.preprocessor_hash,
        runtime.model_version, runtime.model_hash,
        sha256_file(root / "core/review_policy.py"),
    )
    source_run_id = _digest_payload({
        "declaration": declaration.__dict__, "source": expected_hashes.__dict__,
        "model": runtime.model_hash, "preprocessor": runtime.preprocessor_hash,
        "feature": runtime.feature_hash, "policy": POLICY_VERSION,
    })
    return persist_snapshot(
        dsn, declaration, source_run_id, events, selections, provenance,
        failure_hook=failure_hook,
    )


def main() -> None:
    import time
    from pipeline.train_baseline import memory_snapshot

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-url", required=True)
    parser.add_argument("--replay-key", required=True)
    parser.add_argument("--kind", choices=("smoke", "full"), required=True)
    parser.add_argument("--start-day", type=int, required=True)
    parser.add_argument("--end-day", type=int, required=True)
    parser.add_argument("--expected-events", type=int, required=True)
    parser.add_argument("--transactions", type=Path, required=True)
    parser.add_argument("--identity", type=Path, required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    declaration = ReplayDeclaration(
        args.replay_key, args.kind, args.start_day, args.end_day,
        args.end_day - args.start_day + 1, args.expected_events, args.expected_events,
    )
    expected = SourceHashes(FROZEN_TRANSACTION_HASH, FROZEN_IDENTITY_HASH)
    # Source data is authenticated before any artifact is deserialized. Only the two files with the
    # frozen hashes are the historical dataset. Anything else is data the model was not made for.
    try:
        try:
            expected.verify(args.transactions, args.identity)
        except ValueError:
            raise ModelRefused("unsuitable_data_source") from None
        runtime = load_replay_model(HISTORICAL, args.artifacts)
    except ModelRefused as error:
        raise SystemExit(f"REFUSED {error.code}: {error}") from None
    result = prepare_replay(
        args.database_url, declaration, args.transactions, args.identity, expected, runtime
    )
    print(json.dumps({
        "replay_id": str(result.replay_id), "intake_sealed": result.intake_sealed,
        "playback_cursor": result.playback_cursor, "existing": result.existing,
        "kind": declaration.kind, "declared_bounds": [declaration.start_day, declaration.end_day],
        "expected_day_count": declaration.expected_day_count,
        "expected_event_count": declaration.expected_event_count,
        "source_hashes": expected.__dict__, "model_hash": runtime.model_hash,
        "preprocessor_hash": runtime.preprocessor_hash,
        "runtime_seconds": time.perf_counter() - started, "memory": memory_snapshot(),
    }, sort_keys=True))


if __name__ == "__main__":
    main()
