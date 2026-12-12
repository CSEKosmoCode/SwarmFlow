from dataclasses import replace

import pytest

from swarmflow.domain import (
    DecisionReason,
    EventType,
    MoveFulfilled,
    ObservationSchedule,
    ResponseAction,
    RouteAccepted,
    RouteCleared,
    RouteClearReason,
    RunConfig,
    RunStatus,
    ScriptedResponse,
    SnapshotDelivered,
)
from swarmflow.fixtures import generate_workload, load_scenario
from swarmflow.metrics import evaluate_wave
from swarmflow.policies import create_policy
from swarmflow.simulator import simulate_wave

CONFIG = RunConfig(policy_id="static", routing_seed=101)


class RecordingPolicy:
    def __init__(self, zone):
        self.policy = create_policy(CONFIG, zone=zone)
        self.contexts = []
        self.notices = []

    def decide(self, context):
        self.contexts.append(context)
        return self.policy.decide(context)

    def apply_notice(self, notice):
        self.notices.append(notice)
        return self.policy.apply_notice(notice)


def _events(trace, kind):
    return [event for event in trace.events if event.type is kind]


def _fork(case="clear", **changes):
    zone, scenario = load_scenario("fork_demo", case_id=case)
    return zone, generate_workload(zone, replace(scenario, **changes), seed=101)


def _run(zone, manifest, policy=None):
    return simulate_wave(zone, manifest, CONFIG, policy or RecordingPolicy(zone))


def test_full_static_wave_preserves_every_order_line_and_assignment():
    zone, scenario = load_scenario("normal")
    manifest = generate_workload(zone, scenario, seed=101)
    trace = _run(zone, manifest)

    assert trace.status is RunStatus.COMPLETED
    assert trace.events[-1].type is EventType.RUN_TERMINATED
    assert [event.seq for event in trace.events] == list(
        range(1, len(trace.events) + 1)
    )
    assert [event.t_ms for event in trace.events] == sorted(
        event.t_ms for event in trace.events
    )
    releases = _events(trace, EventType.ORDER_RELEASE)
    assert [(event.payload["order_id"], event.t_ms) for event in releases] == [
        (order.order_id, order.release_at_ms) for order in manifest.orders
    ]
    assert len(_events(trace, EventType.ORDER_RETURN)) == len(manifest.orders) == 24
    completions = _events(trace, EventType.SERVICE_COMPLETE)
    assert len(completions) == 72
    for order in manifest.orders:
        lines = [
            event
            for event in completions
            if event.payload["order_id"] == order.order_id
        ]
        assert [
            (
                event.payload["line_index"],
                event.payload["pick_point_id"],
                event.payload["picker_id"],
            )
            for event in lines
        ] == [
            (index, line.pick_point_id, order.picker_id)
            for index, line in enumerate(order.lines)
        ]
    result = evaluate_wave(zone, manifest, trace)
    assert result.invariants.passed
    assert result.metrics.valid_for_comparison


def test_clear_fork_repeats_and_joins_accepted_moves_and_passages():
    zone, manifest = _fork()
    policy = RecordingPolicy(zone)
    trace = _run(zone, manifest, policy)
    assert trace.events[-1].t_ms == 52_000
    assert [context.target_id for context in policy.contexts] == ["T", "PACK"]
    assert [context.line_index for context in policy.contexts] == [0, None]
    assert b"".join(event.to_jsonl() for event in trace.events) == b"".join(
        event.to_jsonl() for event in _run(zone, manifest).events
    )
    accepts = [notice for notice in policy.notices if isinstance(notice, RouteAccepted)]
    fulfilled = [
        notice for notice in policy.notices if isinstance(notice, MoveFulfilled)
    ]
    assert [notice.move_tokens[0] for notice in accepts] == [
        notice.move_token for notice in fulfilled
    ]
    delivered = _events(trace, EventType.PASSAGE_DELIVERED)
    exits = _events(trace, EventType.GATE_EXIT)
    assert [(event.payload["move_token"], event.t_ms) for event in delivered] == [
        (event.payload["move_token"], event.t_ms) for event in exits
    ]
    assert all(
        exit_event.seq < delivery.seq
        for exit_event, delivery in zip(exits, delivered, strict=True)
    )
    latest = _events(trace, EventType.SNAPSHOT_DELIVERED)
    initial_decision, return_decision = _events(trace, EventType.DECISION_REQUEST)
    assert latest[0].seq < initial_decision.seq
    assert (
        return_decision.payload["snapshot_id"]
        == policy.contexts[1].snapshot.snapshot_id
    )


