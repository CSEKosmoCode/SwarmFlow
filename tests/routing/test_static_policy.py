from dataclasses import replace

import pytest

from swarmflow.domain import (
    DecisionKind,
    DecisionReason,
    DirectedEdge,
    EstimateKind,
    PolicyId,
    RouteAccepted,
    RunConfig,
    SnapshotDelivered,
    TimeAdvanced,
)
from swarmflow.policies import AVAILABLE_POLICY_IDS, create_policy, static_decision
from swarmflow.routing import shortest_path


def test_policy_factory_builds_fresh_contract_sessions(make_fork_context):
    config = RunConfig(policy_id=PolicyId.STATIC, routing_seed=101)
    assert AVAILABLE_POLICY_IDS == (PolicyId.STATIC,)
    first = create_policy(config)
    second = create_policy(config)
    assert first is not second

    context = make_fork_context(direct_wait_ms=20_000)
    decision = first.decide(context)
    assert decision.decision_id == f"decision:{context.request_id}"
    assert decision.request_id == context.request_id
    assert decision.order_id == context.order_id
    assert decision.line_index == context.line_index
    assert decision.policy_version == config.policy_version

    assert first.apply_notice(SnapshotDelivered(snapshot=context.snapshot)) == ()
    assert (
        first.apply_notice(
            RouteAccepted(
                t_ms=context.t_ms,
                context=context,
                decision=decision,
                route_version=1,
                acceptance_seq=12,
                move_tokens=("m-001",),
            )
        )
        == ()
    )
    assert first.apply_notice(TimeAdvanced(t_ms=1)) == ()
    assert first.decide(context) == second.decide(context) == decision

    next_context = replace(context, request_id="req-002", decision_ordinal=2)
    assert first.decide(next_context).decision_id != decision.decision_id


def test_factory_rejects_unregistered_policy():
    config = RunConfig(policy_id=PolicyId.LIVE_QUEUE, routing_seed=101)
    with pytest.raises(ValueError, match="Unsupported policy ID: 'live_queue'"):
        create_policy(replace(config, policy_id=str(config.policy_id)))


def test_paths_follow_directed_edges_and_support_return_to_packing(make_fork_context):
    context = make_fork_context()
    config = RunConfig(policy_id=PolicyId.STATIC, routing_seed=101)
    policy = create_policy(config)
    returning = replace(
        context, node_id="T", target_id="PACK", target_node_id="J", line_index=None
    )
    decision = policy.decide(returning)
    (candidate,) = decision.candidates
    assert decision.chosen_edge_ids == ("t-j",)
    assert decision.line_index is None
    assert candidate.edge_estimates[0].gate_id == "gate-direct"

    forward_only = tuple(
        edge for edge in context.allowed_edges if edge.edge_id != "t-j"
    )
    hold = policy.decide(replace(returning, allowed_edges=forward_only))
    assert hold.kind is DecisionKind.HOLD


def test_static_supports_fallback_and_reopen(fork_zone, make_fork_context):
    closed = make_fork_context(t_ms=1_500, closed_routes=("direct",))
    context = replace(
        closed,
        snapshot=replace(closed.snapshot, observed_at_ms=0),
        repeated_junction_fallback=True,
    )
    fallback = static_decision(
        context, policy_version=1, fallback_reason=DecisionReason.STALE_STATIC_FALLBACK
    )
    assert fallback.chosen_edge_ids == ("j-east", "east-north", "north-t")
    assert fallback.reason == DecisionReason.STALE_STATIC_FALLBACK
    assert fallback.estimate_kind is EstimateKind.FREE_FLOW
    assert fallback.observation_age_ms == 1_500

    disconnected = make_fork_context(closed_routes=("direct", "bypass"))
    hold = static_decision(
        disconnected,
        policy_version=1,
        fallback_reason=DecisionReason.STALE_STATIC_FALLBACK,
    )
    assert hold.reason == DecisionReason.NO_PERMITTED_PATH
    assert hold.kind is DecisionKind.HOLD

    reopened = replace(
        disconnected,
        topology_revision=2,
        allowed_edges=tuple(
            edge for edge in fork_zone.edges if edge.edge_id != "j-east"
        ),
    )
    policy = create_policy(
        RunConfig(policy_id="static", routing_seed=101), zone=fork_zone
    )
    decision = policy.decide(reopened)
    assert decision.chosen_edge_ids == ("j-t",)
    assert decision.reason == DecisionReason.DIRECT_FASTEST


def test_static_breaks_distance_ties_by_edge_id_sequence(make_fork_context):
    context = make_fork_context()
    # The equal-length routes meet at X before taking one more edge to T.
    edges = tuple(
        DirectedEdge(
            edge_id=edge_id,
            from_node_id=source,
            to_node_id=target,
            length_mm=length,
            gate_id="gate-direct",
        )
        for edge_id, source, target, length in (
            ("b", "J", "X", 3),
            ("a", "J", "Y", 2),
            ("z", "Y", "X", 1),
            ("t", "X", "T", 1),
            ("0", "J", "T", 5),
        )
    )
    policy = create_policy(RunConfig(policy_id="static", routing_seed=101))
    decision = policy.decide(
        replace(context, allowed_edges=edges, speed_mm_per_s=2_000)
    )
    assert decision.chosen_edge_ids == ("a", "z", "t")
    assert decision.candidates[0].predicted_arrival_ms == 3
    assert decision == policy.decide(
        replace(context, allowed_edges=edges[::-1], speed_mm_per_s=2_000)
    )


def test_already_at_target_is_an_empty_path_without_a_route_decision(make_fork_context):
    context = make_fork_context()
    assert shortest_path(context.allowed_edges, "J", "J") == ()
    policy = create_policy(RunConfig(policy_id="static", routing_seed=101))
    with pytest.raises(ValueError, match="already at its target"):
        policy.decide(replace(context, target_node_id="J"))
