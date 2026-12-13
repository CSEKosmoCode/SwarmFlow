"""Deterministic simulation clock and physical movement execution."""

from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import asdict, dataclass, field, replace
from enum import IntEnum, StrEnum
from hashlib import sha256
from heapq import heappop, heappush

from swarmflow.domain import (
    Decision,
    DecisionContext,
    DecisionKind,
    DecisionReason,
    Event,
    EventType,
    InitialTraversal,
    JsonValue,
    MoveFulfilled,
    OrderSpec,
    PickerSpec,
    PolicyNotice,
    PolicySession,
    ResponseAction,
    RouteAccepted,
    RouteCleared,
    RouteClearReason,
    RunConfig,
    RunStatus,
    ScriptedResponse,
    TimeAdvanced,
    TopologyAction,
    TopologyChange,
    WaveTrace,
    WorkloadManifest,
    ZoneMap,
    canonical_json_bytes,
)
from swarmflow.fixtures import validate_workload
from swarmflow.gates import (
    GateArrival,
    GateCancelled,
    GateNetwork,
    GateQueued,
    GateRejection,
    GateRequest,
    GateTraversal,
    GateUpdate,
)
from swarmflow.observations import ObservationFeed, snapshot_payload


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

    def run(
        self,
        *,
        through_ms: int | None = None,
        stop_after_timestamp: Callable[[], bool] | None = None,
    ) -> None:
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
                if (
                    self._position is not None
                    and stop_after_timestamp is not None
                    and stop_after_timestamp()
                ):
                    break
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
        self._reserved_tokens = {initial.move_token for initial in initial_traversals}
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
        payload: dict[str, JsonValue] = {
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
        if request.target_id is not None:
            payload["target_id"] = request.target_id
        return payload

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
            self._on_cancel(update)
        else:
            payload["length_mm"] = update.edge.length_mm
            payload["scheduled_exit_ms"] = update.exit_ms
            self._emit(EventType.GATE_ADMIT, payload)
            self._schedule_exit(update)

    def _on_cancel(self, cancellation: GateCancelled) -> None:
        request = cancellation.arrival.request
        if request.decision_id is not None:
            self._notice(
                RouteCleared(
                    t_ms=self.clock.now_ms,
                    picker_id=request.picker_id,
                    route_version=request.route_version,
                    reason=RouteClearReason.INVALIDATED,
                )
            )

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
        self._on_exit(traversal)

    def _on_exit(self, traversal: GateTraversal) -> None:
        """Let the full wave consume an exit after physical capacity is released."""

    def _decide(self, context: DecisionContext) -> None:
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
        decision, payload = self._ask_policy(context)
        if decision.kind is DecisionKind.HOLD:
            self._emit(EventType.HOLD_ALERT, payload)
        else:
            self._recommend(decision, payload)
            self._accept(context, decision, payload)

    def _ask_policy(
        self, context: DecisionContext
    ) -> tuple[Decision, dict[str, JsonValue]]:
        assert self._policy is not None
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
            "observation_age_ms": context.observation_age_ms,
            "decision_ordinal": context.decision_ordinal,
        }
        self._emit(EventType.DECISION_REQUEST, payload)
        decision = self._policy.decide(context)
        if not isinstance(decision, Decision) or (
            decision.request_id,
            decision.order_id,
            decision.line_index,
        ) != (
            context.request_id,
            context.order_id,
            context.line_index,
        ):
            raise ValueError(
                "Policy decision must match the current request and order line"
            )
        payload["decision_id"] = decision.decision_id
        payload["reason"] = decision.reason
        return decision, payload

    def _recommend(self, decision: Decision, payload: dict[str, JsonValue]) -> None:
        recommendation = {
            **payload,
            "chosen_edge_ids": decision.chosen_edge_ids,
            "estimate_kind": decision.estimate_kind,
            "observation_age_ms": decision.observation_age_ms,
            "policy_version": decision.policy_version,
            "candidates": [asdict(candidate) for candidate in decision.candidates],
        }
        if decision.sampling is not None:
            recommendation["sampling"] = asdict(decision.sampling)
        self._emit(EventType.RECOMMEND, recommendation)

    def _accept(
        self,
        context: DecisionContext,
        decision: Decision,
        payload: dict[str, JsonValue],
    ) -> RouteAccepted:
        route_version = self._route_versions.get(context.picker_id, 0) + 1
        self._route_versions[context.picker_id] = route_version
        tokens = []
        for index in range(1, len(decision.chosen_edge_ids) + 1):
            token = f"{context.picker_id}:r{route_version}:m{index}"
            while token in self._reserved_tokens:
                token = f":{token}"
            self._reserved_tokens.add(token)
            tokens.append(token)
        move_tokens = tuple(tokens)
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
        notice = RouteAccepted(
            t_ms=self.clock.now_ms,
            context=context,
            decision=decision,
            route_version=route_version,
            acceptance_seq=accepted.seq,
            move_tokens=move_tokens,
        )
        self._notice(notice)
        self.schedule_request(
            self.clock.now_ms,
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
                target_id=context.target_id,
            ),
        )
        return notice