def test_suppressed_heartbeat_discards_passages_without_exposing_a_new_snapshot():
    zone, manifest = _fork(
        observation_schedule=ObservationSchedule(
            interval_ms=24_000, suppress_every_nth=2
        )
    )
    observer = RecordingPolicy(zone)
    trace = _run(zone, manifest, observer)
    (suppressed,) = _events(trace, EventType.SNAPSHOT_SUPPRESSED)
    assert suppressed.t_ms == 24_000
    assert tuple(suppressed.payload) == ("snapshot_id",)
    assert _events(trace, EventType.GATE_EXIT)[0].t_ms == suppressed.t_ms
    deliveries = [
        notice for notice in observer.notices if isinstance(notice, SnapshotDelivered)
    ]
    assert [notice.snapshot.observed_at_ms for notice in deliveries] == [0, 48_000]
    assert all(not notice.passages for notice in deliveries)
    assert observer.contexts[1].snapshot == observer.contexts[0].snapshot
    assert observer.contexts[1].observation_age_ms == 28_000
    assert not _events(trace, EventType.PASSAGE_DELIVERED)


def test_queued_request_cancels_on_closure_and_existing_traversal_drains():
    zone, manifest = _fork("in_flight")
    trace = _run(zone, manifest)
    (closure,) = _events(trace, EventType.CLOSURE)
    (cancelled,) = _events(trace, EventType.GATE_CANCEL)
    assert closure.seq < cancelled.seq
    assert (cancelled.t_ms, cancelled.payload["queue_wait_ms"]) == (10_000, 10_000)
    initial_exit = next(
        event
        for event in _events(trace, EventType.GATE_EXIT)
        if event.payload["move_token"] == manifest.initial_traversals[0].move_token
    )
    assert initial_exit.t_ms == 24_000 and closure.seq < initial_exit.seq
    closed_admissions = [
        event
        for event in _events(trace, EventType.GATE_ADMIT)
        if 10_000 <= event.t_ms < 30_000 and event.payload["gate_id"] == "gate-direct"
    ]
    assert closed_admissions == []
    assert evaluate_wave(zone, manifest, trace).metrics.valid_for_comparison


@pytest.mark.parametrize(
    ("case", "finish_ms"), [("both_closed", 0), ("disconnected", 82_000)]
)
def test_blocked_pick_retries_only_on_reopen(case, finish_ms):
    zone, manifest = _fork(case)
    trace = _run(zone, manifest)
    (hold,) = _events(trace, EventType.HOLD_ALERT)
    assert hold.payload["reason"] == DecisionReason.NO_PERMITTED_PATH
    assert trace.events[-1].t_ms == finish_ms
    if case == "disconnected":
        assert trace.status is RunStatus.COMPLETED
        assert [event.t_ms for event in _events(trace, EventType.DECISION_REQUEST)] == [
            0,
            30_000,
            58_000,
        ]
        assert evaluate_wave(zone, manifest, trace).metrics.mean_hold_s == 30
    else:
        assert trace.status is RunStatus.INCOMPLETE
        assert trace.events[-1].payload["reason"] == "UNRESOLVED_HOLD"
        assert trace.events[-1].payload["unresolved_order_ids"] == ("o-001",)
        assert not _events(trace, EventType.GATE_REQUEST)


@pytest.mark.parametrize(
    ("case", "action", "time"),
    [
        ("decline_retry", ResponseAction.DECLINE, 0),
        ("timeout_retry", ResponseAction.TIMEOUT, 5_000),
    ],
)
def test_scripted_refusal_waits_for_retry_before_committing_or_moving(
    case, action, time
):
    zone, manifest = _fork(case)
    policy = RecordingPolicy(zone)
    trace = _run(zone, manifest, policy)
    response, retry, first_accept, return_accept = _events(
        trace, EventType.DECISION_RESPONSE
    )
    assert (response.t_ms, response.payload["action"]) == (time, action)
    assert "move_tokens" not in response.payload
    assert (retry.t_ms, retry.payload["action"]) == (6_000, ResponseAction.RETRY)
    assert (first_accept.t_ms, return_accept.t_ms) == (6_000, 34_000)
    assert [
        notice.t_ms for notice in policy.notices if isinstance(notice, RouteAccepted)
    ] == [6_000, 34_000]
    assert _events(trace, EventType.GATE_REQUEST)[0].t_ms == 6_000
    assert evaluate_wave(zone, manifest, trace).metrics.valid_for_comparison


def test_pending_scripted_accept_rechecks_topology_after_closure():
    zone, scenario = load_scenario("fork_demo", case_id="in_flight")
    manifest = generate_workload(
        zone,
        replace(
            scenario,
            topology_changes=(replace(scenario.topology_changes[0], t_ms=2_000),),
            scripted_responses=(
                ScriptedResponse(
                    t_ms=4_000,
                    picker_id="P01",
                    decision_ordinal=1,
                    action=ResponseAction.ACCEPT,
                ),
            ),
        ),
        seed=101,
    )
    policy = RecordingPolicy(zone)
    trace = _run(zone, manifest, policy)
    first = _events(trace, EventType.RECOMMEND)[0]
    assert first.payload["chosen_edge_ids"] == ("j-t",)
    accepted = [
        notice for notice in policy.notices if isinstance(notice, RouteAccepted)
    ]
    assert accepted[0].t_ms == 2_000
    assert accepted[0].decision.chosen_edge_ids[0] == "j-east"
    assert all(
        notice.decision.decision_id != first.payload["decision_id"]
        for notice in accepted
    )


