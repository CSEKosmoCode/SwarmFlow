"""Run independent policy sessions, preserving each wave before starting the next."""

import json
import logging
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from functools import partial
from hashlib import file_digest, sha256
from pathlib import Path

from benchmarks.reports import write_reports
from benchmarks.suites import Suite, Workload, prepare_suite, suite_record
from swarmflow import simulator
from swarmflow.domain import EventType, RunConfig, RunStatus, canonical_json_bytes
from swarmflow.evidence import load_replay_inputs, write_evidence
from swarmflow.service import RunResult, SimulatorUnavailable, run_wave, source_revision

logger = logging.getLogger(__name__)


def _diagnostics(run: RunResult) -> dict:
    counts = Counter(event.type for event in run.trace.events)
    queued = {
        event.payload.get("move_token")
        for event in run.trace.events
        if event.type == EventType.GATE_QUEUE
    }
    recommendations = [
        event.payload for event in run.trace.events if event.type == EventType.RECOMMEND
    ]
    alternatives = 0
    detours = []
    for decision in recommendations:
        candidates = decision.get("candidates", ())
        alternatives += max(0, len(candidates) - 1)
        if any(
            route.get("reason") == "SHORTEST_DISTANCE_SEED"
            and route["edge_ids"] != decision["chosen_edge_ids"]
            for route in candidates
        ):
            detours.append(decision["decision_id"])
    return {
        "recommendations": len(recommendations),
        "distinct_alternatives": alternatives,
        "detours": len(detours),
        "first_detour_id": detours[0] if detours else None,
        "stale_fallbacks": counts[EventType.STALE_FALLBACK],
        "queued_cancellations": sum(
            event.type == EventType.GATE_CANCEL
            and event.payload.get("move_token") in queued
            for event in run.trace.events
        ),
        "holds": counts[EventType.HOLD_ALERT],
        "trail_updates": counts[EventType.TRAIL_UPDATE],
    }


def _verify_export(path: Path, run: RunResult) -> str:
    """Read back the exact inputs a reviewer will use, including their digests."""
    inputs = load_replay_inputs(
        path / "zone_map.json", path / "manifest.json", path / "config.json"
    )
    metadata = json.loads((path / "run_metadata.json").read_bytes())
    with (path / "events.jsonl").open("rb") as stream:
        digest = file_digest(stream, "sha256").hexdigest()
    if (
        inputs != (run.zone, run.manifest, run.config)
        or metadata["run_id"] != run.trace.run_id
        or metadata["events_sha256"] != digest
    ):
        raise ValueError(f"Export differs from the simulated wave: {path}")
    return digest


def _run_case(case: Workload, *, output: Path) -> list[dict]:
    manifest = case.manifest
    rows = []
    for settings in case.configs:
        config = RunConfig(**settings)
        folder = (
            Path(manifest.scenario_id) / str(manifest.workload_seed) / config.policy_id
        )
        row = {
            "scenario_id": manifest.scenario_id,
            "workload_seed": manifest.workload_seed,
            "manifest_digest": manifest.manifest_digest,
            "policy_id": config.policy_id,
            "routing_seed": config.routing_seed,
            "config_digest": sha256(canonical_json_bytes(settings)).hexdigest(),
            "evidence": folder.as_posix(),
        }
        rows.append(row)
        try:
            run = run_wave(case.zone, manifest, config)
        except SimulatorUnavailable:
            raise
        except Exception as error:
            # A policy crash has no physical trace. Keep its slot and run its peers.
            logger.exception("Simulation failed for %s", folder)
            row.update(
                status=RunStatus.FAILED,
                valid_for_comparison=False,
                termination_reason=f"{type(error).__name__}: {error}",
                evidence=None,
            )
            continue

        path = output / folder
        write_evidence(run, path)
        if run.manifest != manifest or run.config != config:
            raise ValueError(f"Run inputs differ from the batch plan: {path}")
        row.update(
            run_id=run.trace.run_id,
            events_sha256=_verify_export(path, run),
            invariant_issues=len(run.evaluation.invariants.issues),
            **asdict(run.evaluation.metrics),
            **_diagnostics(run),
        )
    return rows


def _checksums(output: Path) -> None:
    files = sorted(path for path in output.rglob("*") if path.is_file())
    with (output / "checksums.sha256").open("w", encoding="utf-8") as checksums:
        for path in files:
            with path.open("rb") as stream:
                digest = file_digest(stream, "sha256").hexdigest()
            print(f"{digest}  {path.relative_to(output).as_posix()}", file=checksums)


def run_batch(suite: Suite, output: Path, *, plan_only: bool, workers: int) -> int:
    revision = source_revision()
    if workers < 1:
        raise ValueError("Choose at least one worker.")
    if not plan_only and not callable(getattr(simulator, "simulate_wave", None)):
        raise SimulatorUnavailable("Batch execution requires the A04 order loop.")
    if not plan_only and suite == Suite.HELD_OUT:
        if not revision or revision.endswith("-dirty"):
            raise ValueError(
                "Held-out runs require a clean Git revision. Use --plan-only to preview."
            )
        if sys.version_info[:2] != (3, 12):
            raise ValueError(
                "Use the project's Python 3.12 environment for held-out runs."
            )

    workloads = prepare_suite(suite, revision)
    plan = suite_record(suite, workloads)
    output.mkdir(parents=True, exist_ok=False)
    (output / "plan.json").write_bytes(canonical_json_bytes(plan) + b"\n")
    print(f"{suite}: {len(workloads)} workloads, {plan['planned_runs']} planned waves")
    if plan_only:
        print(f"Plan written to {output}. No simulations executed.")
        return 0

    # Only independent workloads run in parallel. map preserves suite order.
    execute = partial(_run_case, output=output)
    if workers == 1:
        groups = list(map(execute, workloads))
    else:
        with ProcessPoolExecutor(max_workers=min(workers, len(workloads))) as pool:
            groups = list(pool.map(execute, workloads))

    rows = [row for group in groups for row in group]
    valid = sum(row["valid_for_comparison"] for row in rows)
    write_reports(output, rows)
    _checksums(output)
    print(
        f"{valid}/{len(rows)} waves valid for comparison. Evidence written to {output}"
    )
    return 0 if valid == len(rows) else 1
