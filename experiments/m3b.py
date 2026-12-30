"""The fixed M3b list: late labels, raw card1 and behaviour inputs. No arm depends on a result.

A0 and A2 on all fitting days come from the finished M3a run and are not trained again.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, replace
from pathlib import Path

from experiments import plan, runner, source
from experiments.features import FAMILIES
from experiments.plan import BASELINE


STAGE = "M3b"
GAPS = (7, 14, plan.LABEL_GAP_DAYS)
A0, A2 = BASELINE, replace(BASELINE, encoding="native")
N1 = replace(A2, without_inputs=("card1",))
N2 = replace(A2, families=tuple(FAMILIES))
N3 = replace(N2, without_inputs=("card1",))
N4 = replace(N1, released_history=False)
FROM_M3A = {"A0": A0, "A2": A2}


def setups() -> dict[str, plan.Setup]:
    main = plan.LABEL_GAP_DAYS
    listed = {}
    for gap in reversed(GAPS):  # The deciding 28-day test runs first.
        listed |= {f"{name} gap {gap}": replace(s, gap_days=gap) for name, s in FROM_M3A.items()}
    for choice in ("random_rows", "recent_days"):
        listed |= {f"{name} {choice} {main}": replace(s, gap_days=main, fit_choice=choice)
                   for name, s in FROM_M3A.items()}
    listed |= {"N1": N1, "N2": N2, "N3": N3, "N4": N4}
    listed |= {f"{name} gap {main}": replace(s, gap_days=main)
               for name, s in (("N1", N1), ("N2", N2), ("N3", N3))}
    return listed


def m3b_sha256() -> str:
    return plan.digest([plan.plan_sha256(), {k: asdict(v) for k, v in setups().items()}])


def execute(data: runner.RunData, trainer, directory: Path,
            log: Callable[[str], None] = lambda text: None) -> dict[str, dict]:
    """Run or resume the list. Returns every report by name."""
    if trainer.data_kind != data.kind:
        raise runner.RunRefused(f"the {trainer.name} trainer may not use {data.kind} data")
    listed = setups()
    directory.mkdir(parents=True, exist_ok=True)
    extra = {"m3b_sha256": m3b_sha256(), "m3b_code": source.file_sha256(Path(__file__))}
    with runner._single_run(directory):
        results = runner._Results(directory, data, trainer, plan.TIME_LIMIT_SECONDS, log,
                                  3 * len(listed), extra)
        return {name: results.get(name, STAGE, setup) for name, setup in listed.items()}
