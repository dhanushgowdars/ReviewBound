"""The M3 experiment matrix, written before any result exists.

Changing anything here changes `plan_sha256()`, and the runner will not resume old results
under a new plan. Nothing in this module can start training.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace
import hashlib
import json
import random

from experiments.encoding import ENCODINGS
from experiments.features import FAMILIES
from pipeline.split import FROZEN_CONTRACT


PLAN_VERSION = "m3-plan-v2"
LAST_COMPLETE_TRAINING_DAY = FROZEN_CONTRACT.train_end // 86_400 - 1
TIME_LIMIT_SECONDS = 4 * 3_600
SEEDS = tuple(range(20_261_126, 20_261_131))
LABEL_GAP_DAYS = 28
ROBUST_ROW_SHARE = 0.9  # Seeds change little without sampling, so the seed check samples rows.

# Stages the owner has approved for real training: M3a (A to C), M3b, M3b-2 and M3c-1, 23 December 2026.
# Their lists are experiments/m3b.py, m3b2.py and m3c1.py, not stages D to H. Approval is a reviewed
# commit that edits this line, so it cannot happen through a command-line slip.
AUTHORISED_STAGES: frozenset[str] = frozenset({"A", "B", "C", "M3b", "M3b2", "M3c1"})

# The owner's names for the M3a configurations, and the arm that runs each one.
M3A = {"A0": "A0", "A1": "C1", "A2": "B1", "A3": "C2", "A4": "B2", "A5": "C3"}


@dataclass(frozen=True)
class Window:
    """Fitting days, then later scoring days. Both lie inside the training period."""

    name: str
    fit_first: int
    fit_last: int
    score_first: int
    score_last: int
    expected_reviews: int
    expected_found: int  # The released model's recorded result, used only by A0.

    def __post_init__(self) -> None:
        if not 1 <= self.fit_first <= self.fit_last < self.score_first <= self.score_last:
            raise ValueError("a window must fit on earlier days than it scores")
        if self.score_last > LAST_COMPLETE_TRAINING_DAY:
            raise ValueError("a window may not leave the complete training days")


WINDOWS = (
    Window("W1", 1, 40, 41, 60, 564, 331),
    Window("W2", 1, 60, 61, 80, 609, 400),
    Window("W3", 1, 80, 81, 100, 675, 271),
)


@dataclass(frozen=True)
class Training:
    """LightGBM settings. `trees=None` means: choose inside the fitting rows, then refit."""

    name: str
    trees: int | None
    leaves: int = 31
    depth: int = 8
    rate: float = 0.07
    leaf_rows: int = 100
    feature_share: float = 1.0
    row_share: float = 1.0
    l2: float = 0.0


MAX_TREES, PATIENCE, INNER_FIT_SHARE = 2_000, 100, 0.8
ORIGINAL = Training("original", trees=626)
REVISED = Training("revised", trees=None)


def tuning_draws(count: int = 12, seed: int = SEEDS[0]) -> tuple[Training, ...]:
    draw = random.Random(seed)
    return tuple(Training(
        f"tuning-{i:02d}", None, leaves=draw.choice((15, 31, 63)),
        rate=round(draw.uniform(.03, .10), 3), leaf_rows=draw.randrange(50, 401, 25),
        feature_share=round(draw.uniform(.6, 1), 2), row_share=round(draw.uniform(.7, 1), 2),
        l2=round(draw.uniform(0, 20), 1)) for i in range(1, count + 1))


TRAININGS = {item.name: item for item in (ORIGINAL, REVISED, *tuning_draws())}


# before_gap: drop the last gap_days. recent_days: drop the first gap_days instead, so the length
# is equal. random_rows: as many rows as before_gap, drawn from all fitting days.
FIT_CHOICES = ("before_gap", "recent_days", "random_rows")


@dataclass(frozen=True)
class Setup:
    """Everything that decides a result, apart from the data and the code."""

    encoding: str = "one_hot"
    training: Training = ORIGINAL
    families: tuple[str, ...] = ()
    released_history: bool = True
    seed: int = SEEDS[0]
    gap_days: int = 0
    model: str = "lightgbm"
    without_inputs: tuple[str, ...] = ()  # Released inputs to leave out, native encoding only.
    fit_choice: str = "before_gap"        # Which fitting rows `gap_days` leaves; see FIT_CHOICES.

    def __post_init__(self) -> None:
        if self.encoding not in ENCODINGS or self.model != "lightgbm":
            raise ValueError("this setup cannot run")
        if self.fit_choice not in FIT_CHOICES or self.without_inputs and self.encoding == "one_hot":
            raise ValueError("this setup cannot run")
        if self.families != tuple(name for name in FAMILIES if name in self.families):
            raise ValueError("families must be known, unique and in registry order")

    def sha256(self) -> str:
        # Fields added after M3a count only when used, so M3a results keep their names.
        fields = asdict(self)
        for name, unused in (("without_inputs", ()), ("fit_choice", "before_gap")):
            if fields[name] == unused:
                del fields[name]
        return digest(fields)

    def with_families(self, *names: str) -> "Setup":
        return replace(self, families=tuple(f for f in FAMILIES if f in {*self.families, *names}))

    def without(self, name: str) -> "Setup":
        if name == "released_history":
            return replace(self, released_history=False)
        return replace(self, families=tuple(f for f in self.families if f != name))


BASELINE = Setup()


@dataclass(frozen=True)
class Arm:
    """One line of the matrix. `leader` is the best setup kept so far."""

    id: str
    stage: str
    hypothesis: str
    features: str
    model: str
    compared_with: str
    accept: str
    stop: str
    fits_per_window: tuple[int, int]  # Fewest and most.
    status: str = "planned"


_FAMILY = "Family rule: more frauds found in total, and at least 2 of 3 windows not worse"
_NEXT = "Rejected: keep the leader and go on"


def matrix() -> tuple[Arm, ...]:
    arms = [Arm(
        "A0", "A", "The new runner reproduces the released model's recorded results",
        "16 released inputs, one_hot", "original: 626 trees", "Recorded P2-T3 results",
        "Finds exactly 331, 400 and 271 with 564, 609 and 675 reviews",
        "Any difference stops the whole plan", (1, 1))]
    for arm, stage, encoding, training, why in (
        ("B1", "B", "native", "original", "One-hot columns waste splits on card values"),
        ("B2", "B", "native_grouped", "original", "Rare card values add noise; how common a value "
                                                  "is matters more"),
        ("C1", "C", "one_hot", "revised", "626 trees is not the right count for every window"),
        ("C2", "C", "native", "revised", "Native categories need a different tree count"),
        ("C3", "C", "native_grouped", "revised", "Grouped categories need a different tree count"),
    ):
        arms.append(Arm(arm, stage, why, f"16 released inputs, {encoding}",
                        "original: 626 trees" if training == "original" else
                        "revised: tree count chosen inside the fitting days",
                        "A0", _FAMILY + ". The best passing arm becomes the leader",
                        _NEXT, (1, 1) if training == "original" else (2, 2)))
    for arm, stage, families, why in (
        ("D1", "D", ("velocity",), "Fraud comes in bursts on one set of card details"),
        ("E1", "E", ("amount",), "Fraud amounts look unusual for the card, or repeat exactly"),
        ("F1", "F", ("change", "sharing"), "A new contact, region or spread of cards signals fraud"),
        ("G1", "G", ("time",), "Fraud share changes through the 24-hour cycle"),
    ):
        arms.append(Arm(arm, stage, why, "leader + " + " + ".join(families), "leader", "leader",
                        _FAMILY, _NEXT, (1, 2)))
    arms.append(Arm("H0", "H", "Families that are weak alone help together",
                    "leader + all five families", "leader", "leader", _FAMILY, _NEXT, (1, 2)))
    for i, name in enumerate((*FAMILIES, "released_history"), 1):
        arms.append(Arm(f"H{i}", "H", f"{name} is not needed", f"leader - {name}", "leader",
                        "leader", f"Drop {name} if total frauds found do not fall",
                        "Skipped if the leader does not use it", (0, 2)))
    for i, training in enumerate(tuning_draws(), 1):
        arms.append(Arm(f"T{i:02d}", "H", "Settings suit the new inputs better", "leader",
                        f"{training.leaves} leaves, rate {training.rate}, leaf rows "
                        f"{training.leaf_rows}, features {training.feature_share}, rows "
                        f"{training.row_share}, L2 {training.l2}", "leader",
                        _FAMILY + ". Only the best passing draw is kept",
                        "Skipped if the leader is still A0", (2, 2)))
    for i, seed in enumerate(SEEDS, 1):
        arms.append(Arm(f"P{i}", "H", "The gain is not luck of the sample", "leader and A0",
                        f"{ROBUST_ROW_SHARE:.0%} row sampling for every tree, seed {seed}",
                        "A0, same sampling and seed", "Promotion rule 4",
                        "Skipped if the leader is still A0", (2, 3)))
    arms.append(Arm("P6", "H", f"The gain survives labels arriving {LABEL_GAP_DAYS} days late",
                    "leader and A0", f"last {LABEL_GAP_DAYS} fitting days removed from both",
                    "A0, same gap", "Promotion rule 5", "Skipped if the leader is still A0", (2, 3)))
    arms.append(Arm("I1", "I", "CatBoost handles many card values better",
                    "leader inputs as native categories, rows in time order (has_time)",
                    "CatBoost 1.2.10, separate environment", "leader",
                    "All six promotion rules, against the leader",
                    "Approved for a later stage. First check has_time, row order, same-second "
                    "rows, label timing and separation from scoring days", (2, 2),
                    "not built: later M3 stage"))
    arms.append(Arm("J1", "J", "Provider columns C and D add signal", "leader + C or D columns",
                    "leader", "leader", "Research only. Cannot be adopted (P-012)",
                    "Locked. The columns are not in the training-only source", (0, 0),
                    "locked: needs separate approval"))
    return tuple(arms)


def digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


def plan_sha256() -> str:
    return digest([PLAN_VERSION, [asdict(w) for w in WINDOWS], [asdict(a) for a in matrix()],
                   [asdict(t) for t in TRAININGS.values()], FAMILIES, SEEDS, LABEL_GAP_DAYS,
                   ROBUST_ROW_SHARE, M3A, MAX_TREES, PATIENCE, INNER_FIT_SHARE, TIME_LIMIT_SECONDS])
