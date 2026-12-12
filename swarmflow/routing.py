"""Deterministic search over the permitted directed edges of a zone."""

from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from functools import lru_cache
from heapq import heappop, heappush
from types import MappingProxyType

from swarmflow.domain import DecisionContext, DirectedEdge, traversal_time_ms


def shortest_path(
    edges: Iterable[DirectedEdge],
    source_node_id: str,
    target_node_id: str,
    *,
    edge_cost: Callable[[DirectedEdge], int] | None = None,
) -> tuple[DirectedEdge, ...] | None:
    """Minimize a fixed edge cost, then distance and the edge-ID sequence.

    Edge lengths are positive. An empty path means the source is already at the
    target. None means the target is unreachable.
    """
    adjacency: dict[str, list[DirectedEdge]] = defaultdict(list)
    edges_by_id: dict[str, DirectedEdge] = {}
    for edge in edges:
        adjacency[edge.from_node_id].append(edge)
        edges_by_id[edge.edge_id] = edge

    start: tuple[int, int, tuple[str, ...]] = (0, 0, ())
    best = {source_node_id: start}
    queue = [(*start, source_node_id)]

    while queue:
        cost, distance_mm, edge_ids, node_id = heappop(queue)
        if best[node_id] != (cost, distance_mm, edge_ids):
            continue
        if node_id == target_node_id:
            return tuple(edges_by_id[edge_id] for edge_id in edge_ids)

        for edge in adjacency[node_id]:
            next_node_id = edge.to_node_id
            candidate = (
                cost + (edge_cost(edge) if edge_cost else edge.length_mm),
                distance_mm + edge.length_mm,
                (*edge_ids, edge.edge_id),
            )
            previous = best.get(next_node_id)
            if previous is None or candidate < previous:
                best[next_node_id] = candidate
                heappush(queue, (*candidate, next_node_id))

    return None


def active_suffix(context: DecisionContext) -> tuple[DirectedEdge, ...] | None:
    """Resolve the existing route only when it still reaches the current target."""
    allowed = {edge.edge_id: edge for edge in context.allowed_edges}
    node = context.node_id
    visited = {node}
    path = []
    for edge_id in context.active_route_edge_ids:
        edge = allowed.get(edge_id)
        if edge is None or edge.from_node_id != node or edge.to_node_id in visited:
            return None
        path.append(edge)
        node = edge.to_node_id
        visited.add(node)
    return tuple(path) if path and node == context.target_node_id else None


@lru_cache(maxsize=256)
def free_flow_to_target(
    edges: tuple[DirectedEdge, ...], target: str, speed_mm_per_s: int
) -> Mapping[str, int]:
    """Return free-flow lower bounds from every reachable node on this open graph."""
    incoming: dict[str, list[DirectedEdge]] = defaultdict(list)
    for edge in edges:
        incoming[edge.to_node_id].append(edge)
    best = {target: 0}
    queue = [(0, target)]
    while queue:
        cost, node = heappop(queue)
        if cost != best[node]:
            continue
        for edge in incoming[node]:
            duration = cost + traversal_time_ms(edge.length_mm, speed_mm_per_s)
            earlier = best.get(edge.from_node_id)
            if earlier is None or duration < earlier:
                best[edge.from_node_id] = duration
                heappush(queue, (duration, edge.from_node_id))
    return MappingProxyType(best)
