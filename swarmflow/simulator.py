"""Deterministic simulation clock and physical movement execution."""

from collections.abc import Callable
from dataclasses import asdict, dataclass, field, replace
from enum import IntEnum
from heapq import heappop, heappush

from swarmflow.domain import (
    Decision,
    DecisionContext,
    DecisionKind,
    Event,
    EventType,
    InitialTraversal,
    JsonValue,
    MoveFulfilled,
    PolicyNotice,
    PolicySession,
    ResponseAction,
    RouteAccepted,
    RouteCleared,
    RouteClearReason,
    TimeAdvanced,
    TopologyAction,
    TopologyChange,
    ZoneMap,
)
from swarmflow.gates import (
    GateArrival,
    GateCancelled,
    GateNetwork,
    GateQueued,
    GateRequest,
    GateTraversal,
    GateUpdate,
)


class EventPhase(IntEnum):
    CONTROL = 1
    STATE_TRANSITION = 2
    # State transitions release slots before existing waiters can use them.
    QUEUED_ADMISSION = 3
    OBSERVATION = 4
    DECISION = 5
    NEW_GATE_REQUEST = 6


@dataclass(order=True, slots=True)
class _Scheduled:
    t_ms: int
    phase: EventPhase
    order_key: str
    seq: int
    action: Callable[[], None] = field(compare=False)


class EventClock:
    """Advance to scheduled integer timestamps without using wall-clock time."""

    def __init__(self, on_time: Callable[[int], None] | None = None) -> None:
        self._on_time = on_time
        self._queue: list[_Scheduled] = []
        self._now_ms = 0
        self._position: tuple[int, EventPhase, str] | None = None
        self._seq = 0

    @property
    def now_ms(self) -> int:
        return self._now_ms

    def schedule(
        self,
        t_ms: int,
        phase: EventPhase,
        action: Callable[[], None],
        *,
        order_key: str = "",
    ) -> None:
        if type(t_ms) is not int or t_ms < 0:
            raise ValueError("Simulation time must be a nonnegative integer")
        phase = EventPhase(phase)
        position = (t_ms, phase, order_key)
        if self._position is not None and position < self._position:
            raise ValueError(
                "Cannot schedule an event before the current clock position"
            )
        self._seq += 1
        heappush(self._queue, _Scheduled(t_ms, phase, order_key, self._seq, action))

    def run(self, *, through_ms: int | None = None) -> None:
        if through_ms is not None and (
            type(through_ms) is not int or through_ms < self._now_ms
        ):
            raise ValueError(
                "Clock limit must be an integer at or after the current time"
            )
        while self._queue:
            t_ms = self._queue[0].t_ms
            if through_ms is not None and t_ms > through_ms:
                break
            if self._position is None or t_ms != self._now_ms:
                self._now_ms = t_ms
                self._position = (t_ms, EventPhase.CONTROL, "")
                if self._on_time is not None:
                    self._on_time(t_ms)
            task = heappop(self._queue)
            self._position = (task.t_ms, task.phase, task.order_key)
            task.action()


_POLICY_EVIDENCE = {
    EventType.CANDIDATE_EVALUATED,
    EventType.RESERVATION_ADD,
    EventType.RESERVATION_REPLACE,
    EventType.RESERVATION_EXPIRE,
    EventType.RESERVATION_REMOVE,
    EventType.TRAIL_UPDATE,
    EventType.STALE_FALLBACK,
}


