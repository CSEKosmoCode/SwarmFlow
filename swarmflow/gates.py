"""Physical gate admission, queueing, and traversal for a single simulation."""

from collections import deque
from dataclasses import dataclass, field
from enum import StrEnum

from swarmflow.domain import (
    DirectedEdge,
    GateObservation,
    InitialTraversal,
    ObservedSlot,
    ObservedWaiter,
    TopologyAction,
    TopologyChange,
    ZoneMap,
    traversal_time_ms,
)


class GateRejection(StrEnum):
    UNKNOWN_EDGE = "UNKNOWN_EDGE"
    WRONG_DIRECTION = "WRONG_DIRECTION"
    EDGE_CLOSED = "EDGE_CLOSED"
    FUTURE_TOPOLOGY = "FUTURE_TOPOLOGY"
    PICKER_BUSY = "PICKER_BUSY"
    WATCHDOG = "WATCHDOG"


@dataclass(frozen=True, slots=True, kw_only=True)
class GateRequest:
    move_token: str
    picker_id: str
    order_id: str
    edge_id: str
    node_id: str
    speed_mm_per_s: int
    line_index: int | None = None
    decision_id: str | None = None
    route_version: int = 1
    topology_revision: int = 0
    target_id: str | None = None

    def __post_init__(self) -> None:
        if type(self.speed_mm_per_s) is not int or self.speed_mm_per_s <= 0:
            raise ValueError("speed_mm_per_s must be a positive integer")
        if type(self.topology_revision) is not int or self.topology_revision < 0:
            raise ValueError("topology_revision must be a nonnegative integer")


@dataclass(frozen=True, slots=True)
class GateArrival:
    request: GateRequest
    edge: DirectedEdge | None
    arrived_at_ms: int
    request_seq: int


@dataclass(frozen=True, slots=True)
class GateQueued:
    arrival: GateArrival


@dataclass(frozen=True, slots=True)
class GateCancelled:
    arrival: GateArrival
    reason: GateRejection


@dataclass(frozen=True, slots=True)
class GateTraversal:
    move_token: str
    edge: DirectedEdge
    entry_ms: int | None
    exit_ms: int
    arrival: GateArrival | None = None


type GateUpdate = GateQueued | GateCancelled | GateTraversal


@dataclass(slots=True)
class _Gate:
    capacity: int
    occupied: int = 0
    waiting: deque[GateArrival] = field(default_factory=deque)


