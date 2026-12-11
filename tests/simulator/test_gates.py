from dataclasses import replace

import pytest

from swarmflow.domain import InitialTraversal, TopologyAction, TopologyChange
from swarmflow.fixtures import load_scenario
from swarmflow.gates import (
    GateCancelled,
    GateNetwork,
    GateQueued,
    GateRejection,
    GateRequest,
    GateTraversal,
)


@pytest.fixture
def zone():
    return load_scenario("fork_demo")[0]


def _request(picker_id, *, edge_id="j-t", node_id="J", topology_revision=0):
    return GateRequest(
        move_token=f"m-{picker_id}",
        picker_id=picker_id,
        order_id=f"o-{picker_id}",
        edge_id=edge_id,
        node_id=node_id,
        speed_mm_per_s=1_000,
        topology_revision=topology_revision,
    )


@pytest.mark.parametrize(
    ("request_options", "reason"),
    [
        ({"edge_id": "missing"}, GateRejection.UNKNOWN_EDGE),
        ({"edge_id": "t-j"}, GateRejection.WRONG_DIRECTION),
        ({"topology_revision": 1}, GateRejection.FUTURE_TOPOLOGY),
    ],
)
def test_bad_requests_cancel_without_occupying_a_gate(zone, request_options, reason):
    gates = GateNetwork(zone)
    invalid = gates.submit(_request("P01", **request_options), t_ms=0)
    assert isinstance(invalid, GateCancelled) and invalid.reason is reason
    assert isinstance(gates.submit(_request("P02"), t_ms=0), GateTraversal)


def test_one_picker_cannot_request_two_moves_and_a_token_cannot_be_used_twice(zone):
    gates = GateNetwork(zone)
    request = _request("P01")
    assert isinstance(gates.submit(request, t_ms=0), GateTraversal)
    second = replace(request, move_token="another", edge_id="j-east")
    rejected = gates.submit(second, t_ms=0)
    assert (
        isinstance(rejected, GateCancelled)
        and rejected.reason is GateRejection.PICKER_BUSY
    )
    gates.finish(request.move_token, t_ms=24_000)
    with pytest.raises(ValueError, match="unique"):
        gates.submit(request, t_ms=24_000)


def test_capacity_two_uses_both_slots_and_admits_waiters_in_order(zone):
    zone = replace(
        zone,
        gates=tuple(
            replace(gate, capacity=2) if gate.gate_id == "gate-direct" else gate
            for gate in zone.gates
        ),
    )
    gates = GateNetwork(zone)
    for picker_id in ("P01", "P02"):
        admitted = gates.submit(_request(picker_id), t_ms=0)
        assert isinstance(admitted, GateTraversal) and admitted.exit_ms == 24_000
    for picker_id in ("P03", "P04"):
        assert isinstance(gates.submit(_request(picker_id), t_ms=1_000), GateQueued)

    gates.finish("m-P01", t_ms=24_000)
    gates.finish("m-P02", t_ms=24_000)
    admitted = gates.process_waiting(t_ms=24_000)
    assert [move.move_token for move in admitted] == ["m-P03", "m-P04"]
    assert all(move.entry_ms == 24_000 for move in admitted)


def test_closed_direction_cancels_its_waiter_and_preserves_the_reverse_lane(zone):
    gates = GateNetwork(zone)
    gates.submit(_request("P01"), t_ms=0)
    gates.submit(_request("P02"), t_ms=1_000)
    gates.submit(_request("P03", edge_id="t-j", node_id="T"), t_ms=2_000)
    change = TopologyChange(t_ms=24_000, action=TopologyAction.CLOSE, edge_ids=("j-t",))
    assert gates.apply_topology(change) == 1

    gates.finish("m-P01", t_ms=24_000)
    cancelled, admitted = gates.process_waiting(t_ms=24_000)
    assert isinstance(cancelled, GateCancelled)
    assert cancelled.reason is GateRejection.EDGE_CLOSED
    assert cancelled.arrival.request.picker_id == "P02"
    assert isinstance(admitted, GateTraversal)
    assert admitted.move_token == "m-P03" and admitted.edge.edge_id == "t-j"
    assert (
        gates.apply_topology(replace(change, t_ms=25_000, action=TopologyAction.REOPEN))
        == 2
    )
    queued = gates.submit(
        replace(_request("P02"), move_token="m-P02-retry"), t_ms=25_000
    )
    assert isinstance(queued, GateQueued)
    gates.finish("m-P03", t_ms=48_000)
    (retried,) = gates.process_waiting(t_ms=48_000)
    assert isinstance(retried, GateTraversal) and retried.move_token == "m-P02-retry"


def test_seeded_traversal_reserves_capacity_and_exits_only_at_its_due_time(zone):
    gates = GateNetwork(zone)
    initial = InitialTraversal(edge_id="j-t", move_token="initial", remaining_ms=5_000)
    seeded = gates.seed_traversal(initial)
    assert seeded.entry_ms is None
    with pytest.raises(ValueError, match="exceeds capacity"):
        gates.seed_traversal(replace(initial, move_token="second"))
    pending = gates.submit(_request("P01"), t_ms=0)
    assert isinstance(pending, GateQueued)
    with pytest.raises(ValueError, match="no exit scheduled"):
        gates.finish("initial", t_ms=4_999)
    assert gates.finish("initial", t_ms=5_000) == seeded
    (new_move,) = gates.process_waiting(t_ms=5_000)
    assert isinstance(new_move, GateTraversal) and new_move.exit_ms == 29_000
