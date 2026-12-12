"""Delivered passage learning and bounded, reproducible ant routes."""

from collections import defaultdict
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from hashlib import sha256
from random import Random

from swarmflow.domain import (
    DecisionContext,
    DirectedEdge,
    EventType,
    PolicyTrace,
    SnapshotDelivered,
    canonical_json_bytes,
)
from swarmflow.policy_defaults import PolicyDefaults
from swarmflow.routing import free_flow_to_target


@dataclass(frozen=True, slots=True)
class TrailScore:
    score: float
    t_ms: int
    samples: int


class TrailMemory:
    """Scores are isolated by run, directed edge and next target."""

    def __init__(self, defaults: PolicyDefaults) -> None:
        self._defaults = defaults
        self._scores: dict[tuple[str, str], TrailScore] = {}
        self._completed: set[str] = set()

    def score(self, edge_id: str, target_id: str, t_ms: int) -> float:
        entry = self._scores.get(
            (edge_id, target_id), TrailScore(self._defaults.trail_initial, 0, 0)
        )
        elapsed = t_ms - entry.t_ms
        if elapsed < 0:
            raise ValueError(
                "Trail scoring requires time at or after the last delivery."
            )
        floor = self._defaults.trail_floor
        return floor + (entry.score - floor) * 2 ** (
            -elapsed / self._defaults.trail_half_life_ms
        )

    def observe(self, notice: SnapshotDelivered) -> tuple[PolicyTrace, ...]:
        traces = []
        ordered = sorted(
            notice.passages,
            key=lambda passage: (passage.exit_ms, passage.completion_id),
        )
        for passage in ordered:
            if passage.completion_id in self._completed or not (
                0
                <= passage.queue_arrival_ms
                <= passage.entry_ms
                < passage.exit_ms
                <= passage.observed_at_ms
                <= passage.delivered_at_ms
            ):
                continue
            key = (passage.edge_id, passage.target_id)
            previous = self._scores.get(key)
            if previous is not None and passage.delivered_at_ms < previous.t_ms:
                continue
            self._completed.add(passage.completion_id)
            # In the simulator a gate traversal has a fixed duration once it starts.
            walk_ms = passage.exit_ms - passage.entry_ms
            observed_ms = passage.exit_ms - passage.queue_arrival_ms
            reward = walk_ms / observed_ms
            decayed = self.score(*key, passage.delivered_at_ms)
            score = min(
                self._defaults.trail_maximum,
                decayed + self._defaults.trail_reward_scale * reward,
            )
            samples = 1 if previous is None else previous.samples + 1
            self._scores[key] = TrailScore(score, passage.delivered_at_ms, samples)
            traces.append(
                PolicyTrace(
                    type=EventType.TRAIL_UPDATE,
                    payload={
                        "completion_id": passage.completion_id,
                        "move_token": passage.move_token,
                        "edge_id": passage.edge_id,
                        "gate_id": passage.gate_id,
                        "target_id": passage.target_id,
                        "snapshot_id": notice.snapshot.snapshot_id,
                        "observed_at_ms": passage.observed_at_ms,
                        "delivered_at_ms": passage.delivered_at_ms,
                        "observed_ms": observed_ms,
                        "reward": reward,
                        "score_before": decayed,
                        "score_after": score,
                        "sample_count": samples,
                    },
                )
            )
        return tuple(traces)


def sample_routes(
    context: DecisionContext,
    *,
    workload_key: str,
    routing_seed: int,
    defaults: PolicyDefaults,
    duration: Callable[[DirectedEdge, int], int],
    score: Callable[[DirectedEdge], float],
) -> Iterator[tuple[DirectedEdge, ...]]:
    """Yield completed attempts in draw order, using the same RNG keys for ablations."""
    edges = tuple(sorted(context.allowed_edges, key=lambda edge: edge.edge_id))
    remaining = free_flow_to_target(
        edges, context.target_node_id, context.speed_mm_per_s
    )
    adjacency: dict[str, list[DirectedEdge]] = defaultdict(list)
    nodes = {context.node_id, context.target_node_id}
    for edge in edges:
        nodes.update((edge.from_node_id, edge.to_node_id))
        if edge.to_node_id in remaining:
            adjacency[edge.from_node_id].append(edge)
    hop_limit = min(len(nodes) - 1, defaults.ant_max_hops)

    for index in range(defaults.ant_attempts):
        seed_key = (
            workload_key,
            routing_seed,
            context.picker_id,
            context.decision_ordinal,
            index,
        )
        seed = int.from_bytes(sha256(canonical_json_bytes(seed_key)).digest())
        rng = Random(seed)
        node = context.node_id
        arrival = context.t_ms
        visited = {node}
        path: list[DirectedEdge] = []
        for _ in range(hop_limit):
            eligible = [
                edge for edge in adjacency[node] if edge.to_node_id not in visited
            ]
            if not eligible:
                break
            times = [duration(edge, arrival) for edge in eligible]
            weights = [
                score(edge) / max(1, elapsed + remaining[edge.to_node_id])
                for edge, elapsed in zip(eligible, times, strict=True)
            ]
            choice = rng.choices(range(len(eligible)), weights=weights)[0]
            edge = eligible[choice]
            path.append(edge)
            arrival += times[choice]
            node = edge.to_node_id
            if node == context.target_node_id:
                yield tuple(path)
                break
            visited.add(node)
