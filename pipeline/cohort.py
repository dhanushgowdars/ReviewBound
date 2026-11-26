"""Build approved complete-day evaluation cohorts from IDs and relative times."""

from __future__ import annotations

import csv
import json
from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar

from pipeline.split import FROZEN_CONTRACT, PERIODS, SplitContract, period_for_time
from scripts.inspect_dataset import sha256_file


SECONDS_PER_DAY = 86_400
EVALUATION_PERIODS = ("validation", "final_test")
LabelsT = TypeVar("LabelsT")


def _integer(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise ValueError(f"{name} must be an integer or integer text")
    try:
        number = int(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer or integer text") from exc
    if number < 0:
        raise ValueError(f"{name} must be nonnegative")
    return number


@dataclass(frozen=True)
class CohortRule:
    """One complete-day subset inside an unchanged frozen split period."""

    period: str
    first_day: int
    last_day: int
    expected_original_count: int
    expected_eligible_count: int
    expected_excluded_by_day: tuple[tuple[int, int], ...]

    def __post_init__(self) -> None:
        if self.period not in EVALUATION_PERIODS:
            raise ValueError("cohort period must be validation or final_test")
        if self.first_day < 0 or self.last_day < self.first_day:
            raise ValueError("cohort days must be an ordered nonnegative range")
        if self.expected_original_count <= 0 or self.expected_eligible_count <= 0:
            raise ValueError("cohort expected counts must be positive")
        excluded = dict(self.expected_excluded_by_day)
        if len(excluded) != len(self.expected_excluded_by_day):
            raise ValueError("excluded boundary days must be unique")
        if any(day < 0 or count <= 0 for day, count in excluded.items()):
            raise ValueError("excluded boundary-day counts must be positive")
        if any(self.first_day <= day <= self.last_day for day in excluded):
            raise ValueError("excluded boundary days cannot overlap eligible days")
        if self.expected_eligible_count + sum(excluded.values()) != self.expected_original_count:
            raise ValueError("eligible and excluded counts must reconcile to the original period")

    @property
    def start_inclusive(self) -> int:
        return self.first_day * SECONDS_PER_DAY

    @property
    def end_exclusive(self) -> int:
        return (self.last_day + 1) * SECONDS_PER_DAY

    def includes(self, relative_seconds: int) -> bool:
        return self.start_inclusive <= relative_seconds < self.end_exclusive


APPROVED_RULES = (
    CohortRule(
        "validation", 102, 140, 118_108, 115_790,
        ((101, 1_892), (141, 426)),
    ),
    CohortRule(
        "final_test", 142, 181, 118_108, 112_780,
        ((141, 2_574), (182, 2_754)),
    ),
)


@dataclass(frozen=True)
class CompleteDayCohorts:
    source_sha256: str
    split_contract: SplitContract
    split_counts: dict[str, int]
    rules: dict[str, CohortRule]
    _eligible_ids: dict[str, frozenset[int]]
    _excluded_by_day: dict[str, dict[int, int]]

    def eligible_ids(self, period: str) -> frozenset[int]:
        try:
            return self._eligible_ids[period]
        except KeyError as exc:
            raise ValueError("period must be validation or final_test") from exc

    def is_eligible(self, period: str, relative_seconds: int) -> bool:
        try:
            rule = self.rules[period]
        except KeyError as exc:
            raise ValueError("period must be validation or final_test") from exc
        return rule.includes(_integer(relative_seconds, "TransactionDT"))

    def manifest(self) -> dict[str, object]:
        periods = {}
        for period in EVALUATION_PERIODS:
            rule = self.rules[period]
            eligible_count = len(self._eligible_ids[period])
            excluded = self._excluded_by_day[period]
            excluded_count = sum(excluded.values())
            periods[period] = {
                "eligibility": {
                    "first_day_inclusive": rule.first_day,
                    "last_day_inclusive": rule.last_day,
                    "transaction_dt_start_inclusive": rule.start_inclusive,
                    "transaction_dt_end_exclusive": rule.end_exclusive,
                    "closed_before": rule.end_exclusive,
                },
                "excluded_by_boundary_day": {
                    str(day): excluded[day] for day in sorted(excluded)
                },
                "reconciliation": {
                    "original_count": self.split_counts[period],
                    "eligible_count": eligible_count,
                    "excluded_count": excluded_count,
                    "matches": eligible_count + excluded_count == self.split_counts[period],
                },
            }
        return {
            "schema_version": 1,
            "source_sha256": self.source_sha256,
            "time_unit": "relative_seconds",
            "construction_fields": ["TransactionID", "TransactionDT"],
            "frozen_split": {
                "boundaries": {
                    "train_end_inclusive": self.split_contract.train_end,
                    "validation_end_inclusive": self.split_contract.validation_end,
                },
                "counts": dict(self.split_counts),
            },
            "periods": periods,
            "excluded_row_policy": (
                "retain only as earlier unlabeled transaction history; exclude from selection, "
                "calibration, model selection, metric denominators, and bootstrap blocks"
            ),
            "label_access_policy": "filter eligible TransactionID values before loading evaluation labels",
        }


def build_complete_day_cohorts(
    rows: Iterable[Mapping[str, object]],
    split_contract: SplitContract = FROZEN_CONTRACT,
    rules: tuple[CohortRule, ...] = APPROVED_RULES,
    *,
    source_sha256: str | None = None,
) -> CompleteDayCohorts:
    """Construct eligible ID sets while preserving the frozen split assignment."""
    rule_map = {rule.period: rule for rule in rules}
    if set(rule_map) != set(EVALUATION_PERIODS) or len(rule_map) != len(rules):
        raise ValueError("rules must define validation and final_test exactly once")
    digest = source_sha256 or split_contract.source_sha256
    if digest != split_contract.source_sha256:
        raise ValueError("source SHA-256 disagrees with the frozen split contract")

    split_counts = dict.fromkeys(PERIODS, 0)
    eligible: dict[str, set[int]] = {period: set() for period in EVALUATION_PERIODS}
    excluded: dict[str, Counter[int]] = {
        period: Counter() for period in EVALUATION_PERIODS
    }
    seen_ids = set()

    for row in rows:
        if not isinstance(row, Mapping):
            raise ValueError("cohort rows must be mappings")
        try:
            identifier = _integer(row["TransactionID"], "TransactionID")
            relative_seconds = _integer(row["TransactionDT"], "TransactionDT")
        except KeyError as exc:
            raise ValueError("cohort rows require TransactionID and TransactionDT") from exc
        if identifier in seen_ids:
            raise ValueError("TransactionID must be unique across the frozen cohort")
        seen_ids.add(identifier)

        period = period_for_time(relative_seconds, split_contract)
        split_counts[period] += 1
        if period in rule_map:
            if rule_map[period].includes(relative_seconds):
                eligible[period].add(identifier)
            else:
                excluded[period][relative_seconds // SECONDS_PER_DAY] += 1

    observed_counts = tuple(split_counts[period] for period in PERIODS)
    if observed_counts != split_contract.expected_counts:
        raise ValueError("observed split counts disagree with the frozen split contract")

    for period, rule in rule_map.items():
        observed_excluded = dict(excluded[period])
        if split_counts[period] != rule.expected_original_count:
            raise ValueError(f"{period} original count disagrees with the approved cohort rule")
        if len(eligible[period]) != rule.expected_eligible_count:
            raise ValueError(f"{period} eligible count disagrees with the approved cohort rule")
        if observed_excluded != dict(rule.expected_excluded_by_day):
            raise ValueError(f"{period} boundary-day exclusions disagree with the approved cohort rule")

    return CompleteDayCohorts(
        digest,
        split_contract,
        split_counts,
        rule_map,
        {period: frozenset(ids) for period, ids in eligible.items()},
        {period: dict(counts) for period, counts in excluded.items()},
    )


def access_eligible_labels(
    cohorts: CompleteDayCohorts,
    period: str,
    label_loader: Callable[[frozenset[int]], LabelsT],
) -> LabelsT:
    """Give a label loader only the IDs already admitted to an evaluation cohort."""
    return label_loader(cohorts.eligible_ids(period))


def scan_cohort_source(
    source: Path,
    split_contract: SplitContract = FROZEN_CONTRACT,
    rules: tuple[CohortRule, ...] = APPROVED_RULES,
) -> CompleteDayCohorts:
    """Read only TransactionID and TransactionDT values and validate source stability."""
    source = Path(source)
    digest = sha256_file(source)
    if digest != split_contract.source_sha256:
        raise ValueError("source SHA-256 disagrees with the frozen split contract")

    with source.open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.reader(handle)
        header = next(reader, None)
        if not header or header.count("TransactionID") != 1 or header.count("TransactionDT") != 1:
            raise ValueError("expected exactly one TransactionID and TransactionDT column")
        id_index = header.index("TransactionID")
        time_index = header.index("TransactionDT")

        def id_time_rows():
            for row in reader:
                if len(row) != len(header):
                    raise ValueError("malformed transaction CSV row")
                yield {
                    "TransactionID": row[id_index],
                    "TransactionDT": row[time_index],
                }

        cohorts = build_complete_day_cohorts(
            id_time_rows(), split_contract, rules, source_sha256=digest
        )

    if sha256_file(source) != digest:
        raise ValueError("transaction source SHA-256 changed during the cohort scan")
    return cohorts


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    source = root / "data" / "raw" / "train_transaction.csv"
    output = root / "data" / "processed" / "cohort_manifest.json"
    manifest = scan_cohort_source(source).manifest()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("Wrote aggregate cohort manifest to data/processed/cohort_manifest.json")


if __name__ == "__main__":
    main()
