"""Audit an ordered simulator trace and collect the physical facts for metrics."""

from collections import Counter, deque
from dataclasses import dataclass

from swarmflow.domain import (
    DirectedEdge,
    Event,
    EventType,
    OrderSpec,
    ResponseAction,
    RunStatus,
    TopologyAction,
    WaveTrace,
    WorkloadManifest,
    ZoneMap,
    traversal_time_ms,
)


@dataclass(frozen=True, slots=True)
class TraceIssue:
    code: str
    message: str
    event_seq: int | None = None


@dataclass(frozen=True, slots=True)
class InvariantReport:
    issues: tuple[TraceIssue, ...]

    @property
    def passed(self) -> bool:
        return not self.issues


@dataclass(frozen=True, slots=True, kw_only=True)
class OrderSummary:
    order_id: str
    picker_id: str
    status: RunStatus
    release_at_ms: int | None
    dispatch_at_ms: int | None
    return_at_ms: int | None
    cycle_ms: int | None
    queue_wait_ms: int
    hold_ms: int
    distance_mm: int


@dataclass(frozen=True, slots=True)
class TraceAudit:
    orders: tuple[OrderSummary, ...]
    invariants: InvariantReport
    observed_through_ms: int | None
    termination_reason: str | None


@dataclass(slots=True)
class _Order:
    spec: OrderSpec
    node_id: str
    release_at_ms: int | None = None
    dispatch_at_ms: int | None = None
    return_at_ms: int | None = None
    line_index: int = 0
    service_started_ms: int | None = None
    hold_started_ms: int | None = None
    move_token: str | None = None
    queue_wait_ms: int = 0
    hold_ms: int = 0
    distance_mm: int = 0

    def end_hold(self, t_ms: int) -> None:
        if self.hold_started_ms is not None:
            self.hold_ms += t_ms - self.hold_started_ms
            self.hold_started_ms = None

    def summary(self, wave_status: RunStatus) -> OrderSummary:
        cycle_ms = None
        status = (
            RunStatus.FAILED
            if wave_status == RunStatus.FAILED
            else RunStatus.INCOMPLETE
        )
        if self.return_at_ms is not None and self.dispatch_at_ms is not None:
            status = RunStatus.COMPLETED
            cycle_ms = self.return_at_ms - self.dispatch_at_ms
        return OrderSummary(
            order_id=self.spec.order_id,
            picker_id=self.spec.picker_id,
            status=status,
            release_at_ms=self.release_at_ms,
            dispatch_at_ms=self.dispatch_at_ms,
            return_at_ms=self.return_at_ms,
            cycle_ms=cycle_ms,
            queue_wait_ms=self.queue_wait_ms,
            hold_ms=self.hold_ms,
            distance_mm=self.distance_mm,
        )


@dataclass(slots=True)
class _Move:
    order: _Order
    edge: DirectedEdge
    request_at_ms: int
    queued: bool = False
    entry_at_ms: int | None = None


class _InvalidEvent(ValueError):
    pass


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise _InvalidEvent(message)


def _text(event: Event, name: str) -> str:
    value = event.payload.get(name)
    if not isinstance(value, str) or not value:
        raise _InvalidEvent(f"{name} must be a nonempty string")
    return value


def _integer(event: Event, name: str) -> int:
    value = event.payload.get(name)
    if type(value) is not int:
        raise _InvalidEvent(f"{name} must be an integer")
    return value


