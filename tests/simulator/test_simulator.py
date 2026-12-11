from pathlib import Path

import pytest

from swarmflow.domain import (
    Decision,
    DecisionContext,
    DecisionKind,
    DecisionReason,
    EventType,
    MoveFulfilled,
    PolicyNotice,
    PolicyTrace,
    RouteAccepted,
    TimeAdvanced,
    TopologyAction,
    TopologyChange,
)
from swarmflow.fixtures import generate_workload, load_scenario
from swarmflow.gates import GateRejection, GateRequest
from swarmflow.simulator import EventClock, EventPhase, MovementSimulation


@pytest.fixture
def zone():
    return load_scenario("fork_demo")[0]


def test_clock_orders_phases_and_preserves_insertion_order_for_equal_keys():
    ticks = []
    clock = EventClock(ticks.append)
    visited = []
    for phase in reversed(tuple(EventPhase)):
        clock.schedule(100, phase, lambda phase=phase: visited.append(phase))
    clock.schedule(
        100, EventPhase.DECISION, lambda: visited.append("P02"), order_key="P02"
    )
    clock.schedule(
        100, EventPhase.DECISION, lambda: visited.append("P01"), order_key="P01"
    )
    clock.schedule(100, EventPhase.CONTROL, lambda: visited.append("expiry"))
    clock.schedule(110, EventPhase.CONTROL, lambda: visited.append("later"))
    clock.run(through_ms=100)
    assert visited == [
        EventPhase.CONTROL,
        "expiry",
        EventPhase.STATE_TRANSITION,
        EventPhase.QUEUED_ADMISSION,
        EventPhase.OBSERVATION,
        EventPhase.DECISION,
        "P01",
        "P02",
        EventPhase.NEW_GATE_REQUEST,
    ]
    assert ticks == [100]
    clock.run()
    assert ticks == [100, 110] and visited[-1] == "later"


def test_clock_rejects_same_time_phase_reversal():
    clock = EventClock()

    def attempt_to_move_back():
        with pytest.raises(ValueError, match="current clock position"):
            clock.schedule(0, EventPhase.CONTROL, lambda: None)

    clock.schedule(0, EventPhase.DECISION, attempt_to_move_back)
    clock.run()
    with pytest.raises(ValueError, match="nonnegative integer"):
        clock.schedule(True, EventPhase.CONTROL, lambda: None)


def gate_case(zone, *, close_at_exit):
    simulation = MovementSimulation(
        zone, run_id="a03-closure" if close_at_exit else "a03-fifo"
    )
    for t_ms, picker, edge_id, node_id in (
        (0, "P01", "j-t", "J"),
        (1_000, "P02", "t-j", "T"),
        (2_000, "P03", "j-t", "J"),
    ):
        simulation.schedule_request(
            t_ms,
            GateRequest(
                move_token=f"m-{picker}",
                picker_id=picker,
                order_id=f"o-{picker}",
                edge_id=edge_id,
                node_id=node_id,
                speed_mm_per_s=1_000,
            ),
        )
    if close_at_exit:
        simulation.schedule_topology(
            TopologyChange(
                t_ms=24_000, action=TopologyAction.CLOSE, edge_ids=("j-t", "t-j")
            )
        )
    return simulation.run()


def test_opposing_traffic_uses_one_fifo_gate_without_overlap(zone):
    events = gate_case(zone, close_at_exit=False)
    admits = [event for event in events if event.type is EventType.GATE_ADMIT]
    exits = [event for event in events if event.type is EventType.GATE_EXIT]
    assert [(event.payload["picker_id"], event.t_ms) for event in admits] == [
        ("P01", 0),
        ("P02", 24_000),
        ("P03", 48_000),
    ]
    assert [event.payload["edge_id"] for event in admits] == ["j-t", "t-j", "j-t"]
    assert all(event.payload["gate_id"] == "gate-direct" for event in admits)
    assert [event.t_ms for event in exits] == [24_000, 48_000, 72_000]
    assert exits[0].seq < admits[1].seq and exits[1].seq < admits[2].seq
    assert [event.payload["queue_wait_ms"] for event in admits] == [0, 23_000, 46_000]


def test_close_at_exit_cancels_both_waiters_and_produces_stable_trace(zone):
    events = gate_case(zone, close_at_exit=True)
    at_closure = [event for event in events if event.t_ms == 24_000]
    assert [event.type for event in at_closure] == [
        EventType.CLOSURE,
        EventType.GATE_EXIT,
        EventType.GATE_CANCEL,
        EventType.GATE_CANCEL,
    ]
    assert [
        (event.payload["picker_id"], event.payload["queue_wait_ms"])
        for event in at_closure[2:]
    ] == [("P02", 23_000), ("P03", 22_000)]
    assert all(
        event.payload["reason"] == GateRejection.EDGE_CLOSED for event in at_closure[2:]
    )
    canonical = b"".join(event.to_jsonl() for event in events)
    assert canonical == b"".join(
        event.to_jsonl() for event in gate_case(zone, close_at_exit=True)
    )
    sample = Path(__file__).parent / "fixtures" / "a03-gate-trace.jsonl"
    assert canonical == sample.read_bytes()


def test_scripted_in_flight_traversal_drains_through_a_closure():
    zone, scenario = load_scenario("fork_demo", case_id="in_flight")
    manifest = generate_workload(zone, scenario, seed=101)
    simulation = MovementSimulation(
        zone, run_id="a03-in-flight", initial_traversals=manifest.initial_traversals
    )
    for change in manifest.topology_changes:
        simulation.schedule_topology(change)
    events = simulation.run()
    assert [(event.t_ms, event.type) for event in events] == [
        (10_000, EventType.CLOSURE),
        (24_000, EventType.GATE_EXIT),
        (30_000, EventType.REOPEN),
    ]
    assert events[1].payload["move_token"] == "m-scripted-direct"
    assert events[1].payload["entry_ms"] is None


