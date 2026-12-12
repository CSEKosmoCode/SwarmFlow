import json
from pathlib import Path

import pytest

from swarmflow.domain import (
    DecisionKind,
    DecisionReason,
    EstimateKind,
    PolicyId,
    RunConfig,
)
from swarmflow.policies import create_policy

FORK_CASES_PATH = Path(__file__).parent / "fixtures" / "fork_cases.json"
FORK = json.loads(FORK_CASES_PATH.read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", FORK["cases"], ids=lambda case: case["id"])
def test_fork_reference_expectations(case):
    """Check the worked test vectors independently of a routing implementation."""
    walk_ms = {
        route: sum(segments) * 1000 // FORK["walking_speed_mm_per_s"]
        for route, segments in FORK["route_segments_mm"].items()
    }
    queue_ms = {"direct": case.get("direct_wait_ms", 0), "bypass": 0}
    closed_routes = case.get("closed_routes", [])
    eta_ms = {
        route: None if route in closed_routes else duration + queue_ms[route]
        for route, duration in walk_ms.items()
    }
    assert eta_ms == case["expected_eta_ms"]

    active_route = case.get("active_route")
    permitted_routes = [route for route, eta in eta_ms.items() if eta is not None]
    chosen_route = min(
        permitted_routes,
        key=lambda route: (eta_ms[route], route != active_route, walk_ms[route]),
        default=None,
    )
    assert chosen_route == case["expected_route"]


@pytest.mark.parametrize("case", FORK["cases"], ids=lambda case: case["id"])
def test_static_fork_choices(case, fork_zone, make_fork_context):
    closed_routes = case.get("closed_routes", [])
    context = make_fork_context(
        direct_wait_ms=case.get("direct_wait_ms", 0),
        closed_routes=closed_routes,
        active_route=case.get("active_route"),
    )
    policy = create_policy(
        RunConfig(policy_id="static", routing_seed=101), zone=fork_zone
    )
    decision = policy.decide(context)

    if "direct" in closed_routes and "bypass" in closed_routes:
        assert decision.kind is DecisionKind.HOLD
        assert decision.reason == DecisionReason.NO_PERMITTED_PATH
        assert decision.first_edge_id is None
        assert decision.candidates == ()
        assert decision.estimate_kind is None
        return

    if "direct" in closed_routes:
        assert decision.chosen_edge_ids == ("j-east", "east-north", "north-t")
        assert decision.reason == DecisionReason.CLOSURE_DETOUR
        expected_walk_ms = 36_000
    else:
        assert decision.chosen_edge_ids == ("j-t",)
        assert decision.reason == DecisionReason.DIRECT_FASTEST
        expected_walk_ms = 24_000

    assert decision.kind is DecisionKind.ROUTE
    assert decision.estimate_kind is EstimateKind.FREE_FLOW
    assert decision.observation_age_ms == 0
    (candidate,) = decision.candidates
    assert candidate.edge_ids == decision.chosen_edge_ids
    assert candidate.distance_mm == expected_walk_ms  # At 1,000 mm/s.
    assert candidate.predicted_arrival_ms == expected_walk_ms
    assert candidate.rank == 1
    assert all(estimate.wait_ms == 0 for estimate in candidate.edge_estimates)


def test_static_fork_estimates_use_absolute_times_and_physical_gate_ids(
    fork_zone, make_fork_context
):
    context = make_fork_context(t_ms=11_000, closed_routes=("direct",))
    policy = create_policy(
        RunConfig(policy_id="static", routing_seed=101), zone=fork_zone
    )
    (candidate,) = policy.decide(context).candidates

    assert candidate.predicted_arrival_ms == 47_000
    assert [
        (edge.edge_id, edge.gate_id, edge.queue_eta_ms, edge.walk_ms)
        for edge in candidate.edge_estimates
    ] == [
        ("j-east", "gate-bypass-south", 11_000, 6_000),
        ("east-north", "gate-bypass-middle", 17_000, 24_000),
        ("north-t", "gate-bypass-north", 41_000, 6_000),
    ]


@pytest.mark.parametrize("case", FORK["cases"], ids=lambda case: case["id"])
def test_live_policy_matches_saved_fork_choices(case, fork_zone, make_fork_context):
    context = make_fork_context(
        direct_wait_ms=case.get("direct_wait_ms", 0),
        closed_routes=case.get("closed_routes", ()),
        active_route=case.get("active_route"),
    )
    live = create_policy(
        RunConfig(policy_id=PolicyId.LIVE_QUEUE, routing_seed=101), zone=fork_zone
    )
    decision = live.decide(context)
    expected_route = case["expected_route"]
    if expected_route is None:
        assert decision.kind is DecisionKind.HOLD
        assert decision.reason == DecisionReason.NO_PERMITTED_PATH
        return

    routes = {"direct": ("j-t",), "bypass": ("j-east", "east-north", "north-t")}
    expected_etas = {
        edges: case["expected_eta_ms"][route] for route, edges in routes.items()
    }
    assert decision.chosen_edge_ids == routes[expected_route]
    assert decision.estimate_kind is EstimateKind.LIVE_ETA
    for candidate in decision.candidates:
        assert candidate.predicted_arrival_ms == expected_etas[candidate.edge_ids]
    if case["id"] == "long-wait":
        bypass, direct = decision.candidates
        assert (bypass.predicted_arrival_ms, direct.predicted_arrival_ms) == (
            36_000,
            44_000,
        )
        assert direct.edge_estimates[0].wait_ms == 20_000
        assert decision.reason == DecisionReason.VISIBLE_QUEUE_DETOUR
    if case["id"] == "tie-keeps-permitted-bypass":
        assert decision.reason == DecisionReason.KEPT_ROUTE_ON_TIE