class _PickerPhase(StrEnum):
    IDLE = "idle"
    READY = "ready"
    PROPOSED = "awaiting_response"
    MOVING = "moving"
    SERVICING = "servicing"
    BLOCKED = "blocked"
    WAITING_FOR_RETRY = "waiting_for_retry"


@dataclass(frozen=True, slots=True)
class _Proposal:
    context: DecisionContext
    decision: Decision
    payload: dict[str, JsonValue]


@dataclass(slots=True)
class _Picker:
    spec: PickerSpec
    node_id: str
    ready_orders: deque[OrderSpec] = field(default_factory=deque)
    order: OrderSpec | None = None
    line_index: int = 0
    decision_ordinal: int = 0
    phase: _PickerPhase = _PickerPhase.IDLE
    route_version: int | None = None
    suffix: tuple[str, ...] = ()
    proposal: _Proposal | None = None
    hold_since_ms: int | None = None
    last_refusal_ms: int | None = None
    visited: set[str] = field(default_factory=set)
    repeated_junction: bool = False

    def reset_junctions(self) -> None:
        self.visited = {self.node_id}
        self.repeated_junction = False


class _InvalidDecision(ValueError):
    """A policy replied with an inconsistent or infeasible decision."""


_RESPONSE_DEADLINE_MS = 5_000


