"""python -m experiments plan | check-source | extract-source | rehearse | run | run-m3b | run-m3b2 | run-m3c1

plan            Show every experiment, its rules and its cost. Opens no data.
extract-source  Create the training-only file once.
check-source    Verify the training-only file.
rehearse        Follow the whole plan with invented payments and made-up scores.
run             Real training. Only stages approved in experiments/plan.py can run.
run-m3b         The fixed M3b list in experiments/m3b.py: late labels, card1 and behaviour.
run-m3b2        The M3b-2 list in experiments/m3b2.py: families, card fields, combinations.
run-m3c1        The M3c-1 list in experiments/m3c1.py: seven setups with five seeds.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import tempfile

from experiments import m3b, m3b2, m3c1, plan, runner, source
from experiments.trainers import LightGBMTrainer, StandInTrainer, TrainingNotAuthorised


SECONDS_PER_FULL_FIT = 12  # Measured earlier: 626 trees on all 354,324 training rows.
FIT_SHARE = (.47, .63, .81)  # Measured fitting rows per window as a share of training.
OTHER_SECONDS_PER_WINDOW = 24  # Measured: encode fitting rows once or twice, then score 8 s.
MOST_SETUPS = 41  # A0, 5 for B and C, 4 for D to G, 7 for H, 12 for T, 12 for P.


def show_plan() -> dict[str, object]:
    arms = plan.matrix()
    fits = [sum(arm.fits_per_window[i] for arm in arms if arm.status == "planned") * 3
            for i in (0, 1)]
    average = SECONDS_PER_FULL_FIT * sum(FIT_SHARE) / 3
    return {
        "plan_version": plan.PLAN_VERSION, "plan_sha256": plan.plan_sha256(),
        "approved_stages": sorted(plan.AUTHORISED_STAGES),
        "windows": [asdict(w) for w in plan.WINDOWS],
        "arms": [asdict(arm) for arm in arms],
        "lightgbm_fits": {"fewest": fits[0], "most": fits[1]},
        "estimated_minutes": [round((n * average + setups * 3 * OTHER_SECONDS_PER_WINDOW) / 60)
                              for n, setups in zip(fits, (MOST_SETUPS - 6, MOST_SETUPS))],
        "time_limit_hours": plan.TIME_LIMIT_SECONDS / 3_600,
    }


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m experiments", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("plan").add_argument("--json", action="store_true")
    commands.add_parser("extract-source")
    commands.add_parser("check-source")
    commands.add_parser("rehearse")
    run = commands.add_parser("run")
    run.add_argument("--name", required=True, help="new or unfinished run name")
    run.add_argument("--confirm-plan", required=True, help="plan_sha256 shown by the plan command")
    run.add_argument("--through", required=True, choices=("C", "H"),
                     help="C is milestone M3a; H is the whole LightGBM plan")
    later = commands.add_parser("run-m3b")
    later.add_argument("--name", required=True, help="new or unfinished run name")
    later.add_argument("--confirm-plan", required=True, help="hash in the M3b protocol")
    families = commands.add_parser("run-m3b2")
    families.add_argument("--name", required=True, help="new or unfinished run name")
    families.add_argument("--confirm-plan", required=True, help="hash in the M3b-2 protocol")
    seeds = commands.add_parser("run-m3c1")
    seeds.add_argument("--name", required=True, help="new or unfinished run name")
    seeds.add_argument("--confirm-plan", required=True, help="hash in the M3c-1 protocol")
    options = parser.parse_args()

    if options.command == "plan":
        value = show_plan()
        if options.json:
            print(json.dumps(value, indent=2))
            return
        print(f"{value['plan_version']}  {value['plan_sha256']}")
        print(f"Approved for training: {value['approved_stages'] or 'nothing'}")
        for arm in plan.matrix():
            print(f"{arm.id:4}{arm.stage}  {arm.features}; {arm.model}; against {arm.compared_with}"
                  + ("" if arm.status == "planned" else f"  [{arm.status}]"))
        print(f"Fits: {value['lightgbm_fits']}. Minutes, estimated: {value['estimated_minutes']}. "
              "Larger tree counts take longer.")
    elif options.command == "extract-source":
        print(json.dumps(source.extract_training_source(), indent=2))
    elif options.command == "check-source":
        print(json.dumps(source.verify_training_source(), indent=2))
    elif options.command == "rehearse":
        from experiments.rehearsal import synthetic_data

        with tempfile.TemporaryDirectory(prefix="reviewbound-rehearsal-") as folder:
            data = synthetic_data(Path(folder))
            summary = runner.execute(data, StandInTrainer(),
                                     runner.output_directory("rehearsal", Path(folder)), log=print)
        print(f"Rehearsal {summary['status']}. Made-up scores: the numbers mean nothing.")
    elif options.command in ("run-m3b", "run-m3b2", "run-m3c1"):
        expected = {"run-m3b": m3b.m3b_sha256, "run-m3b2": m3b2.m3b2_sha256,
                    "run-m3c1": m3c1.m3c1_sha256}[options.command]()
        if options.confirm_plan != expected:
            raise SystemExit("Refused: --confirm-plan does not match this list.")
        directory = runner.output_directory(options.name)
        try:
            data, log = runner.load_training_data(), lambda text: print(text, flush=True)
            if options.command == "run-m3c1":
                m3c1.execute(data, LightGBMTrainer(), directory, log)
            elif options.command == "run-m3b2":
                m3b2.execute(data, LightGBMTrainer(), directory, m3b2.load_saved(data), log)
            else:
                m3b.execute(data, LightGBMTrainer(), directory, log)
        except (TrainingNotAuthorised, runner.RunRefused, source.SourceRejected) as error:
            raise SystemExit(f"Refused: {error}") from error
        print("complete")
    else:
        if options.confirm_plan != plan.plan_sha256():
            raise SystemExit("Refused: --confirm-plan does not match the current plan.")
        missing = {s for s in "ABCDEFGH" if s <= options.through} - plan.AUTHORISED_STAGES
        if missing:
            raise SystemExit(f"Refused: stages {sorted(missing)} are not approved for training.")
        directory = runner.output_directory(options.name)
        try:
            summary = runner.execute(runner.load_training_data(), LightGBMTrainer(), directory,
                                     log=lambda text: print(text, flush=True),
                                     through=options.through)
        except (TrainingNotAuthorised, runner.RunRefused, source.SourceRejected) as error:
            raise SystemExit(f"Refused: {error}") from error
        print(summary["status"])


if __name__ == "__main__":
    main()
