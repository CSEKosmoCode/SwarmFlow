"""Deterministic search over the permitted directed edges of a zone."""

from collections import defaultdict
from collections.abc import Iterable
from heapq import heappop, heappush

from swarmflow.domain import DirectedEdge


def shortest_path(
    edges: Iterable[DirectedEdge], source_node_id: str, target_node_id: str
) -> tuple[DirectedEdge, ...] | None:
    """Return the shortest-distance path, breaking ties by edge-ID sequence.

    Edge lengths are positive. An empty path means the source is already at the
    target. None means the target is unreachable.
    """
    adjacency: dict[str, list[DirectedEdge]] = defaultdict(list)
    edges_by_id: dict[str, DirectedEdge] = {}
    for edge in edges:
        adjacency[edge.from_node_id].append(edge)
        edges_by_id[edge.edge_id] = edge

    start: tuple[int, tuple[str, ...]] = (0, ())
    best = {source_node_id: start}
    queue = [(*start, source_node_id)]

    while queue:
        distance_mm, edge_ids, node_id = heappop(queue)
        if best[node_id] != (distance_mm, edge_ids):
            continue
        if node_id == target_node_id:
            return tuple(edges_by_id[edge_id] for edge_id in edge_ids)

        for edge in adjacency[node_id]:
            next_node_id = edge.to_node_id
            candidate = (distance_mm + edge.length_mm, (*edge_ids, edge.edge_id))
            previous = best.get(next_node_id)
            if previous is None or candidate < previous:
                best[next_node_id] = candidate
                heappush(queue, (*candidate, next_node_id))

    return None