class MovementSimulation:
    """Execute the physical gate stage and stamp one canonical event sequence."""

    def __init__(
        self,
        zone: ZoneMap,
        *,
        run_id: str,
        policy: PolicySession | None = None,
        initial_traversals: tuple[InitialTraversal, ...] = (),
    ) -> None:
        if not run_id:
            raise ValueError("Simulation requires a nonempty run ID")
        self._zone = zone
        self._run_id = run_id
        self._policy = policy
        self._gates = GateNetwork(zone)
        self._events: list[Event] = []
        self._queued_checks: set[int] = set()
        self._route_versions: dict[str, int] = {}
        self.clock = EventClock(self._time_advanced)
        for initial in initial_traversals:
            self._schedule_exit(self._gates.seed_traversal(initial))

    @property
    def events(self) -> tuple[Event, ...]:
        return tuple(self._events)

    def schedule_topology(self, change: TopologyChange) -> None:
        self.clock.schedule(
            change.t_ms, EventPhase.CONTROL, lambda: self._apply_topology(change)
        )

    def schedule_request(self, t_ms: int, request: GateRequest) -> None:
        self.clock.schedule(
            t_ms, EventPhase.NEW_GATE_REQUEST, lambda: self._request(request)
        )

    def schedule_decision(self, context: DecisionContext) -> None:
        if self._policy is None:
            raise ValueError("A policy session is required for route decisions")
        if (
            context.run_id != self._run_id
            or context.map_id != self._zone.map_id
            or context.graph_digest != self._zone.graph_digest
        ):
            raise ValueError("Decision context must match the simulation run and map")
        self.clock.schedule(
            context.t_ms,
            EventPhase.DECISION,
            lambda: self._decide(context),
            order_key=context.picker_id,
        )

    def run(self, *, through_ms: int | None = None) -> tuple[Event, ...]:
        """Drain scheduled movements, or pause at an inclusive clock limit."""
        self.clock.run(through_ms=through_ms)
        return self.events

    def _time_advanced(self, t_ms: int) -> None:
        self._notice(TimeAdvanced(t_ms=t_ms))

    def _emit(self, event_type: EventType, payload: dict[str, JsonValue]) -> Event:
        event = Event(
            run_id=self._run_id,
            seq=len(self._events) + 1,
            t_ms=self.clock.now_ms,
            type=event_type,
            payload=payload,
        )
        self._events.append(event)
        return event

    def _notice(self, notice: PolicyNotice) -> None:
        if self._policy is None:
            return
        for trace in self._policy.apply_notice(notice):
            if trace.type not in _POLICY_EVIDENCE:
                raise ValueError(f"Policy cannot emit simulator event {trace.type}")
            self._emit(trace.type, dict(trace.payload))

    def _apply_topology(self, change: TopologyChange) -> None:
        revision = self._gates.apply_topology(change)
        kind = (
            EventType.CLOSURE
            if change.action == TopologyAction.CLOSE
            else EventType.REOPEN
        )
        self._emit(kind, {"edge_ids": change.edge_ids, "topology_revision": revision})
        self._schedule_queue_check(change.t_ms)

    def _schedule_queue_check(self, t_ms: int) -> None:
        if t_ms not in self._queued_checks:
            # All exits and controls at this timestamp finish before old waiters enter.
            self.clock.schedule(
                t_ms, EventPhase.QUEUED_ADMISSION, self._process_waiting
            )
            self._queued_checks.add(t_ms)

    def _process_waiting(self) -> None:
        t_ms = self.clock.now_ms
        self._queued_checks.remove(t_ms)
        for update in self._gates.process_waiting(t_ms=t_ms):
            self._record_update(update)

    def _gate_payload(self, arrival: GateArrival) -> dict[str, JsonValue]:
        request = arrival.request
        return {
            "move_token": request.move_token,
            "picker_id": request.picker_id,
            "order_id": request.order_id,
            "line_index": request.line_index,
            "decision_id": request.decision_id,
            "route_version": request.route_version,
            "edge_id": request.edge_id,
            "gate_id": arrival.edge.gate_id if arrival.edge else None,
            "node_id": request.node_id,
            "request_seq": arrival.request_seq,
            "queue_arrival_ms": arrival.arrived_at_ms,
            "topology_revision": self._gates.topology_revision,
        }

    def _request(self, request: GateRequest) -> None:
        update = self._gates.submit(request, t_ms=self.clock.now_ms)
        assert update.arrival is not None  # Only pre-seeded traversals lack a request.
        self._emit(EventType.GATE_REQUEST, self._gate_payload(update.arrival))
        self._record_update(update)

    def _record_update(self, update: GateUpdate) -> None:
        arrival = update.arrival
        assert arrival is not None
        payload = self._gate_payload(arrival)
        if isinstance(update, GateQueued):
            self._emit(EventType.GATE_QUEUE, payload)
            return

        payload["queue_wait_ms"] = self.clock.now_ms - arrival.arrived_at_ms
        if isinstance(update, GateCancelled):
            payload["reason"] = update.reason
            self._emit(EventType.GATE_CANCEL, payload)
            request = arrival.request
            if request.decision_id is not None:
                self._notice(
                    RouteCleared(
                        t_ms=self.clock.now_ms,
                        picker_id=request.picker_id,
                        route_version=request.route_version,
                        reason=RouteClearReason.INVALIDATED,
                    )
                )
        else:
            payload["length_mm"] = update.edge.length_mm
            payload["scheduled_exit_ms"] = update.exit_ms
            self._emit(EventType.GATE_ADMIT, payload)
            self._schedule_exit(update)

    def _schedule_exit(self, traversal: GateTraversal) -> None:
        self.clock.schedule(
            traversal.exit_ms,
            EventPhase.STATE_TRANSITION,
            lambda: self._finish(traversal.move_token),
        )

    def _finish(self, move_token: str) -> None:
        t_ms = self.clock.now_ms
        traversal = self._gates.finish(move_token, t_ms=t_ms)
        arrival = traversal.arrival
        if arrival is None:
            payload = {
                "move_token": move_token,
                "edge_id": traversal.edge.edge_id,
                "gate_id": traversal.edge.gate_id,
            }
        else:
            payload = self._gate_payload(arrival)
        self._emit(
            EventType.GATE_EXIT,
            {
                **payload,
                "entry_ms": traversal.entry_ms,
                "to_node_id": traversal.edge.to_node_id,
                "length_mm": traversal.edge.length_mm,
            },
        )
        if arrival is not None:
            self._notice(
                MoveFulfilled(
                    t_ms=t_ms,
                    picker_id=arrival.request.picker_id,
                    route_version=arrival.request.route_version,
                    move_token=move_token,
                )
            )
        self._schedule_queue_check(t_ms)

    def _decide(self, context: DecisionContext) -> None:
        assert self._policy is not None
        permitted_ids = {edge.edge_id for edge in context.allowed_edges}
        context = replace(
            context,
            allowed_edges=tuple(
                edge
                for edge in self._gates.allowed_edges
                if edge.edge_id in permitted_ids
            ),
            gates=self._zone.gates,
            topology_revision=self._gates.topology_revision,
        )
        payload: dict[str, JsonValue] = {
            "request_id": context.request_id,
            "picker_id": context.picker_id,
            "order_id": context.order_id,
            "line_index": context.line_index,
            "node_id": context.node_id,
            "target_id": context.target_id,
            "target_node_id": context.target_node_id,
            "topology_revision": context.topology_revision,
            "snapshot_id": context.snapshot.snapshot_id if context.snapshot else None,
        }
        self._emit(EventType.DECISION_REQUEST, payload)
        decision = self._policy.decide(context)
        if (decision.request_id, decision.order_id, decision.line_index) != (
            context.request_id,
            context.order_id,
            context.line_index,
        ):
            raise ValueError(
                "Policy decision must match the current request and order line"
            )
        payload["decision_id"] = decision.decision_id
        payload["reason"] = decision.reason
        if decision.kind is DecisionKind.HOLD:
            self._emit(EventType.HOLD_ALERT, payload)
            return

        self._emit(
            EventType.RECOMMEND,
            {
                **payload,
                "chosen_edge_ids": decision.chosen_edge_ids,
                "estimate_kind": decision.estimate_kind,
                "observation_age_ms": decision.observation_age_ms,
                "policy_version": decision.policy_version,
                "candidates": [asdict(candidate) for candidate in decision.candidates],
            },
        )
        self._accept(context, decision, payload)

    def _accept(
        self,
        context: DecisionContext,
        decision: Decision,
        payload: dict[str, JsonValue],
    ) -> None:
        route_version = self._route_versions.get(context.picker_id, 0) + 1
        self._route_versions[context.picker_id] = route_version
        move_tokens = tuple(
            f"{context.picker_id}:r{route_version}:m{index}"
            for index in range(1, len(decision.chosen_edge_ids) + 1)
        )
        accepted = self._emit(
            EventType.DECISION_RESPONSE,
            {
                **payload,
                "action": ResponseAction.ACCEPT,
                "route_version": route_version,
                "chosen_edge_ids": decision.chosen_edge_ids,
                "move_tokens": move_tokens,
            },
        )
        self._notice(
            RouteAccepted(
                t_ms=context.t_ms,
                context=context,
                decision=decision,
                route_version=route_version,
                acceptance_seq=accepted.seq,
                move_tokens=move_tokens,
            )
        )
        self.schedule_request(
            context.t_ms,
            GateRequest(
                move_token=move_tokens[0],
                picker_id=context.picker_id,
                order_id=context.order_id,
                line_index=context.line_index,
                decision_id=decision.decision_id,
                edge_id=decision.chosen_edge_ids[0],
                node_id=context.node_id,
                speed_mm_per_s=context.speed_mm_per_s,
                route_version=route_version,
                topology_revision=context.topology_revision,
            ),
        )
