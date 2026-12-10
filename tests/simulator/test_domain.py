import json
from dataclasses import FrozenInstanceError, replace
from pathlib import Path

import pytest

from swarmflow.domain import (
    Decision,
    DecisionContext,
    DecisionKind,
    DecisionReason,
    DirectedEdge,
    EstimateKind,
    Event,
    EventType,
    GateObservation,
    GateSpec,
    ObservationSnapshot,
    ObservedSlot,
    PassageOutcome,
    PolicyId,
    PolicyNotice,
    PolicySession,
    PolicyTrace,
    RouteAccepted,
    RunConfig,
    SnapshotDelivered,
    TimeAdvanced,
    canonical_json_bytes,
    traversal_time_ms,
)


@pytest.fixture
def fork_context() -> DecisionContext:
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
    gates = tuple(
        GateSpec(gate_id=gate_id, capacity=1)
        for gate_id in sorted({edge.gate_id for edge in edges})
    )
    return DecisionContext(
        run_id="fork-example",
        request_id="req-001",
        t_ms=0,
        picker_id="P01",
        decision_ordinal=1,
        order_id="o-001",
        line_index=0,
        node_id="J",
        target_id="T",
        target_node_id="T",
        speed_mm_per_s=1_000,
        map_id="fork_demo",
        graph_digest="example-map-digest",
        topology_revision=0,
        allowed_edges=edges,
        gates=gates,
    )


class ExamplePolicy:
    """A small consumer of the contract for the clear fork example."""

    def decide(self, context: DecisionContext) -> Decision:
        return Decision(
            decision_id="d-001",
            request_id=context.request_id,
            order_id=context.order_id,
            line_index=context.line_index,
            kind=DecisionKind.ROUTE,
            reason=DecisionReason.DIRECT_FASTEST,
            chosen_edge_ids=("j-t",),
            estimate_kind=EstimateKind.FREE_FLOW,
            observation_age_ms=context.observation_age_ms,
        )

    def apply_notice(self, notice: PolicyNotice) -> tuple[PolicyTrace, ...]:
        if isinstance(notice, RouteAccepted):
            return (
                PolicyTrace(
                    type=EventType.RESERVATION_ADD,
                    payload={
                        "edge_id": notice.decision.first_edge_id,
                        "move_token": notice.move_tokens[0],
                    },
                ),
            )
        return ()


def test_policy_can_read_the_fork_and_receive_an_accepted_route(fork_context):
    policy: PolicySession = ExamplePolicy()
    decision = policy.decide(fork_context)
    assert decision.first_edge_id == "j-t"
    direct, reverse = fork_context.allowed_edges[:2]
    assert direct.edge_id != reverse.edge_id
    assert direct.gate_id == reverse.gate_id == "gate-direct"

    move_tokens = ["m-001"]
    accepted = RouteAccepted(
        t_ms=0,
        context=fork_context,
        decision=decision,
        route_version=1,
        acceptance_seq=12,
        move_tokens=move_tokens,
    )
    move_tokens.clear()
    (trace,) = policy.apply_notice(accepted)
    assert trace.type is EventType.RESERVATION_ADD
    assert trace.payload["move_token"] == "m-001"
    assert policy.apply_notice(TimeAdvanced(t_ms=1)) == ()

    with pytest.raises(ValueError, match="one move token per edge"):
        replace(accepted, move_tokens=())
    with pytest.raises(ValueError, match="match the context request"):
        replace(accepted, decision=replace(decision, request_id="another-request"))
    with pytest.raises(ValueError, match="match the context request and order line"):
        replace(accepted, decision=replace(decision, line_index=1))


def test_hold_has_no_first_edge_and_cannot_be_accepted(fork_context):
    route = ExamplePolicy().decide(fork_context)
    hold = replace(
        route,
        kind=DecisionKind.HOLD,
        reason=DecisionReason.NO_PERMITTED_PATH,
        chosen_edge_ids=(),
        estimate_kind=None,
    )
    assert hold.first_edge_id is None
    with pytest.raises(ValueError, match="hold decision cannot contain edges"):
        replace(hold, chosen_edge_ids=("j-t",))
    with pytest.raises(ValueError, match="requires at least one edge"):
        replace(route, chosen_edge_ids=())
    with pytest.raises(ValueError, match="Only a route decision"):
        RouteAccepted(
            t_ms=0,
            context=fork_context,
            decision=hold,
            route_version=1,
            acceptance_seq=12,
            move_tokens=(),
        )


def test_public_context_copies_graph_and_telemetry(fork_context):
    edges = list(fork_context.allowed_edges)
    slots = [ObservedSlot(move_token="other-move", estimated_finish_ms=20_000)]
    observations = [GateObservation(gate_id="gate-direct", active_slots=slots)]
    snapshot = ObservationSnapshot(
        snapshot_id="snapshot-0",
        observed_at_ms=0,
        delivered_at_ms=100,
        gates=observations,
    )
    context = replace(fork_context, t_ms=1_499, allowed_edges=edges, snapshot=snapshot)
    edges.clear()
    slots.clear()
    observations.clear()
    assert fork_context.observation_age_ms is None
    assert context.allowed_edges == fork_context.allowed_edges
    assert context.snapshot.gates[0].active_slots[0].move_token == "other-move"
    assert context.observation_age_ms == 1_499
    assert replace(context, t_ms=1_500).observation_age_ms == 1_500
    with pytest.raises(FrozenInstanceError):
        context.topology_revision = 1
    with pytest.raises(ValueError, match="undelivered telemetry"):
        replace(context, t_ms=99)
    with pytest.raises(
        TypeError, match="allowed_edges must be an ordered list or tuple"
    ):
        replace(context, allowed_edges=set(context.allowed_edges))