@pytest.mark.parametrize("accept_at", [4_000, 5_000])
def test_scripted_accept_expires_at_the_exact_deadline(accept_at):
    zone, manifest = _fork(
        scripted_responses=(
            ScriptedResponse(
                t_ms=accept_at,
                picker_id="P01",
                decision_ordinal=1,
                action=ResponseAction.ACCEPT,
            ),
        ),
    )
    observer = RecordingPolicy(zone)
    trace = _run(zone, manifest, observer)
    first_response = _events(trace, EventType.DECISION_RESPONSE)[0]
    assert first_response.t_ms == accept_at
    if accept_at == 4_000:
        assert first_response.payload["action"] == ResponseAction.ACCEPT
        assert _events(trace, EventType.GATE_REQUEST)[0].t_ms == accept_at
        accepted = next(
            notice for notice in observer.notices if isinstance(notice, RouteAccepted)
        )
        assert (accepted.context.t_ms, accepted.t_ms) == (0, accept_at)
    else:
        assert first_response.payload["action"] == ResponseAction.TIMEOUT
        assert not _events(trace, EventType.GATE_REQUEST)
        assert trace.status is RunStatus.INCOMPLETE


def test_repeated_junction_switches_the_public_context_to_static_fallback():
    zone, manifest = _fork()

    class BacktrackingPolicy(RecordingPolicy):
        def decide(self, context):
            decision = super().decide(context)
            if context.decision_ordinal == 1:
                return replace(
                    decision, chosen_edge_ids=("j-east", "east-north", "north-t")
                )
            if context.decision_ordinal == 2:
                return replace(decision, chosen_edge_ids=("east-j", "j-t"))
            return decision

    policy = BacktrackingPolicy(zone)
    trace = _run(zone, manifest, policy)
    (fallback,) = _events(trace, EventType.REPEATED_JUNCTION_FALLBACK)
    assert fallback.t_ms == 12_000 and fallback.payload["node_id"] == "J"
    assert policy.contexts[2].repeated_junction_fallback
    assert not policy.contexts[-1].repeated_junction_fallback
    assert trace.status is RunStatus.COMPLETED


def test_watchdog_cancels_waiters_and_drains_admitted_moves():
    zone, scenario = load_scenario("fork_demo")
    workload = scenario.workload
    manifest = generate_workload(
        zone,
        replace(
            scenario,
            watchdog_ms=10_000,
            workload=replace(
                workload,
                pickers=(
                    *workload.pickers,
                    replace(workload.pickers[0], picker_id="P02"),
                ),
                orders=(
                    *workload.orders,
                    replace(workload.orders[0], order_id="o-002", picker_id="P02"),
                ),
            ),
        ),
        seed=101,
    )
    policy = RecordingPolicy(zone)
    trace = _run(zone, manifest, policy)
    (cancelled,) = _events(trace, EventType.GATE_CANCEL)
    assert (cancelled.t_ms, cancelled.payload["reason"]) == (10_000, "WATCHDOG")
    assert cancelled.payload["picker_id"] == "P02"
    (arrival,) = _events(trace, EventType.GATE_EXIT)
    assert arrival.t_ms == 24_000 and arrival.payload["picker_id"] == "P01"
    assert any(
        isinstance(notice, RouteCleared) and notice.reason == RouteClearReason.WITHDRAWN
        for notice in policy.notices
    )
    assert trace.status is RunStatus.INCOMPLETE
    assert trace.events[-1].payload == {
        "status": RunStatus.INCOMPLETE,
        "reason": "WATCHDOG",
        "unresolved_order_ids": ("o-001", "o-002"),
        "watchdog_ms": 10_000,
    }
    assert evaluate_wave(zone, manifest, trace).invariants.passed


def test_invalid_policy_route_produces_a_failed_wave_without_gate_admission():
    zone, manifest = _fork()

    class InvalidPolicy(RecordingPolicy):
        def decide(self, context):
            return replace(super().decide(context), chosen_edge_ids=("t-j",))

    trace = _run(zone, manifest, InvalidPolicy(zone))
    assert trace.status is RunStatus.FAILED
    assert trace.events[-1].payload["reason"] == "INVALID_POLICY_DECISION"
    assert not _events(trace, EventType.GATE_REQUEST)
