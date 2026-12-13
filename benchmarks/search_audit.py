"""Compare trail weighting and earliest arrival on the same recorded decisions."""

import argparse
import csv
import json
from collections import defaultdict
from dataclasses import replace
from hashlib import file_digest, sha256
from heapq import heappop, heappush
from pathlib import Path

from swarmflow.domain import (
    Decision,
    DecisionContext,
    PolicyId,
    PolicyNotice,
    PolicyTrace,
    RunConfig,
    ZoneMap,
)
from swarmflow.evidence import load_replay_inputs
from swarmflow.forecast import QueueForecast
from swarmflow.metrics import evaluate_wave
from swarmflow.policies import AdaptivePolicy
from swarmflow.simulator import simulate_wave


def earliest_arrival_ms(forecast: QueueForecast) -> int | None:
    """Time-dependent Dijkstra for a fixed FIFO forecast, in simulation time."""
    context = forecast.context
    outgoing = defaultdict(list)
    for edge in context.allowed_edges:
        outgoing[edge.from_node_id].append(edge)

    best = {context.node_id: context.t_ms}
    pending = [(context.t_ms, context.node_id)]
    while pending:
        arrival, node = heappop(pending)
        if arrival != best[node]:
            continue
        if node == context.target_node_id:
            return arrival
        for edge in outgoing[node]:
            # Evaluate the queue at the predicted junction arrival, not at dispatch.
            leg = forecast.estimate(edge, arrival)
            finish = arrival + leg.wait_ms + leg.walk_ms
            if edge.to_node_id not in best or finish < best[edge.to_node_id]:
                best[edge.to_node_id] = finish
                heappush(pending, (finish, edge.to_node_id))
    return None


class SearchAudit:
    """Only the full policy acts. Its accepted moves drive both policy memories."""

    def __init__(self, zone: ZoneMap, config: RunConfig, manifest_digest: str):
        if config.policy_id != PolicyId.SWARM:
            raise ValueError("Select a SwarmFlow (swarm) run for the search audit.")
        self.swarm = AdaptivePolicy(config, zone, manifest_digest=manifest_digest)
        self.control = AdaptivePolicy(
            replace(config, policy_id=PolicyId.SWARM_NO_TRAIL),
            zone,
            manifest_digest=manifest_digest,
        )
        self.rows = []

    def apply_notice(self, notice: PolicyNotice) -> tuple[PolicyTrace, ...]:
        self.control.apply_notice(notice)
        return self.swarm.apply_notice(notice)

    def decide(self, context: DecisionContext) -> Decision:
        chosen = self.swarm.decide(context)
        if chosen.sampling is None:
            return chosen  # A fallback or hold has no sampled ETA to compare.

        control = self.control.decide(context)
        earliest = earliest_arrival_ms(self.swarm.forecast(context))
        eta = chosen.candidates[0].predicted_arrival_ms
        control_eta = control.candidates[0].predicted_arrival_ms
        if (
            earliest is None
            or eta is None
            or control_eta is None
            or min(eta, control_eta) < earliest
        ):
            raise ValueError(f"Inconsistent forecast at {chosen.decision_id}")
        self.rows.append(
            {
                "run_id": context.run_id,
                "decision_id": chosen.decision_id,
                "t_ms": context.t_ms,
                "picker_id": context.picker_id,
                "target_id": context.target_id,
                "candidate_set_changed": {c.edge_ids for c in chosen.candidates}
                != {c.edge_ids for c in control.candidates},
                "winner_changed": chosen.chosen_edge_ids != control.chosen_edge_ids,
                "swarm_arrival_ms": eta,
                "no_trail_arrival_ms": control_eta,
                "earliest_arrival_ms": earliest,
                "search_gap_ms": eta - earliest,
                "trail_delta_ms": eta - control_eta,
            }
        )
        return chosen


def audit_run(folder: Path, output: Path) -> int:
    zone, manifest, config = load_replay_inputs(
        folder / "zone_map.json", folder / "manifest.json", folder / "config.json"
    )
    policy = SearchAudit(zone, config, manifest.manifest_digest)
    trace = simulate_wave(zone, manifest, config, policy)
    if not evaluate_wave(zone, manifest, trace).metrics.valid_for_comparison:
        raise ValueError("The replay did not complete with valid invariants.")
    metadata = json.loads((folder / "run_metadata.json").read_bytes())
    digest = sha256()
    for event in trace.events:
        digest.update(event.to_jsonl())
    with (folder / "events.jsonl").open("rb") as stream:
        if (
            metadata.get("run_id") != trace.run_id
            or metadata.get("events_sha256") != digest.hexdigest()
            or file_digest(stream, "sha256").digest() != digest.digest()
        ):
            raise ValueError(
                "Run did not reproduce. Audit the original build and inputs."
            )
    if not policy.rows:
        raise ValueError("The replay has no sampled decisions to audit.")

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(
            stream, fieldnames=tuple(policy.rows[0]), lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(policy.rows)
    return len(policy.rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--run", required=True, type=Path, help="saved swarm policy directory"
    )
    parser.add_argument("--out", required=True, type=Path, help="new diagnostic CSV")
    args = parser.parse_args()
    try:
        count = audit_run(args.run, args.out)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"Reproduced the event digest and audited {count} decisions in {args.out}")


if __name__ == "__main__":
    main()