class _WaveSimulation(MovementSimulation):
    """Coordinate order progress around the clock and shared gate reducer."""

    def __init__(
        self,
        zone: ZoneMap,
        manifest: WorkloadManifest,
        policy: PolicySession,
        run_id: str,
    ) -> None:
        super().__init__(
            zone,
            run_id=run_id,
            policy=policy,
            initial_traversals=manifest.initial_traversals,
        )
        self._manifest = manifest
        self._pickers = {
            spec.picker_id: _Picker(spec, zone.packing_node_id)
            for spec in sorted(manifest.pickers, key=lambda picker: picker.picker_id)
        }
        self._pick_nodes = {
            point.pick_point_id: point.node_id for point in zone.pick_points
        }
        self._feed = ObservationFeed(manifest.observation_schedule)
        self._released = 0
        self._returned: set[str] = set()
        self._responses: dict[str, list[ScriptedResponse]] = defaultdict(list)
        self._last_reopen = max(
            (
                change.t_ms
                for change in manifest.topology_changes
                if change.action == TopologyAction.REOPEN
            ),
            default=-1,
        )
        for change in manifest.topology_changes:
            self.schedule_topology(change)
        for order in manifest.orders:
            self.clock.schedule(
                order.release_at_ms,
                EventPhase.STATE_TRANSITION,
                lambda order=order: self._release(order),
            )
        for command in manifest.scripted_responses:
            if command.action == ResponseAction.RETRY:
                self.clock.schedule(
                    command.t_ms,
                    EventPhase.DECISION,
                    lambda command=command: self._retry(command),
                    order_key=command.picker_id,
                )
            self._responses[command.picker_id].append(command)
        self.clock.schedule(0, EventPhase.OBSERVATION, self._heartbeat)
        self._schedule_queue_check(manifest.watchdog_ms)

    def execute(self) -> WaveTrace:
        detail = None
        watchdog = self._manifest.watchdog_ms
        try:
            self.clock.run(through_ms=watchdog, stop_after_timestamp=self._finished)
            if (
                self.clock.now_ms == watchdog
                and (last_exit := self._gates.last_exit_ms) is not None
            ):
                # Shut the queues at the deadline and let admitted traversals finish.
                self.clock.run(through_ms=last_exit)
            completed = len(self._returned) == len(self._manifest.orders)
            status = RunStatus.COMPLETED if completed else RunStatus.INCOMPLETE
            reason = (
                None
                if completed
                else "WATCHDOG"
                if self.clock.now_ms >= watchdog
                else "UNRESOLVED_HOLD"
            )
        except _InvalidDecision as error:
            status, reason, detail = (
                RunStatus.FAILED,
                "INVALID_POLICY_DECISION",
                str(error),
            )
        payload: dict[str, JsonValue] = {
            "status": status,
            "reason": reason,
            "unresolved_order_ids": tuple(
                order.order_id
                for order in self._manifest.orders
                if order.order_id not in self._returned
            ),
        }
        if detail is not None:
            payload["detail"] = detail
        if reason == "WATCHDOG":
            payload["watchdog_ms"] = watchdog
        self._emit(EventType.RUN_TERMINATED, payload)
        return WaveTrace(run_id=self._run_id, status=status, events=self.events)

    def _finished(self) -> bool:
        if self._gates.last_exit_ms is not None:
            return False
        if len(self._returned) == len(self._manifest.orders):
            return True
        if self._released != len(self._manifest.orders):
            return False
        now = self.clock.now_ms
        for picker in self._pickers.values():
            match picker.phase:
                case _PickerPhase.IDLE:
                    continue
                case _PickerPhase.BLOCKED if self._last_reopen <= now:
                    continue
                case _PickerPhase.WAITING_FOR_RETRY if not any(
                    command.action == ResponseAction.RETRY
                    and command.t_ms > now
                    and command.decision_ordinal in (None, picker.decision_ordinal)
                    for command in self._responses[picker.spec.picker_id]
                ):
                    continue
            return False
        return True

    def _heartbeat(self) -> None:
        now = self.clock.now_ms
        update = self._feed.tick(now, self._gates)
        if update is None:
            self._emit(
                EventType.SNAPSHOT_SUPPRESSED, {"snapshot_id": self._feed.snapshot_id}
            )
        else:
            self._emit(EventType.SNAPSHOT_DELIVERED, snapshot_payload(update.snapshot))
            for passage in update.passages:
                self._emit(
                    EventType.PASSAGE_DELIVERED,
                    {**asdict(passage), "snapshot_id": update.snapshot.snapshot_id},
                )
            self._notice(update)
        following = now + self._manifest.observation_schedule.interval_ms
        if following <= self._manifest.watchdog_ms:
            self.clock.schedule(following, EventPhase.OBSERVATION, self._heartbeat)

    def _notice(self, notice: PolicyNotice) -> None:
        try:
            super()._notice(notice)
        except ValueError as error:
            raise _InvalidDecision(str(error)) from error

    def _release(self, order: OrderSpec) -> None:
        picker = self._pickers[order.picker_id]
        self._released += 1
        self._emit(
            EventType.ORDER_RELEASE,
            {"order_id": order.order_id, "picker_id": order.picker_id},
        )
        picker.ready_orders.append(order)
        if picker.order is None:
            self._dispatch(picker)

    def _dispatch(self, picker: _Picker) -> None:
        if not picker.ready_orders or self.clock.now_ms >= self._manifest.watchdog_ms:
            return
        picker.order = picker.ready_orders.popleft()
        picker.line_index = 0
        picker.reset_junctions()
        self._emit(EventType.ORDER_DISPATCH, self._order_payload(picker))
        self._advance_picker(picker)

    def _order_payload(self, picker: _Picker) -> dict[str, JsonValue]:
        assert picker.order is not None
        return {
            "order_id": picker.order.order_id,
            "picker_id": picker.spec.picker_id,
            "node_id": picker.node_id,
        }

    def _target(self, picker: _Picker) -> tuple[str, str, int | None]:
        assert picker.order is not None
        if picker.line_index == len(picker.order.lines):
            return "PACK", self._zone.packing_node_id, None
        pick_point = picker.order.lines[picker.line_index].pick_point_id
        return pick_point, self._pick_nodes[pick_point], picker.line_index

    def _advance_picker(
        self, picker: _Picker, *, decision_at_ms: int | None = None
    ) -> None:
        target_id, target_node, line_index = self._target(picker)
        now = self.clock.now_ms
        picker.phase = _PickerPhase.READY
        if picker.node_id != target_node:
            when = now if decision_at_ms is None else decision_at_ms
            if when < self._manifest.watchdog_ms:
                self.clock.schedule(
                    when,
                    EventPhase.DECISION,
                    lambda: self._request_decision(picker),
                    order_key=picker.spec.picker_id,
                )
            return

        self._clear_route(picker, RouteClearReason.TARGET_REACHED)
        if line_index is None:
            assert picker.order is not None
            self._emit(EventType.ORDER_RETURN, self._order_payload(picker))
            self._returned.add(picker.order.order_id)
            picker.order = None
            picker.phase = _PickerPhase.IDLE
            self._dispatch(picker)
        elif now < self._manifest.watchdog_ms:
            self._start_service(picker, target_id, line_index)

    def _start_service(self, picker: _Picker, target_id: str, line_index: int) -> None:
        assert picker.order is not None
        picker.phase = _PickerPhase.SERVICING
        payload = {
            **self._order_payload(picker),
            "line_index": line_index,
            "pick_point_id": target_id,
        }
        self._emit(EventType.SERVICE_START, payload)

        def finish() -> None:
            self._emit(EventType.SERVICE_COMPLETE, payload)
            picker.line_index += 1
            picker.reset_junctions()
            self._advance_picker(picker)

        end = self.clock.now_ms + picker.order.lines[line_index].service_ms
        if end <= self._manifest.watchdog_ms:
            self.clock.schedule(end, EventPhase.STATE_TRANSITION, finish)

    def _request_decision(self, picker: _Picker) -> None:
        if picker.phase is not _PickerPhase.READY:
            return
        assert picker.order is not None
        target_id, target_node, line_index = self._target(picker)
        picker.decision_ordinal += 1
        context = DecisionContext(
            run_id=self._run_id,
            request_id=f"{picker.spec.picker_id}:d{picker.decision_ordinal}",
            t_ms=self.clock.now_ms,
            picker_id=picker.spec.picker_id,
            decision_ordinal=picker.decision_ordinal,
            order_id=picker.order.order_id,
            line_index=line_index,
            node_id=picker.node_id,
            target_id=target_id,
            target_node_id=target_node,
            speed_mm_per_s=picker.spec.speed_mm_per_s,
            map_id=self._zone.map_id,
            graph_digest=self._zone.graph_digest,
            topology_revision=self._gates.topology_revision,
            allowed_edges=self._gates.allowed_edges,
            gates=self._zone.gates,
            active_route_edge_ids=picker.suffix,
            repeated_junction_fallback=picker.repeated_junction,
            snapshot=self._feed.latest,
        )
        try:
            decision, payload = self._ask_policy(context)
        except ValueError as error:
            raise _InvalidDecision(str(error)) from error
        if decision.reason == DecisionReason.STALE_STATIC_FALLBACK:
            self._emit(
                EventType.STALE_FALLBACK,
                {**payload, "observation_age_ms": context.observation_age_ms},
            )
        if decision.kind is DecisionKind.HOLD:
            self._hold(picker, _PickerPhase.BLOCKED, payload, RouteClearReason.HOLD)
            return
        self._check_route(context, decision)
        self._recommend(decision, payload)
        self._stage_response(picker, _Proposal(context, decision, payload))

    @staticmethod
    def _check_route(context: DecisionContext, decision: Decision) -> None:
        allowed = {edge.edge_id: edge for edge in context.allowed_edges}
        node = context.node_id
        visited = {node}
        for edge_id in decision.chosen_edge_ids:
            edge = allowed.get(edge_id) if isinstance(edge_id, str) else None
            if edge is None or edge.from_node_id != node or edge.to_node_id in visited:
                raise _InvalidDecision(
                    f"Route uses an unavailable, disconnected or looping edge {edge_id!r}."
                )
            node = edge.to_node_id
            visited.add(node)
        if node != context.target_node_id:
            raise _InvalidDecision("Route does not reach the current target.")

    def _stage_response(self, picker: _Picker, proposal: _Proposal) -> None:
        now = self.clock.now_ms
        deadline = now + _RESPONSE_DEADLINE_MS
        command = next(
            (
                command
                for command in self._responses[picker.spec.picker_id]
                if command.action != ResponseAction.RETRY
                and now <= command.t_ms
                and (
                    command.decision_ordinal == picker.decision_ordinal
                    or (command.decision_ordinal is None and command.t_ms <= deadline)
                )
            ),
            None,
        )
        picker.proposal = proposal
        picker.phase = _PickerPhase.PROPOSED
        if command is None:
            self._respond(picker, proposal, ResponseAction.ACCEPT)
        elif command.action != ResponseAction.TIMEOUT and command.t_ms < deadline:
            self._responses[picker.spec.picker_id].remove(command)
            if command.t_ms == now:
                self._respond(picker, proposal, command.action)
            else:
                self.clock.schedule(
                    command.t_ms,
                    EventPhase.DECISION,
                    lambda: self._respond(picker, proposal, command.action),
                    order_key=picker.spec.picker_id,
                )
        else:
            self._responses[picker.spec.picker_id].remove(command)
            if deadline <= self._manifest.watchdog_ms:
                self.clock.schedule(
                    deadline,
                    EventPhase.CONTROL,
                    lambda: self._respond(picker, proposal, ResponseAction.TIMEOUT),
                )

    def _respond(
        self, picker: _Picker, proposal: _Proposal, action: ResponseAction
    ) -> None:
        if picker.proposal is not proposal:
            return
        picker.proposal = None
        if action == ResponseAction.ACCEPT:
            notice = self._accept(proposal.context, proposal.decision, proposal.payload)
            picker.route_version = notice.route_version
            picker.suffix = notice.decision.chosen_edge_ids
            picker.phase = _PickerPhase.MOVING
            picker.hold_since_ms = None
            picker.last_refusal_ms = None
        else:
            picker.last_refusal_ms = self.clock.now_ms
            self._emit(
                EventType.DECISION_RESPONSE,
                {
                    **proposal.payload,
                    "action": action,
                    "chosen_edge_ids": proposal.decision.chosen_edge_ids,
                },
            )
            reason = (
                RouteClearReason.DECLINED
                if action == ResponseAction.DECLINE
                else RouteClearReason.TIMEOUT
            )
            self._hold(
                picker,
                _PickerPhase.WAITING_FOR_RETRY,
                {**proposal.payload, "reason": reason.value.upper()},
                reason,
            )

    def _hold(
        self,
        picker: _Picker,
        phase: _PickerPhase,
        payload: dict[str, JsonValue],
        reason: RouteClearReason,
    ) -> None:
        self._clear_route(picker, reason)
        picker.phase = phase
        if picker.hold_since_ms is None:
            picker.hold_since_ms = self.clock.now_ms
            self._emit(EventType.HOLD_ALERT, payload)

    def _retry(self, command: ScriptedResponse) -> None:
        picker = self._pickers[command.picker_id]
        if (
            picker.phase is _PickerPhase.WAITING_FOR_RETRY
            and picker.last_refusal_ms is not None
            and self.clock.now_ms > picker.last_refusal_ms
            and command.decision_ordinal in (None, picker.decision_ordinal)
        ):
            self._emit(
                EventType.DECISION_RESPONSE,
                {**self._order_payload(picker), "action": ResponseAction.RETRY},
            )
            self._advance_picker(picker)

    def _clear_route(self, picker: _Picker, reason: RouteClearReason) -> None:
        if picker.route_version is not None:
            self._notice(
                RouteCleared(
                    t_ms=self.clock.now_ms,
                    picker_id=picker.spec.picker_id,
                    route_version=picker.route_version,
                    reason=reason,
                )
            )
            picker.route_version = None
            picker.suffix = ()

    def _apply_topology(self, change: TopologyChange) -> None:
        super()._apply_topology(change)
        affected = set(change.edge_ids)
        for picker in self._pickers.values():
            picker.reset_junctions()
            if change.action == TopologyAction.CLOSE:
                if affected.intersection(picker.suffix):
                    self._clear_route(picker, RouteClearReason.INVALIDATED)
                if picker.proposal is not None and affected.intersection(
                    picker.proposal.decision.chosen_edge_ids
                ):
                    picker.proposal = None
                    self._advance_picker(picker)
            elif picker.phase is _PickerPhase.BLOCKED:
                self._advance_picker(picker)

    def _process_waiting(self) -> None:
        if self.clock.now_ms < self._manifest.watchdog_ms:
            super()._process_waiting()
        else:
            self._queued_checks.remove(self.clock.now_ms)
            for cancellation in self._gates.cancel_waiting(t_ms=self.clock.now_ms):
                self._record_update(cancellation)
            if self.clock.now_ms == self._manifest.watchdog_ms:
                for picker in self._pickers.values():
                    self._clear_route(picker, RouteClearReason.WITHDRAWN)

    def _on_cancel(self, cancellation: GateCancelled) -> None:
        arrival = cancellation.arrival
        picker = self._pickers[arrival.request.picker_id]
        self._clear_route(picker, RouteClearReason.INVALIDATED)
        if cancellation.reason == GateRejection.WATCHDOG:
            picker.phase = _PickerPhase.READY
        elif cancellation.reason == GateRejection.EDGE_CLOSED:
            now = self.clock.now_ms
            when = now if arrival.arrived_at_ms < now else now + 1
            self._advance_picker(picker, decision_at_ms=when)
        else:
            raise _InvalidDecision(
                f"Gate rejected the staged move: {cancellation.reason}."
            )

    def _on_exit(self, traversal: GateTraversal) -> None:
        if traversal.arrival is None:
            return
        self._feed.complete(traversal)
        picker = self._pickers[traversal.arrival.request.picker_id]
        picker.node_id = traversal.edge.to_node_id
        picker.suffix = picker.suffix[1:]
        _, target_node, line_index = self._target(picker)
        if (
            picker.node_id != target_node
            and picker.node_id in picker.visited
            and not picker.repeated_junction
        ):
            picker.repeated_junction = True
            self._emit(
                EventType.REPEATED_JUNCTION_FALLBACK,
                {
                    **self._order_payload(picker),
                    "line_index": line_index,
                    "topology_revision": self._gates.topology_revision,
                },
            )
        picker.visited.add(picker.node_id)
        if self.clock.now_ms <= self._manifest.watchdog_ms:
            self._advance_picker(picker)


def simulate_wave(
    zone: ZoneMap, manifest: WorkloadManifest, config: RunConfig, policy: PolicySession
) -> WaveTrace:
    """Run a frozen workload with one policy session and a canonical event trace."""
    validate_workload(zone, manifest)
    identity = {
        "manifest_digest": manifest.manifest_digest,
        "policy_id": config.policy_id,
        "policy_version": config.policy_version,
        "routing_seed": config.routing_seed,
        "run_version": config.run_version,
        "parameters": config.parameters,
    }
    run_id = f"wave-{sha256(canonical_json_bytes(identity)).hexdigest()[:20]}"
    return _WaveSimulation(zone, manifest, policy, run_id).execute()