def test_delivered_notice_carries_only_passages_for_that_delivery():
    snapshot = ObservationSnapshot(
        snapshot_id="snapshot-30",
        observed_at_ms=30_000,
        delivered_at_ms=30_100,
        gates=(),
    )
    passage = PassageOutcome(
        completion_id="passage-1",
        move_token="m-001",
        edge_id="j-t",
        gate_id="gate-direct",
        target_id="T",
        queue_arrival_ms=0,
        entry_ms=5_000,
        exit_ms=29_000,
        observed_at_ms=30_000,
        delivered_at_ms=30_100,
    )
    passages = [passage]
    notice = SnapshotDelivered(snapshot=snapshot, passages=passages)
    passages.clear()
    assert notice.passages == (passage,)
    with pytest.raises(ValueError, match="current snapshot delivery"):
        replace(notice, passages=(replace(passage, delivered_at_ms=31_100),))


@pytest.mark.parametrize(
    ("length_mm", "speed_mm_per_s", "expected_ms"),
    [(24_000, 1_000, 24_000), (1, 3_000, 1), (10, 3, 3_334)],
)
def test_traversal_rounds_up_in_integer_milliseconds(
    length_mm, speed_mm_per_s, expected_ms
):
    assert traversal_time_ms(length_mm, speed_mm_per_s) == expected_ms


@pytest.mark.parametrize(
    ("length_mm", "speed_mm_per_s"), [(0, 1), (1, 0), (True, 1), (1, 0.5)]
)
def test_traversal_rejects_invalid_units(length_mm, speed_mm_per_s):
    with pytest.raises(ValueError, match="positive integer"):
        traversal_time_ms(length_mm, speed_mm_per_s)


def test_run_config_detaches_resolved_parameters():
    parameters = {"trail": {"samples": [1, 2]}}
    versions = {"python": "3.12"}
    config = RunConfig(
        policy_id=PolicyId.SWARM,
        routing_seed=101,
        parameters=parameters,
        runtime_versions=versions,
    )
    parameters["trail"]["samples"].append(3)
    versions["python"] = "changed"
    assert config.parameters["trail"]["samples"] == (1, 2)
    assert config.runtime_versions["python"] == "3.12"
    with pytest.raises(TypeError):
        config.parameters["trail"]["samples"] = ()


def test_event_samples_round_trip_and_link_acceptance_admission_and_closure():
    sample = Path(__file__).parent / "fixtures" / "a01-events.jsonl"
    lines = sample.read_bytes().splitlines(keepends=True)
    payloads = [json.loads(line) for line in lines]
    events = [Event(**record) for record in payloads]
    assert [event.to_jsonl() for event in events] == lines

    accepted, admitted, closed = events
    assert [event.type for event in events] == [
        EventType.DECISION_RESPONSE,
        EventType.GATE_ADMIT,
        EventType.CLOSURE,
    ]
    assert accepted.seq < admitted.seq < closed.seq
    assert accepted.t_ms == admitted.t_ms < closed.t_ms
    assert accepted.payload["move_tokens"] == (admitted.payload["move_token"],)
    assert accepted.payload["chosen_edge_ids"] == (admitted.payload["edge_id"],)
    for key in ("decision_id", "order_id", "picker_id", "route_version"):
        assert accepted.payload[key] == admitted.payload[key]
    assert admitted.payload["edge_id"] in closed.payload["edge_ids"]
    assert admitted.payload["topology_revision"] < closed.payload["topology_revision"]


def test_event_bytes_are_canonical_and_detached_from_inputs():
    payload = {"z": ["Té"], "a": {"gate_id": "gate-direct"}}
    event = Event(
        run_id="test", seq=1, t_ms=0, type=EventType.GATE_ADMIT, payload=payload
    )
    expected = replace(event, payload={"a": {"gate_id": "gate-direct"}, "z": ["Té"]})
    payload["z"].append("later")
    payload["a"]["gate_id"] = "changed"
    assert event.to_jsonl() == expected.to_jsonl()
    assert event.to_jsonl().endswith(b"\n")
    assert "Té".encode() in event.to_jsonl()
    with pytest.raises(TypeError):
        event.payload["a"]["gate_id"] = "changed"


@pytest.mark.parametrize(
    "invalid",
    [{"seq": True}, {"t_ms": -1}, {"schema_version": 2}, {"type": "UNKNOWN_EVENT"}],
)
def test_event_rejects_invalid_envelopes(invalid):
    fields = {
        "run_id": "test",
        "seq": 1,
        "t_ms": 0,
        "type": EventType.GATE_ADMIT,
        "payload": {},
    }
    with pytest.raises(ValueError):
        Event(**(fields | invalid))


def test_canonical_json_rejects_nonfinite_scores():
    with pytest.raises(ValueError):
        canonical_json_bytes({"score": float("nan")})
