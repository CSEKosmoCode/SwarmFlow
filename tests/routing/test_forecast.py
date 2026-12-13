from dataclasses import replace

import pytest

from benchmarks.search_audit import earliest_arrival_ms
from swarmflow.domain import (
    DecisionReason,
    EstimateKind,
    EventType,
    GateObservation,
    MoveFulfilled,
    ObservedSlot,
    ObservedWaiter,
    PolicyId,
    RouteAccepted,
    RouteCleared,
    RouteClearReason,
    RunConfig,
    TimeAdvanced,
)
from swarmflow.forecast import QueueForecast
from swarmflow.policies import create_policy
from swarmflow.simulator import MovementSimulation


def _session(policy_id, zone=None, **parameters):
    return create_policy(
        RunConfig(policy_id=policy_id, routing_seed=101, parameters=parameters),
        zone=zone,
    )


def _second(context):
    return replace(context, request_id="req-002", order_id="o-002", picker_id="P02")


def _accept(context, decision, version=1):
    return RouteAccepted(
        t_ms=context.t_ms,
        context=context,
        decision=decision,
        route_version=version,
        acceptance_seq=version + 2,
        move_tokens=tuple(
            f"{context.picker_id}:{version}:{index}"
            for index in range(len(decision.chosen_edge_ids))
        ),
    )


def test_virtual_fifo_uses_capacity_reported_order_and_actual_candidate_arrival(
    make_fork_context,
):
    context = make_fork_context(t_ms=1_000)
    gate = GateObservation(
        gate_id="gate-direct",
        active_slots=(ObservedSlot(move_token="m-0", estimated_finish_ms=8_000),),
        waiters=(
            ObservedWaiter(move_token="m-1", edge_id="t-j", nominal_traversal_ms=9_000),
            ObservedWaiter(
                move_token="m-2", edge_id="j-t", nominal_traversal_ms=20_000
            ),
        ),
    )
    context = replace(
        context,
        gates=tuple(
            replace(gate, capacity=2) if gate.gate_id == "gate-direct" else gate
            for gate in context.gates
        ),
        snapshot=replace(context.snapshot, gates=(gate,)),
    )
    forecast = QueueForecast(context)
    edge = next(edge for edge in context.allowed_edges if edge.edge_id == "j-t")
    assert forecast.estimate(edge, 1_000).wait_ms == 9_000
    assert forecast.estimate(edge, 7_000).wait_ms == 3_000
    assert forecast.estimate(edge, 10_000).wait_ms == 0
    assert forecast.estimate(edge, 1_000).wait_ms == 9_000


def test_candidate_wait_uses_downstream_arrival_instead_of_decision_time(
    make_fork_context,
):
    context = make_fork_context(direct_wait_ms=12_000, active_route="bypass")
    downstream = GateObservation(
        gate_id="gate-bypass-middle",
        active_slots=(
            ObservedSlot(move_token="later-gate", estimated_finish_ms=5_000),
        ),
    )
    context = replace(
        context,
        snapshot=replace(context.snapshot, gates=(*context.snapshot.gates, downstream)),
    )
    decision = _session(PolicyId.LIVE_QUEUE).decide(context)
    bypass, direct = decision.candidates
    assert bypass.edge_ids == context.active_route_edge_ids
    assert bypass.predicted_arrival_ms == direct.predicted_arrival_ms == 36_000
    assert bypass.edge_estimates[1].queue_eta_ms == 6_000
    assert bypass.edge_estimates[1].wait_ms == 0


def test_closed_direction_drops_waiters_but_keeps_occupied_shared_slot(
    make_fork_context,
):
    context = make_fork_context(direct_wait_ms=10_000)
    gate = replace(
        context.snapshot.gates[0],
        waiters=(
            ObservedWaiter(
                move_token="reverse", edge_id="t-j", nominal_traversal_ms=24_000
            ),
        ),
    )
    context = replace(context, snapshot=replace(context.snapshot, gates=(gate,)))
    direct = next(edge for edge in context.allowed_edges if edge.edge_id == "j-t")
    assert QueueForecast(context).estimate(direct, 0).wait_ms == 34_000
    closed = replace(
        context,
        allowed_edges=tuple(
            edge for edge in context.allowed_edges if edge.edge_id != "t-j"
        ),
    )
    assert QueueForecast(closed).estimate(direct, 0).wait_ms == 10_000