class GateNetwork:
    """Own one FIFO queue and one capacity count per physical gate."""

    def __init__(self, zone: ZoneMap) -> None:
        self._edges = {edge.edge_id: edge for edge in zone.edges}
        self._gates = {
            spec.gate_id: _Gate(spec.capacity)
            for spec in sorted(zone.gates, key=lambda spec: spec.gate_id)
        }
        # Most gates are idle at a heartbeat. Their immutable records can be reused.
        self._empty = {
            gate_id: GateObservation(gate_id=gate_id) for gate_id in self._gates
        }
        self._active: dict[str, GateTraversal] = {}
        self._busy_pickers: set[str] = set()
        self._used_tokens: set[str] = set()
        self._closed_edges: set[str] = set()
        self._topology_revision = 0
        self._request_seq = 0
        self._last_ms: int | None = None

    @property
    def topology_revision(self) -> int:
        return self._topology_revision

    @property
    def allowed_edges(self) -> tuple[DirectedEdge, ...]:
        return tuple(
            edge
            for edge in self._edges.values()
            if edge.edge_id not in self._closed_edges
        )

    @property
    def last_exit_ms(self) -> int | None:
        return max(
            (traversal.exit_ms for traversal in self._active.values()), default=None
        )

    def observe(self) -> tuple[GateObservation, ...]:
        """Copy only the gate information permitted in a public snapshot."""
        occupied: dict[str, list[ObservedSlot]] = {}
        for traversal in self._active.values():
            occupied.setdefault(traversal.edge.gate_id, []).append(
                ObservedSlot(
                    move_token=traversal.move_token,
                    estimated_finish_ms=traversal.exit_ms,
                )
            )
        return tuple(
            GateObservation(
                gate_id=gate_id,
                active_slots=tuple(
                    sorted(occupied.get(gate_id, ()), key=lambda slot: slot.move_token)
                ),
                waiters=tuple(
                    ObservedWaiter(
                        edge_id=arrival.request.edge_id,
                        move_token=arrival.request.move_token,
                        nominal_traversal_ms=traversal_time_ms(
                            self._edges[arrival.request.edge_id].length_mm,
                            arrival.request.speed_mm_per_s,
                        ),
                    )
                    for arrival in gate.waiting
                ),
            )
            if gate.waiting or gate.occupied
            else self._empty[gate_id]
            for gate_id, gate in self._gates.items()
        )

    def apply_topology(self, change: TopologyChange) -> int:
        edges = set(change.edge_ids)
        if not edges or not edges <= self._edges.keys():
            raise ValueError("Topology changes require known directed edge IDs")
        action = TopologyAction(change.action)
        self._advance(change.t_ms)
        if action is TopologyAction.CLOSE:
            self._closed_edges.update(edges)
        else:
            self._closed_edges.difference_update(edges)
        self._topology_revision += 1
        return self._topology_revision

    def seed_traversal(self, initial: InitialTraversal) -> GateTraversal:
        if self._last_ms is not None:
            raise ValueError(
                "Initial traversals must be seeded before the clock starts"
            )
        if type(initial.remaining_ms) is not int or initial.remaining_ms <= 0:
            raise ValueError("Initial traversals need a positive remaining time")
        edge = self._edges.get(initial.edge_id)
        if edge is None:
            raise ValueError(f"Unknown initial edge {initial.edge_id!r}")
        gate = self._gates[edge.gate_id]
        if gate.occupied >= gate.capacity:
            raise ValueError(f"Initial occupancy exceeds capacity at {edge.gate_id}")
        self._claim_token(initial.move_token)
        traversal = GateTraversal(initial.move_token, edge, None, initial.remaining_ms)
        self._active[initial.move_token] = traversal
        gate.occupied += 1
        return traversal

    def submit(self, request: GateRequest, *, t_ms: int) -> GateUpdate:
        self._advance(t_ms)
        self._claim_token(request.move_token)
        self._request_seq += 1
        edge = self._edges.get(request.edge_id)
        arrival = GateArrival(request, edge, t_ms, self._request_seq)
        if edge is None:
            return GateCancelled(arrival, GateRejection.UNKNOWN_EDGE)
        if edge.from_node_id != request.node_id:
            return GateCancelled(arrival, GateRejection.WRONG_DIRECTION)
        if request.topology_revision > self.topology_revision:
            return GateCancelled(arrival, GateRejection.FUTURE_TOPOLOGY)
        # A past revision can still enter an edge that is open under current control.
        if edge.edge_id in self._closed_edges:
            return GateCancelled(arrival, GateRejection.EDGE_CLOSED)
        if request.picker_id in self._busy_pickers:
            return GateCancelled(arrival, GateRejection.PICKER_BUSY)

        gate = self._gates[edge.gate_id]
        self._busy_pickers.add(request.picker_id)
        if gate.waiting or gate.occupied >= gate.capacity:
            gate.waiting.append(arrival)
            return GateQueued(arrival)
        return self._admit(gate, arrival, t_ms)

    def finish(self, move_token: str, *, t_ms: int) -> GateTraversal:
        traversal = self._active.get(move_token)
        if traversal is None or traversal.exit_ms != t_ms:
            raise ValueError(f"Move {move_token!r} has no exit scheduled at {t_ms} ms")
        self._advance(t_ms)
        del self._active[move_token]
        self._gates[traversal.edge.gate_id].occupied -= 1
        if traversal.arrival is not None:
            self._busy_pickers.remove(traversal.arrival.request.picker_id)
        return traversal

    def process_waiting(
        self, *, t_ms: int
    ) -> tuple[GateCancelled | GateTraversal, ...]:
        """Apply queued cancellations, then admit earlier requests in FIFO order."""
        self._advance(t_ms)
        outcomes: list[GateCancelled | GateTraversal] = []
        for gate in self._gates.values():
            if not gate.waiting:
                continue
            still_waiting: deque[GateArrival] = deque()
            for arrival in gate.waiting:
                if arrival.request.edge_id in self._closed_edges:
                    self._busy_pickers.remove(arrival.request.picker_id)
                    outcomes.append(GateCancelled(arrival, GateRejection.EDGE_CLOSED))
                else:
                    still_waiting.append(arrival)
            gate.waiting = still_waiting

        for gate in self._gates.values():
            while (
                gate.waiting
                and gate.occupied < gate.capacity
                and gate.waiting[0].arrived_at_ms < t_ms
            ):
                outcomes.append(self._admit(gate, gate.waiting.popleft(), t_ms))
        return tuple(outcomes)

    def cancel_waiting(self, *, t_ms: int) -> tuple[GateCancelled, ...]:
        """Close the remaining queue intervals at the wave's cutoff."""
        self._advance(t_ms)
        cancellations = []
        for gate in self._gates.values():
            while gate.waiting:
                arrival = gate.waiting.popleft()
                self._busy_pickers.remove(arrival.request.picker_id)
                cancellations.append(GateCancelled(arrival, GateRejection.WATCHDOG))
        return tuple(cancellations)

    def _admit(self, gate: _Gate, arrival: GateArrival, t_ms: int) -> GateTraversal:
        edge = arrival.edge
        assert edge is not None  # Only known directed edges are queued or admitted.
        request = arrival.request
        exit_ms = t_ms + traversal_time_ms(edge.length_mm, request.speed_mm_per_s)
        traversal = GateTraversal(request.move_token, edge, t_ms, exit_ms, arrival)
        self._active[request.move_token] = traversal
        gate.occupied += 1
        return traversal

    def _advance(self, t_ms: int) -> None:
        if type(t_ms) is not int or t_ms < 0:
            raise ValueError("Gate time must be a nonnegative integer")
        if self._last_ms is not None and t_ms < self._last_ms:
            raise ValueError("Gate time cannot move backwards")
        self._last_ms = t_ms

    def _claim_token(self, move_token: str) -> None:
        if not move_token or move_token in self._used_tokens:
            raise ValueError(f"Move token must be nonempty and unique: {move_token!r}")
        self._used_tokens.add(move_token)