def test_same_time_new_request_cannot_enter_after_closure(zone):
    simulation = MovementSimulation(zone, run_id="a03-new-request")
    simulation.schedule_request(
        1_000,
        GateRequest(
            move_token="m-new",
            picker_id="P01",
            order_id="o-P01",
            edge_id="j-t",
            node_id="J",
            speed_mm_per_s=1_000,
        ),
    )
    simulation.schedule_topology(
        TopologyChange(t_ms=1_000, action=TopologyAction.CLOSE, edge_ids=("j-t",))
    )

    events = simulation.run()
    assert [event.type for event in events] == [
        EventType.CLOSURE,
        EventType.GATE_REQUEST,
        EventType.GATE_CANCEL,
    ]
    assert events[-1].payload["reason"] == GateRejection.EDGE_CLOSED
    assert events[-1].payload["queue_wait_ms"] == 0
    assert events[-1].payload["topology_revision"] == 1


class RecordingPolicy:
    def __init__(self):
        self.accepted = []
        self.visible_before_decision = {}
        self.completed = []
        self.ticks = []

    def decide(self, context: DecisionContext) -> Decision:
        self.visible_before_decision[context.picker_id] = tuple(self.accepted)
        direct_edge = "j-t" if context.node_id == "J" else "t-j"
        can_move = any(edge.edge_id == direct_edge for edge in context.allowed_edges)
        return Decision(
            decision_id=f"d-{context.picker_id}",
            request_id=context.request_id,
            order_id=context.order_id,
            line_index=context.line_index,
            kind=DecisionKind.ROUTE if can_move else DecisionKind.HOLD,
            reason=DecisionReason.DIRECT_FASTEST
            if can_move
            else DecisionReason.NO_PERMITTED_PATH,
            chosen_edge_ids=(direct_edge,) if can_move else (),
        )

    def apply_notice(self, notice: PolicyNotice) -> tuple[PolicyTrace, ...]:
        if isinstance(notice, TimeAdvanced):
            self.ticks.append(notice.t_ms)
        elif isinstance(notice, MoveFulfilled):
            self.completed.append(notice.move_token)
        elif isinstance(notice, RouteAccepted):
            self.accepted.append(notice.context.picker_id)
            return (
                PolicyTrace(
                    type=EventType.RESERVATION_ADD,
                    payload={
                        "picker_id": notice.context.picker_id,
                        "move_token": notice.move_tokens[0],
                    },
                ),
            )
        return ()


def _context(zone, picker_id, node_id, target):
    return DecisionContext(
        run_id="a03-policy",
        request_id=f"req-{picker_id}",
        t_ms=0,
        picker_id=picker_id,
        decision_ordinal=1,
        order_id=f"o-{picker_id}",
        line_index=0,
        node_id=node_id,
        target_id=target,
        target_node_id=target,
        speed_mm_per_s=1_000,
        map_id=zone.map_id,
        graph_digest=zone.graph_digest,
        topology_revision=0,
        allowed_edges=zone.edges,
        gates=zone.gates,
    )


def test_accepted_intent_is_visible_before_new_gate_requests(zone):
    policy = RecordingPolicy()
    simulation = MovementSimulation(zone, run_id="a03-policy", policy=policy)
    simulation.schedule_decision(_context(zone, "P02", "T", "J"))
    simulation.schedule_decision(_context(zone, "P01", "J", "T"))
    events = simulation.run()

    assert policy.visible_before_decision == {"P01": (), "P02": ("P01",)}
    assert policy.ticks == [0, 24_000, 48_000]
    assert policy.completed == ["P01:r1:m1", "P02:r1:m1"]
    accepted = [event for event in events if event.type is EventType.DECISION_RESPONSE]
    requested = [event for event in events if event.type is EventType.GATE_REQUEST]
    assert accepted[-1].seq < requested[0].seq
    assert [event.payload["move_tokens"][0] for event in accepted] == [
        event.payload["move_token"] for event in requested
    ]


def test_policy_reads_the_current_closures_before_making_a_decision(zone):
    simulation = MovementSimulation(zone, run_id="a03-policy", policy=RecordingPolicy())
    simulation.schedule_decision(_context(zone, "P01", "J", "T"))
    simulation.schedule_topology(
        TopologyChange(t_ms=0, action=TopologyAction.CLOSE, edge_ids=("j-t", "t-j"))
    )
    events = simulation.run()
    assert [event.type for event in events] == [
        EventType.CLOSURE,
        EventType.DECISION_REQUEST,
        EventType.HOLD_ALERT,
    ]
    assert events[-1].payload["reason"] == DecisionReason.NO_PERMITTED_PATH


def test_policy_cannot_emit_physical_gate_events(zone):
    class InvalidPolicy(RecordingPolicy):
        def apply_notice(self, notice: PolicyNotice) -> tuple[PolicyTrace, ...]:
            return (PolicyTrace(type=EventType.GATE_ADMIT, payload={}),)

    simulation = MovementSimulation(zone, run_id="a03-policy", policy=InvalidPolicy())
    simulation.schedule_decision(_context(zone, "P01", "J", "T"))
    with pytest.raises(ValueError, match="Policy cannot emit simulator event"):
        simulation.run()