class _Audit:
    def __init__(self, zone: ZoneMap, manifest: WorkloadManifest, trace: WaveTrace):
        self.trace = trace
        self.packing = zone.packing_node_id
        self.orders = {
            spec.order_id: _Order(spec, self.packing) for spec in manifest.orders
        }
        self.picker_speeds = {
            picker.picker_id: picker.speed_mm_per_s for picker in manifest.pickers
        }
        self.pick_nodes = {
            point.pick_point_id: point.node_id for point in zone.pick_points
        }
        self.edges = {edge.edge_id: edge for edge in zone.edges}
        self.capacities = {gate.gate_id: gate.capacity for gate in zone.gates}
        self.active_orders: dict[str, str] = {}
        self.moves: dict[str, _Move] = {}
        self.initial_moves: dict[str, tuple[DirectedEdge, int]] = {}
        self.used_tokens: set[str] = set()
        self.pending_exits: dict[str, Event] = {}
        self.observed_exits: dict[str, Event] = {}
        self.snapshot: Event | None = None
        self.completions: set[str] = set()
        self.delivered: dict[str, Event] = {}
        self.occupancy: Counter[str] = Counter()
        self.closed_edges: set[str] = set()
        self.admitted_now: set[str] = set()
        self.pending_controls = deque(manifest.topology_changes)
        self.issues: list[TraceIssue] = []
        self.last_event: Event | None = None
        self.ended_at_ms: int | None = None
        self.termination_reason: str | None = None

        if manifest.map_digest != zone.graph_digest:
            self.issues.append(
                TraceIssue("MAP_MISMATCH", "Manifest and map digests differ")
            )
        for initial in manifest.initial_traversals:
            edge = self.edges.get(initial.edge_id)
            if edge is None or edge.gate_id not in self.capacities:
                self.issues.append(
                    TraceIssue(
                        "INITIAL_EDGE", f"Unknown initial edge {initial.edge_id}"
                    )
                )
                continue
            if initial.move_token in self.used_tokens:
                self.issues.append(
                    TraceIssue(
                        "INITIAL_TOKEN", f"Repeated initial token {initial.move_token}"
                    )
                )
                continue
            self.initial_moves[initial.move_token] = (edge, initial.remaining_ms)
            self.used_tokens.add(initial.move_token)
            self.occupancy[edge.gate_id] += 1
            if self.occupancy[edge.gate_id] > self.capacities[edge.gate_id]:
                self.issues.append(
                    TraceIssue(
                        "INITIAL_CAPACITY",
                        f"Initial occupancy exceeds {edge.gate_id} capacity",
                    )
                )

    def order(self, event: Event) -> _Order:
        order_id = _text(event, "order_id")
        order = self.orders.get(order_id)
        if order is None:
            raise _InvalidEvent(f"Unknown order {order_id}")
        _require(
            _text(event, "picker_id") == order.spec.picker_id,
            "Picker differs from the manifest assignment",
        )
        return order

    def active_order(self, event: Event) -> _Order:
        order = self.order(event)
        _require(
            order.dispatch_at_ms is not None and order.return_at_ms is None,
            "Order must be dispatched and active",
        )
        return order

    def lifecycle(self, event: Event) -> None:
        order = self.order(event)
        if event.type is EventType.ORDER_RELEASE:
            _require(order.release_at_ms is None, "Order was released twice")
            _require(
                event.t_ms == order.spec.release_at_ms,
                "Release time differs from the manifest",
            )
            order.release_at_ms = event.t_ms
        elif event.type is EventType.ORDER_DISPATCH:
            _require(
                order.release_at_ms is not None and order.dispatch_at_ms is None,
                "Dispatch requires a released order",
            )
            _require(
                order.spec.picker_id not in self.active_orders,
                "Picker already has an active order",
            )
            order.dispatch_at_ms = event.t_ms
            self.active_orders[order.spec.picker_id] = order.spec.order_id
        else:
            _require(
                order.dispatch_at_ms is not None and order.return_at_ms is None,
                "Return requires an active order",
            )
            _require(
                order.move_token is None and order.node_id == self.packing,
                "Order must return to packing",
            )
            _require(
                order.line_index == len(order.spec.lines),
                "Return requires completion of every pick line",
            )
            order.end_hold(event.t_ms)
            order.return_at_ms = event.t_ms
            del self.active_orders[order.spec.picker_id]

    def service(self, event: Event) -> None:
        order = self.active_order(event)
        index = _integer(event, "line_index")
        _require(
            index == order.line_index and index < len(order.spec.lines),
            "Service is out of line order",
        )
        line = order.spec.lines[index]
        _require(
            _text(event, "pick_point_id") == line.pick_point_id,
            "Service target differs from the manifest",
        )
        _require(
            order.node_id == self.pick_nodes.get(line.pick_point_id),
            "Picker must be at the pick point",
        )
        _require(
            order.move_token is None and order.hold_started_ms is None,
            "Service overlaps a move or hold",
        )
        if event.type is EventType.SERVICE_START:
            _require(
                order.service_started_ms is None,
                "Service already started for this line",
            )
            order.service_started_ms = event.t_ms
        else:
            if (
                order.service_started_ms is None
                or event.t_ms - order.service_started_ms != line.service_ms
            ):
                raise _InvalidEvent(
                    "Service completion does not match the manifest duration"
                )
            order.line_index += 1
            order.service_started_ms = None

    def topology(self, event: Event) -> None:
        edges = event.payload.get("edge_ids")
        if (
            not isinstance(edges, tuple)
            or not edges
            or any(
                not isinstance(edge, str) or edge not in self.edges for edge in edges
            )
        ):
            raise _InvalidEvent("Topology change needs known directed edge IDs")
        if not self.pending_controls:
            raise _InvalidEvent("Topology change is absent from the manifest")
        expected = self.pending_controls[0]
        action = (
            TopologyAction.CLOSE
            if event.type is EventType.CLOSURE
            else TopologyAction.REOPEN
        )
        _require(
            event.t_ms == expected.t_ms
            and action == expected.action
            and set(edges) == set(expected.edge_ids),
            "Topology change differs from the next manifest control",
        )
        if event.type is EventType.CLOSURE:
            _require(
                self.admitted_now.isdisjoint(edges),
                "Closure must precede admissions at the same time",
            )
            self.closed_edges.update(edges)
        else:
            self.closed_edges.difference_update(edges)
        self.pending_controls.popleft()

    def request(self, event: Event, token: str, edge: DirectedEdge) -> None:
        order = self.active_order(event)
        _require(token not in self.used_tokens, "Move token was already requested")
        _require(order.move_token is None, "Order already has a pending or active move")
        _require(
            order.service_started_ms is None and order.hold_started_ms is None,
            "Move overlaps service or hold",
        )
        _require(
            edge.from_node_id == order.node_id,
            "Directed edge does not start at the picker's node",
        )
        order.move_token = token
        self.moves[token] = _Move(order, edge, event.t_ms)
        self.used_tokens.add(token)

    def gate(self, event: Event) -> None:
        token = _text(event, "move_token")
        edge = self.edges.get(_text(event, "edge_id"))
        if (
            edge is None
            or _text(event, "gate_id") != edge.gate_id
            or edge.gate_id not in self.capacities
        ):
            raise _InvalidEvent("Gate and directed edge must match the map")
        if event.type is EventType.GATE_REQUEST:
            self.request(event, token, edge)
            return

        if event.type is EventType.GATE_EXIT and token in self.initial_moves:
            initial_edge, exit_at_ms = self.initial_moves[token]
            _require(
                edge == initial_edge and event.t_ms == exit_at_ms,
                "Initial traversal exit differs from the manifest",
            )
            del self.initial_moves[token]
            self.occupancy[edge.gate_id] -= 1
            return

        move = self.moves.get(token)
        if (
            move is None
            or move.edge != edge
            or move.order is not self.active_order(event)
        ):
            raise _InvalidEvent(
                "Move token, directed edge and order must match their gate request"
            )
        if (
            event.type in (EventType.GATE_ADMIT, EventType.GATE_CANCEL)
            and "queue_wait_ms" in event.payload
        ):
            _require(
                _integer(event, "queue_wait_ms") == event.t_ms - move.request_at_ms,
                "Reported queue wait differs from the measured interval",
            )
        if event.type is EventType.GATE_QUEUE:
            _require(
                move.entry_at_ms is None and not move.queued,
                "Only a pending move can enter the queue once",
            )
            _require(
                event.t_ms == move.request_at_ms,
                "Queue time must match the request time",
            )
            move.queued = True
        elif event.type is EventType.GATE_ADMIT:
            self.admit(event, move)
        elif event.type is EventType.GATE_CANCEL:
            _require(
                move.entry_at_ms is None, "An admitted traversal must drain to its exit"
            )
            _require(
                move.queued or event.t_ms == move.request_at_ms,
                "Delayed cancellation needs a queue interval",
            )
            self.end_queue(event.t_ms, move)
            self.remove_move(token, move)
        else:
            self.exit(event, token, move)

    @staticmethod
    def end_queue(t_ms: int, move: _Move) -> None:
        if move.queued:
            move.order.queue_wait_ms += t_ms - move.request_at_ms
            move.queued = False

    def admit(self, event: Event, move: _Move) -> None:
        gate_id = move.edge.gate_id
        _require(move.entry_at_ms is None, "Traversal was already admitted")
        _require(
            move.edge.edge_id not in self.closed_edges,
            "Admission used a closed directed edge",
        )
        _require(
            self.occupancy[gate_id] < self.capacities[gate_id],
            "Admission exceeds physical gate capacity",
        )
        first_waiter = next(
            (
                candidate
                for candidate in self.moves.values()
                if candidate.queued and candidate.edge.gate_id == gate_id
            ),
            None,
        )
        _require(
            first_waiter is None or first_waiter is move,
            "Admission bypasses an earlier gate request",
        )
        if "queue_arrival_ms" in event.payload:
            _require(
                _integer(event, "queue_arrival_ms") == move.request_at_ms,
                "Queue arrival differs from the request",
            )
        _require(
            move.queued or event.t_ms == move.request_at_ms,
            "Delayed admission needs a queue interval",
        )
        self.end_queue(event.t_ms, move)
        move.entry_at_ms = event.t_ms
        self.occupancy[gate_id] += 1
        self.admitted_now.add(move.edge.edge_id)

    def exit(self, event: Event, token: str, move: _Move) -> None:
        if move.entry_at_ms is None:
            raise _InvalidEvent("Exit requires an admitted traversal")
        speed = self.picker_speeds[move.order.spec.picker_id]
        duration = traversal_time_ms(move.edge.length_mm, speed)
        _require(
            event.t_ms - move.entry_at_ms == duration,
            "Exit time differs from the expected traversal duration",
        )
        move.order.node_id = move.edge.to_node_id
        move.order.distance_mm += move.edge.length_mm
        self.occupancy[move.edge.gate_id] -= 1
        self.pending_exits[token] = event
        self.remove_move(token, move)

    def remove_move(self, token: str, move: _Move) -> None:
        move.order.move_token = None
        del self.moves[token]

    def heartbeat(self, event: Event) -> None:
        # Suppression discards the whole interval. A later heartbeat cannot
        # deliver its passages or let the policy learn from them.
        self.snapshot = event
        self.delivered.clear()
        self.observed_exits = (
            self.pending_exits if event.type is EventType.SNAPSHOT_DELIVERED else {}
        )
        self.pending_exits = {}

    def passage(self, event: Event) -> None:
        token = _text(event, "move_token")
        completion = _text(event, "completion_id")
        exit_event = self.observed_exits.get(token)
        if (
            exit_event is None
            or self.snapshot is None
            or completion in self.completions
        ):
            raise _InvalidEvent("Passage needs a unique exit in the delivered interval")
        _require(
            event.t_ms == self.snapshot.t_ms == _integer(event, "delivered_at_ms")
            and _text(event, "snapshot_id") == _text(self.snapshot, "snapshot_id")
            and exit_event.t_ms
            == _integer(event, "exit_ms")
            == _integer(event, "observed_at_ms"),
            "Passage times or snapshot differ from the delivered exit",
        )
        for field in (
            "edge_id",
            "gate_id",
            "target_id",
            "queue_arrival_ms",
            "entry_ms",
        ):
            _require(
                event.payload.get(field) == exit_event.payload.get(field),
                f"Passage differs from exit on {field}",
            )
        del self.observed_exits[token]
        self.completions.add(completion)
        self.delivered[completion] = event

    def trail_update(self, event: Event) -> None:
        # Older hand-authored traces predate the delivery and completion fields.
        if self.snapshot is None and "completion_id" not in event.payload:
            return
        passage = self.delivered.pop(_text(event, "completion_id"), None)
        if passage is None or event.t_ms != passage.t_ms:
            raise _InvalidEvent("Trail update needs a unique delivered passage")
        for field in (
            "snapshot_id",
            "move_token",
            "edge_id",
            "gate_id",
            "target_id",
            "observed_at_ms",
            "delivered_at_ms",
        ):
            _require(
                event.payload.get(field) == passage.payload.get(field),
                f"Trail update differs from passage on {field}",
            )
        _require(
            _integer(event, "observed_ms")
            == _integer(passage, "exit_ms") - _integer(passage, "queue_arrival_ms"),
            "Trail duration differs from the measured passage",
        )

    def decision(self, event: Event) -> None:
        order = self.active_order(event)
        if event.type is EventType.HOLD_ALERT:
            _require(
                order.move_token is None and order.service_started_ms is None,
                "Hold overlaps a move or service",
            )
            _require(
                order.hold_started_ms is None, "A hold episode already has an alert"
            )
            order.hold_started_ms = event.t_ms
        elif event.type is EventType.DECISION_REQUEST:
            _require(
                order.move_token is None and order.service_started_ms is None,
                "Decision requested during a move or service",
            )
        elif event.payload.get("action") == ResponseAction.ACCEPT:
            order.end_hold(event.t_ms)

    def consume(self, event: Event) -> None:
        try:
            _require(self.ended_at_ms is None, "Event appears after run termination")
            _require(
                event.run_id == self.trace.run_id, "Event belongs to a different run"
            )
            previous = self.last_event
            if previous is not None:
                _require(
                    event.seq > previous.seq and event.t_ms >= previous.t_ms,
                    "Trace order must increase by sequence and never reverse time",
                )
            if previous is None or event.t_ms != previous.t_ms:
                self.admitted_now.clear()
            self.last_event = event

            match event.type:
                case (
                    EventType.ORDER_RELEASE
                    | EventType.ORDER_DISPATCH
                    | EventType.ORDER_RETURN
                ):
                    self.lifecycle(event)
                case EventType.SERVICE_START | EventType.SERVICE_COMPLETE:
                    self.service(event)
                case EventType.CLOSURE | EventType.REOPEN:
                    self.topology(event)
                case EventType.SNAPSHOT_DELIVERED | EventType.SNAPSHOT_SUPPRESSED:
                    self.heartbeat(event)
                case EventType.PASSAGE_DELIVERED:
                    self.passage(event)
                case EventType.TRAIL_UPDATE:
                    self.trail_update(event)
                case (
                    EventType.GATE_REQUEST
                    | EventType.GATE_QUEUE
                    | EventType.GATE_ADMIT
                    | EventType.GATE_CANCEL
                    | EventType.GATE_EXIT
                ):
                    self.gate(event)
                case (
                    EventType.HOLD_ALERT
                    | EventType.DECISION_REQUEST
                    | EventType.DECISION_RESPONSE
                ):
                    self.decision(event)
                case EventType.RUN_TERMINATED:
                    self.ended_at_ms = event.t_ms
                    reason = event.payload.get("reason")
                    if isinstance(reason, str):
                        self.termination_reason = reason
                    _require(
                        event.payload.get("status") == self.trace.status,
                        "Termination status differs from the wave status",
                    )
        except _InvalidEvent as error:
            self.issues.append(TraceIssue(event.type.value, str(error), event.seq))

    def finish(self) -> TraceAudit:
        if self.ended_at_ms is None:
            self.issues.append(
                TraceIssue("MISSING_TERMINATION", "Trace has no run termination")
            )
        if self.trace.status == RunStatus.COMPLETED:
            remaining = [
                order.spec.order_id
                for order in self.orders.values()
                if order.return_at_ms is None
            ]
            if remaining:
                self.issues.append(
                    TraceIssue(
                        "UNFINISHED_ORDERS",
                        f"Completed wave is missing returns for {', '.join(remaining)}",
                    )
                )
            if self.moves or self.initial_moves:
                self.issues.append(
                    TraceIssue(
                        "OPEN_MOVES",
                        "Completed wave has unfinished gate requests or traversals",
                    )
                )
            if self.ended_at_ms is not None and self.pending_controls:
                scheduled_at_ms = self.pending_controls[0].t_ms
                if scheduled_at_ms <= self.ended_at_ms:
                    self.issues.append(
                        TraceIssue(
                            "MISSING_CONTROL",
                            f"Completed wave omitted a manifest topology change at {scheduled_at_ms} ms",
                        )
                    )
        observed_ms = self.last_event.t_ms if self.last_event else None
        if observed_ms is not None:
            # A truncated wave exposes only the part of an open interval we observed.
            for order in self.orders.values():
                order.end_hold(observed_ms)
            for move in self.moves.values():
                self.end_queue(observed_ms, move)
        return TraceAudit(
            orders=tuple(
                order.summary(self.trace.status) for order in self.orders.values()
            ),
            invariants=InvariantReport(tuple(self.issues)),
            observed_through_ms=observed_ms,
            termination_reason=self.termination_reason,
        )


def audit_trace(
    zone: ZoneMap, manifest: WorkloadManifest, trace: WaveTrace
) -> TraceAudit:
    """Validate physical event joins and retain per-order observations, even on failure."""
    audit = _Audit(zone, manifest, trace)
    for event in trace.events:
        audit.consume(event)
    return audit.finish()