@pytest.mark.parametrize(
    ("closed", "expected_ms"),
    [
        ((), 36_000),
        (("direct",), 36_000),
        (("bypass",), 37_000),
        (("direct", "bypass"), None),
    ],
)
def test_fifo_audit_evaluates_each_leg_at_its_entry_time(
    make_fork_context, closed, expected_ms
):
    context = make_fork_context(direct_wait_ms=13_000, closed_routes=closed)
    # The second leg clears before the picker gets there at six seconds.
    busy = GateObservation(
        gate_id="gate-bypass-middle",
        active_slots=(ObservedSlot(move_token="occupant", estimated_finish_ms=5_000),),
    )
    snapshot = replace(context.snapshot, gates=(*context.snapshot.gates, busy))
    assert (
        earliest_arrival_ms(QueueForecast(replace(context, snapshot=snapshot)))
        == expected_ms
    )


@pytest.mark.parametrize(
    "policy_id",
    [PolicyId.LIVE_QUEUE, PolicyId.ANT_TRAILS, PolicyId.SWARM, PolicyId.SWARM_NO_TRAIL],
)
def test_adaptive_policies_share_stale_and_repeated_junction_fallback(
    policy_id, make_fork_context
):
    policy = _session(policy_id)
    initial = make_fork_context(direct_wait_ms=20_000)
    fresh = replace(initial, t_ms=1_499)
    assert policy.decide(fresh).estimate_kind is not EstimateKind.FREE_FLOW
    stale = replace(initial, t_ms=1_500)
    for context in (stale, replace(stale, snapshot=None)):
        decision = policy.decide(context)
        assert decision.reason == DecisionReason.STALE_STATIC_FALLBACK
        assert decision.estimate_kind is EstimateKind.FREE_FLOW
        assert decision.chosen_edge_ids == ("j-t",)
        assert policy.apply_notice(_accept(context, decision)) == ()
    repeated = policy.decide(replace(fresh, repeated_junction_fallback=True))
    assert repeated.estimate_kind is EstimateKind.FREE_FLOW
    recovered = policy.decide(make_fork_context(t_ms=2_000, direct_wait_ms=20_000))
    assert recovered.estimate_kind is not EstimateKind.FREE_FLOW


def test_accepted_projection_is_visible_once_and_expires_exclusively(make_fork_context):
    policy = _session(PolicyId.SWARM)
    first = make_fork_context()
    second = _second(first)
    proposal = policy.decide(first)
    assert policy.decide(second).chosen_edge_ids == ("j-t",)
    notice = _accept(first, proposal)
    (added,) = policy.apply_notice(notice)
    assert added.type is EventType.RESERVATION_ADD
    assert policy.apply_notice(notice) == ()
    assert policy.decide(first).chosen_edge_ids == ("j-t",)

    decision = policy.decide(second)
    bypass, direct = decision.candidates
    assert decision.reason == DecisionReason.EXPECTED_ARRIVAL_CONFLICT
    assert (bypass.predicted_arrival_ms, direct.predicted_arrival_ms) == (
        36_000,
        48_000,
    )
    assert direct.edge_estimates[0].commitment_tokens == notice.move_tokens

    for active, waiters in (
        (
            (
                ObservedSlot(
                    move_token=notice.move_tokens[0], estimated_finish_ms=24_000
                ),
            ),
            (),
        ),
        (
            (),
            (
                ObservedWaiter(
                    move_token=notice.move_tokens[0],
                    edge_id="j-t",
                    nominal_traversal_ms=24_000,
                ),
            ),
        ),
    ):
        observed = replace(
            second.snapshot,
            gates=(
                GateObservation(
                    gate_id="gate-direct", active_slots=active, waiters=waiters
                ),
            ),
        )
        covered = policy.decide(replace(second, snapshot=observed))
        assert covered.reason == DecisionReason.VISIBLE_QUEUE_DETOUR
        assert covered.candidates[1].predicted_arrival_ms == 48_000
        assert covered.candidates[1].edge_estimates[0].commitment_tokens == ()

    reverse = replace(second, node_id="T", target_node_id="J")
    (opposing,) = policy.decide(reverse).candidates
    assert opposing.edge_ids == ("t-j",)
    assert opposing.edge_estimates[0].wait_ms == 24_000
    assert policy.apply_notice(TimeAdvanced(t_ms=7_999)) == ()
    assert (
        policy.decide(_second(make_fork_context(t_ms=7_999))).chosen_edge_ids
        == bypass.edge_ids
    )
    (expired,) = policy.apply_notice(TimeAdvanced(t_ms=8_000))
    assert expired.type is EventType.RESERVATION_EXPIRE
    assert expired.payload["move_tokens"] == notice.move_tokens
    assert policy.apply_notice(TimeAdvanced(t_ms=8_000)) == ()
    assert policy.decide(_second(make_fork_context(t_ms=8_000))).chosen_edge_ids == (
        "j-t",
    )


