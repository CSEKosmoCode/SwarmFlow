"""Run, compare, replay, or benchmark synthetic warehouse scenarios."""

import argparse
import sys
from collections.abc import Sequence
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

from benchmarks.batch import run_batch
from benchmarks.suites import Suite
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

    batch = commands.add_parser(
        "batch", help="evaluate a versioned suite on paired workloads"
    )
    batch.add_argument("--suite", type=Suite, choices=tuple(Suite), required=True)
    batch.add_argument(
        "--out", type=Path, required=True, help="fresh evidence directory"
    )
    batch.add_argument(
        "--workers", type=int, default=1, help="parallel workloads (default: 1)"
    )
    batch.add_argument(
        "--commitment-horizon-ms",
        type=int,
        help="development only, set the forecast horizon for both SwarmFlow variants",
    )
    batch.add_argument(
        "--plan-only",
        action="store_true",
        help="save workload digests and configs without running waves",
    )
    return parser


def _execute(args: argparse.Namespace) -> RunResult | PairedResult:
    if args.command == "replay":
        zone, manifest, config = load_replay_inputs(
            args.map, args.manifest, args.config
        )
        # A replay describes the build that actually executed it.
        return run_wave(
            zone, manifest, replace(config, source_revision=None, runtime_versions={})
        )

    zone, scenario = load_scenario(args.scenario, case_id=args.case)
    manifest = generate_workload(zone, scenario, args.seed)
    policy_ids = (args.policy,) if args.command == "run" else args.policies
    configs = tuple(
        RunConfig(
            policy_id=policy_id,
            routing_seed=args.seed if args.routing_seed is None else args.routing_seed,
        )
        for policy_id in policy_ids
    )
    if args.command == "run":
        return run_wave(zone, manifest, configs[0])
    return compare_wave(zone, manifest, configs)


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "batch":
            return run_batch(
                args.suite,
                args.out,
                plan_only=args.plan_only,
                workers=args.workers,
                commitment_horizon_ms=args.commitment_horizon_ms,
            )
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
