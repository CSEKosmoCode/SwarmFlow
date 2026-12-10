from collections.abc import Collection

import pytest

from swarmflow.domain import (
    DecisionContext,
    DirectedEdge,
    GateObservation,
    GateSpec,
    Node,
    ObservationSnapshot,
    ObservedSlot,
    PickPoint,
    ZoneMap,
)

FORK_ROUTES = {
    "direct": ("j-t",),
    "bypass": ("j-east", "east-north", "north-t"),
}


@pytest.fixture
def fork_zone() -> ZoneMap:
    """Routing test map using the directed edges and gate IDs from A01."""
    edges = tuple(
        DirectedEdge(
            edge_id=edge_id,
            from_node_id=source,
            to_node_id=target,
            length_mm=length_mm,
            gate_id=gate_id,
        )
        for edge_id, source, target, length_mm, gate_id in (
            ("j-t", "J", "T", 24_000, "gate-direct"),
            ("t-j", "T", "J", 24_000, "gate-direct"),
            ("j-east", "J", "EAST", 6_000, "gate-bypass-south"),
            ("east-north", "EAST", "NORTH", 24_000, "gate-bypass-middle"),
            ("north-t", "NORTH", "T", 6_000, "gate-bypass-north"),
        )
    )
    return ZoneMap(
        map_id="fork_demo",
        graph_digest="example-map-digest",
        nodes=(
            Node(node_id="J", x_mm=0, y_mm=0),
            Node(node_id="EAST", x_mm=0, y_mm=6_000),
            Node(node_id="NORTH", x_mm=24_000, y_mm=6_000),
            Node(node_id="T", x_mm=24_000, y_mm=0),
        ),
        edges=edges,
        gates=tuple(
            GateSpec(gate_id=gate_id, capacity=1)
            for gate_id in sorted({edge.gate_id for edge in edges})
        ),
        pick_points=(PickPoint(pick_point_id="T", node_id="T"),),
        packing_node_id="J",
    )


@pytest.fixture
def make_fork_context(fork_zone):
    def make_context(
        *,
        t_ms: int = 0,
        direct_wait_ms: int = 0,
        closed_routes: Collection[str] = (),
        active_route: str | None = None,
    ) -> DecisionContext:
        closed_edges = set()
        if "direct" in closed_routes:
            closed_edges.update(("j-t", "t-j"))
        if "bypass" in closed_routes:
            closed_edges.add("j-east")
        direct_slots = ()
        if direct_wait_ms:
            direct_slots = (
                ObservedSlot(
                    move_token="other-move", estimated_finish_ms=t_ms + direct_wait_ms
                ),
            )
        snapshot = ObservationSnapshot(
            snapshot_id="snapshot-001",
            observed_at_ms=t_ms,
            delivered_at_ms=t_ms,
            gates=(GateObservation(gate_id="gate-direct", active_slots=direct_slots),),
        )
        return DecisionContext(
            run_id="fork-example",
            request_id="req-001",
            t_ms=t_ms,
            picker_id="P01",
            decision_ordinal=1,
            order_id="o-001",
            line_index=0,
            node_id="J",
            target_id="T",
            target_node_id="T",
            speed_mm_per_s=1_000,
            map_id=fork_zone.map_id,
            graph_digest=fork_zone.graph_digest,
            topology_revision=int(bool(closed_edges)),
            allowed_edges=tuple(
                edge for edge in fork_zone.edges if edge.edge_id not in closed_edges
            ),
            gates=fork_zone.gates,
            active_route_edge_ids=FORK_ROUTES[active_route] if active_route else (),
            snapshot=snapshot,
        )

    return make_context