def test_replace_fulfill_and_clear_projections_by_version(make_fork_context):
    policy = _session(PolicyId.SWARM_NO_TRAIL, commitment_horizon_ms=6_000)
    context = make_fork_context(direct_wait_ms=20_000)
    first = _accept(context, policy.decide(context))
    (added,) = policy.apply_notice(first)
    assert added.payload["move_tokens"] == first.move_tokens[:2]
    assert [slot["eta_ms"] for slot in added.payload["slots"]] == [0, 6_000]

    fulfilled = MoveFulfilled(
        t_ms=6_000,
        picker_id=context.picker_id,
        route_version=1,
        move_token=first.move_tokens[0],
    )
    (removed,) = policy.apply_notice(fulfilled)
    assert removed.payload["reason"] == "fulfilled"
    assert policy.apply_notice(fulfilled) == ()

    newer = make_fork_context(t_ms=6_000)
    next_plan = _accept(newer, policy.decide(newer), version=2)
    (replacement,) = policy.apply_notice(next_plan)
    assert replacement.type is EventType.RESERVATION_REPLACE
    assert replacement.payload["removed_move_tokens"] == first.move_tokens[1:2]

    clear = RouteCleared(
        t_ms=6_000,
        picker_id=context.picker_id,
        route_version=2,
        reason=RouteClearReason.DECLINED,
    )
    assert policy.apply_notice(replace(clear, route_version=1)) == ()
    assert (
        policy.decide(_second(newer)).reason == DecisionReason.EXPECTED_ARRIVAL_CONFLICT
    )
    (removed,) = policy.apply_notice(clear)
    assert removed.payload["reason"] == RouteClearReason.DECLINED
    assert policy.apply_notice(next_plan) == ()
    assert policy.decide(_second(newer)).chosen_edge_ids == ("j-t",)


@pytest.mark.parametrize(
    ("policy_id", "second_edge"),
    [
        (PolicyId.LIVE_QUEUE, "j-t"),
        (PolicyId.SWARM, "j-east"),
        (PolicyId.SWARM_NO_TRAIL, "j-east"),
    ],
)
def test_a03_gate_stage_publishes_intent_between_same_time_decisions(
    policy_id, second_edge, fork_zone, make_fork_context
):
    first = make_fork_context()
    second = _second(first)

    def execute(*contexts):
        engine = MovementSimulation(
            fork_zone, run_id=first.run_id, policy=_session(policy_id, fork_zone)
        )
        for context in contexts:
            engine.schedule_decision(context)
        return engine.run()

    events = execute(second, first)
    recommends = [event for event in events if event.type is EventType.RECOMMEND]
    assert [event.payload["picker_id"] for event in recommends] == [
        first.picker_id,
        second.picker_id,
    ]
    assert [event.payload["chosen_edge_ids"][0] for event in recommends] == [
        "j-t",
        second_edge,
    ]
    requests = [event for event in events if event.type is EventType.GATE_REQUEST]
    assert recommends[-1].seq < requests[0].seq
    assert all(event.t_ms == 0 for event in (*recommends, *requests))
    if policy_id is PolicyId.LIVE_QUEUE:
        (queued,) = [event for event in events if event.type is EventType.GATE_QUEUE]
        assert queued.payload["picker_id"] == second.picker_id
    else:
        published = next(
            event for event in events if event.type is EventType.RESERVATION_ADD
        )
        assert recommends[0].seq < published.seq < recommends[1].seq
        assert not any(event.type is EventType.GATE_QUEUE for event in events)
    assert tuple(event.to_jsonl() for event in events) == tuple(
        event.to_jsonl() for event in execute(first, second)
    )
