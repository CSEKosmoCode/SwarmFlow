"""Run, compare, or replay a warehouse scenario from the command line."""

import argparse
import subprocess
import sys
from collections.abc import Sequence
from hashlib import sha256
from pathlib import Path
from platform import python_implementation, python_version

from swarmflow.domain import RunConfig, ScenarioId
from swarmflow.evidence import load_replay_inputs, write_evidence
from swarmflow.fixtures import generate_workload, load_scenario
from swarmflow.policies import AVAILABLE_POLICY_IDS
from swarmflow.service import (
    PairedResult,
    RunResult,
    SimulatorUnavailable,
    compare_wave,
    run_wave,
)


def _seed(value: str) -> int:
    try:
        seed = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("Use a nonnegative integer seed.") from error
    if seed < 0:
        raise argparse.ArgumentTypeError("Use a nonnegative integer seed.")
    return seed


def _event_digest(value: str) -> str:
    digest = value.lower()
    if len(digest) != 64 or any(
        character not in "0123456789abcdef" for character in digest
    ):
        raise argparse.ArgumentTypeError("Use a 64-character SHA-256 digest.")
    return digest


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    policies = tuple(str(policy) for policy in AVAILABLE_POLICY_IDS)
    run = commands.add_parser("run", help="run one policy")
    compare = commands.add_parser("compare", help="run policies on one workload")
    for command in (run, compare):
        command.add_argument("--scenario", choices=tuple(ScenarioId), required=True)
        command.add_argument("--case", help="named fork_demo fixture case")
        command.add_argument("--seed", type=_seed, default=101, help="workload seed")
        command.add_argument(
            "--routing-seed", type=_seed, help="defaults to the workload seed"
        )
        command.add_argument(
            "--out", type=Path, required=True, help="fresh evidence directory"
        )
    run.add_argument("--policy", choices=policies, default="static")
    compare.add_argument("--policies", nargs="+", choices=policies, default=policies)

    replay = commands.add_parser(
        "replay", help="rerun an exported map, workload and configuration"
    )
    for argument in ("--map", "--manifest", "--config", "--out"):
        replay.add_argument(argument, type=Path, required=True)
    replay.add_argument("--expect-events-sha256", type=_event_digest)
    return parser


def _source_revision() -> str | None:
    root = Path(__file__).resolve().parent.parent
    try:
        revision = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=root,
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=5,
        ).strip()
        dirty = subprocess.check_output(
            ["git", "status", "--porcelain"],
            cwd=root,
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=5,
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return f"{revision}-dirty" if dirty else revision


def _execute(args: argparse.Namespace) -> RunResult | PairedResult:
    if args.command == "replay":
        zone, manifest, config = load_replay_inputs(
            args.map, args.manifest, args.config
        )
        return run_wave(zone, manifest, config)

    zone, scenario = load_scenario(args.scenario, case_id=args.case)
    manifest = generate_workload(zone, scenario, args.seed)
    source_revision = _source_revision()
    runtime = {"python": python_version(), "implementation": python_implementation()}
    policy_ids = (args.policy,) if args.command == "run" else args.policies
    configs = tuple(
        RunConfig(
            policy_id=policy_id,
            routing_seed=args.seed if args.routing_seed is None else args.routing_seed,
            source_revision=source_revision,
            runtime_versions=runtime,
        )
        for policy_id in policy_ids
    )
    if args.command == "run":
        return run_wave(zone, manifest, configs[0])
    return compare_wave(zone, manifest, configs)


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        result = _execute(args)
        write_evidence(result, args.out)
    except (ValueError, OSError, SimulatorUnavailable) as error:
        print(error, file=sys.stderr)
        return 2

    runs = (result,) if isinstance(result, RunResult) else result.runs
    for run in runs:
        metrics = run.evaluation.metrics
        print(
            f"{run.config.policy_id} {metrics.status} "
            f"({metrics.completed_orders}/{metrics.assigned_orders} orders, "
            f"{len(run.evaluation.invariants.issues)} audit issues)"
        )
    print(f"Evidence written to {args.out}")

    if args.command == "replay" and args.expect_events_sha256:
        actual = sha256((args.out / "events.jsonl").read_bytes()).hexdigest()
        if actual != args.expect_events_sha256:
            print(
                f"Replay digest mismatch. Expected {args.expect_events_sha256}, got {actual}.",
                file=sys.stderr,
            )
            return 1
        print(f"Replay digest verified: {actual}")
    return 0 if all(run.evaluation.metrics.valid_for_comparison for run in runs) else 1


if __name__ == "__main__":
    raise SystemExit(main())
