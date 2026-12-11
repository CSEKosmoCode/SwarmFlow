import csv
import json
from dataclasses import replace
from hashlib import sha256
from io import StringIO
from pathlib import Path

import pytest

from swarmflow.domain import (
    Event,
    EventType,
    RunConfig,
    RunStatus,
    TopologyAction,
    TopologyChange,
    WaveTrace,
)
from swarmflow.evidence import encode_run_evidence
from swarmflow.fixtures import generate_workload, load_scenario, load_zone_map
from swarmflow.metrics import evaluate_wave


@pytest.fixture
def hand_check():
    """Authored trace with a closed direct gate, a cancelled wait and a bypass."""
    path = Path(__file__).parent / "fixtures" / "d02-hand-check.jsonl"
    events = tuple(Event(**json.loads(line)) for line in path.read_bytes().splitlines())
    trace = WaveTrace(
        run_id=events[0].run_id, status=RunStatus.COMPLETED, events=events
    )
    zone, scenario = load_scenario("fork_demo", case_id="in_flight")
    changes = (
        TopologyChange(
            t_ms=10_000,
            action=TopologyAction.CLOSE,
            edge_ids=("east-j", "j-east", "j-t", "t-j"),
        ),
        TopologyChange(
            t_ms=13_000, action=TopologyAction.REOPEN, edge_ids=("east-j", "j-east")
        ),
        TopologyChange(
            t_ms=30_000, action=TopologyAction.REOPEN, edge_ids=("j-t", "t-j")
        ),
    )
    manifest = generate_workload(
        zone, replace(scenario, topology_changes=changes), seed=101
    )
    return zone, manifest, trace


def test_completed_wave_kpis_match_hand_calculation(hand_check):
    result = evaluate_wave(*hand_check)
    assert result.invariants.passed
    (order,) = result.orders
    assert order.status == RunStatus.COMPLETED
    assert (order.release_at_ms, order.dispatch_at_ms, order.return_at_ms) == (
        0,
        2_000,
        77_000,
    )
    assert (order.cycle_ms, order.queue_wait_ms, order.hold_ms, order.distance_mm) == (
        75_000,
        8_000,
        3_000,
        60_000,
    )
    metrics = result.metrics
    assert metrics.valid_for_comparison
    assert (metrics.assigned_orders, metrics.completed_orders) == (1, 1)
    assert metrics.wave_elapsed_ms == 77_000
    assert metrics.observed_elapsed_ms == 78_000
    assert metrics.pick_cycle_time_s == 75
    assert metrics.congestion_wait_s == 8
    assert metrics.throughput_orders_per_hour == pytest.approx(3_600 / 77)
    assert metrics.walking_distance_m == 60
    assert metrics.mean_hold_s == 3


@pytest.mark.parametrize(
    ("occupant_ms", "order_count"), [(0, 1), (5_000, 1), (5_000, 2)]
)
def test_direct_wave_uses_completed_order_count_and_includes_idle_time(
    occupant_ms, order_count
):
    case_id = "short_wait" if occupant_ms else "clear"
    zone, scenario = load_scenario("fork_demo", case_id=case_id)
    if order_count == 2:
        (first,) = scenario.workload.orders
        second = replace(first, order_id="o-002", release_at_ms=62_000)
        scenario = replace(
            scenario, workload=replace(scenario.workload, orders=(first, second))
        )
    manifest = generate_workload(zone, scenario, seed=101)
    events: list[Event] = []

    def add(t_ms, event_type, **payload):
        events.append(
            Event(
                run_id="direct-qa",
                seq=len(events) + 1,
                t_ms=t_ms,
                type=event_type,
                payload=payload,
            )
        )

    for index, spec in enumerate(manifest.orders):
        start_ms = spec.release_at_ms
        wait_ms = occupant_ms if index == 0 else 0
        order = {"order_id": spec.order_id, "picker_id": spec.picker_id}
        outbound = {
            **order,
            "edge_id": "j-t",
            "gate_id": "gate-direct",
            "move_token": f"m-out-{index}",
        }
        returning = {
            **order,
            "edge_id": "t-j",
            "gate_id": "gate-direct",
            "move_token": f"m-back-{index}",
        }
        add(start_ms, EventType.ORDER_RELEASE, **order)
        add(start_ms, EventType.ORDER_DISPATCH, **order)
        add(start_ms, EventType.GATE_REQUEST, **outbound)
        if wait_ms:
            add(start_ms, EventType.GATE_QUEUE, **outbound)
            add(
                start_ms + wait_ms,
                EventType.GATE_EXIT,
                edge_id="j-t",
                gate_id="gate-direct",
                move_token="m-scripted-direct",
            )
        entry_ms = start_ms + wait_ms
        add(entry_ms, EventType.GATE_ADMIT, **outbound, queue_arrival_ms=start_ms)
        add(entry_ms + 24_000, EventType.GATE_EXIT, **outbound)
        add(
            entry_ms + 24_000,
            EventType.SERVICE_START,
            **order,
            line_index=0,
            pick_point_id="T",
        )
        add(
            entry_ms + 28_000,
            EventType.SERVICE_COMPLETE,
            **order,
            line_index=0,
            pick_point_id="T",
        )
        add(entry_ms + 28_000, EventType.GATE_REQUEST, **returning)
        add(entry_ms + 28_000, EventType.GATE_ADMIT, **returning)
        add(entry_ms + 52_000, EventType.GATE_EXIT, **returning)
        add(entry_ms + 52_000, EventType.ORDER_RETURN, **order)
    add(events[-1].t_ms, EventType.RUN_TERMINATED, status="completed")

    trace = WaveTrace(
        run_id="direct-qa", status=RunStatus.COMPLETED, events=tuple(events)
    )
    result = evaluate_wave(zone, manifest, trace)
    assert result.invariants.passed
    assert result.metrics.valid_for_comparison
    assert result.metrics.completed_orders == order_count
    assert result.metrics.walking_distance_m == 48
    assert result.metrics.pick_cycle_time_s == 52 + occupant_ms / order_count / 1_000
    assert result.metrics.congestion_wait_s == occupant_ms / order_count / 1_000
    assert result.metrics.mean_hold_s == 0
    elapsed_ms = 114_000 if order_count == 2 else 52_000 + occupant_ms
    assert result.metrics.wave_elapsed_ms == elapsed_ms
    assert result.metrics.throughput_orders_per_hour == pytest.approx(
        order_count * 3_600_000 / elapsed_ms
    )


@pytest.mark.parametrize("status", [RunStatus.INCOMPLETE, RunStatus.FAILED])
def test_partial_wave_retains_observed_wait_and_leaves_comparison_metrics_undefined(
    hand_check, status
):
    zone, manifest, trace = hand_check
    terminal = Event(
        run_id=trace.run_id,
        seq=5,
        t_ms=6_000,
        type=EventType.RUN_TERMINATED,
        payload={"status": status, "reason": "test interruption"},
    )
    partial = replace(trace, status=status, events=(*trace.events[:4], terminal))
    result = evaluate_wave(zone, manifest, partial)
    assert result.invariants.passed
    assert not result.metrics.valid_for_comparison
    assert result.metrics.status == status
    assert result.metrics.termination_reason == "test interruption"
    assert result.metrics.completed_orders == 0
    assert result.metrics.observed_elapsed_ms == 6_000
    assert result.metrics.wave_elapsed_ms is None
    assert result.metrics.pick_cycle_time_s is None
    assert result.metrics.congestion_wait_s is None
    assert result.metrics.throughput_orders_per_hour is None
    assert result.metrics.walking_distance_m is None
    assert result.metrics.mean_hold_s is None
    assert result.orders[0].status == status
    assert result.orders[0].queue_wait_ms == 4_000
    assert result.orders[0].distance_mm == 0
    assert result.orders[0].return_at_ms is None


def test_completed_status_does_not_hide_missing_order_return(hand_check):
    zone, manifest, trace = hand_check
    events = tuple(
        event for event in trace.events if event.type is not EventType.ORDER_RETURN
    )
    result = evaluate_wave(zone, manifest, replace(trace, events=events))
    assert "UNFINISHED_ORDERS" in {issue.code for issue in result.invariants.issues}
    assert result.orders[0].status is RunStatus.INCOMPLETE
    assert result.metrics.completed_orders == 0
    assert result.metrics.throughput_orders_per_hour is None


def test_completed_run_without_a_due_control_is_excluded(hand_check):
    zone, manifest, trace = hand_check
    extra = TopologyChange(
        t_ms=77_500, action=TopologyAction.CLOSE, edge_ids=("j-east",)
    )
    manifest = replace(manifest, topology_changes=(*manifest.topology_changes, extra))
    result = evaluate_wave(zone, manifest, trace)

    assert result.metrics.completed_orders == 1
    assert "MISSING_CONTROL" in {issue.code for issue in result.invariants.issues}
    assert not result.metrics.valid_for_comparison


@pytest.mark.parametrize(
    ("event_type", "changes", "error"),
    [
        (EventType.ORDER_DISPATCH, {"run_id": "other"}, "different run"),
        (EventType.ORDER_DISPATCH, {"seq": 1}, "increase by sequence"),
        (EventType.GATE_QUEUE, {"t_ms": 1_000}, "never reverse time"),
        (EventType.CLOSURE, {"t_ms": 9_000}, "differs from the next manifest control"),
        (EventType.SERVICE_COMPLETE, {"t_ms": 51_000}, "manifest duration"),
    ],
)
def test_invalid_events_report_the_offending_sequence(
    hand_check, event_type, changes, error
):
    zone, manifest, trace = hand_check
    index = next(
        index for index, event in enumerate(trace.events) if event.type is event_type
    )
    events = list(trace.events)
    events[index] = replace(events[index], **changes)
    result = evaluate_wave(zone, manifest, replace(trace, events=events))

    assert any(
        issue.event_seq == events[index].seq and error in issue.message
        for issue in result.invariants.issues
    )
    assert not result.metrics.valid_for_comparison
    assert result.metrics.walking_distance_m is None


def test_gate_capacity_is_checked_against_initial_occupancy(hand_check):
    zone, manifest, trace = hand_check
    queue = trace.events[3]
    illegal_admission = replace(queue, type=EventType.GATE_ADMIT)
    invalid = replace(
        trace, events=(*trace.events[:3], illegal_admission, *trace.events[4:])
    )
    result = evaluate_wave(zone, manifest, invalid)
    assert any(
        issue.event_seq == queue.seq and "physical gate capacity" in issue.message
        for issue in result.invariants.issues
    )
    assert not result.metrics.valid_for_comparison


def test_evidence_uses_canonical_events_config_and_units(hand_check, tmp_path):
    zone, manifest, trace = hand_check
    config = RunConfig(
        policy_id="static",
        routing_seed=106,
        parameters={"limits": {"attempts": 0}},
        source_revision="test-revision",
        runtime_versions={"python": "3.12"},
    )
    files = encode_run_evidence(zone, manifest, config, trace)
    assert files == encode_run_evidence(zone, manifest, config, trace)
    assert files.keys() == {
        "zone_map.json",
        "manifest.json",
        "config.json",
        "events.jsonl",
        "decisions.jsonl",
        "orders.csv",
        "metrics.csv",
        "invariants.json",
        "run_metadata.json",
    }
    metadata = json.loads(files["run_metadata.json"])
    assert metadata["events_sha256"] == sha256(files["events.jsonl"]).hexdigest()
    assert (
        metadata["config_digest"]
        == sha256(files["config.json"].removesuffix(b"\n")).hexdigest()
    )
    assert metadata["manifest_digest"] == manifest.manifest_digest
    assert metadata["workload_seed"] == 101 and metadata["routing_seed"] == 106
    assert metadata["source_revision"] == "test-revision"
    assert json.loads(files["config.json"])["parameters"] == {"limits": {"attempts": 0}}
    (replay_map := tmp_path / "zone_map.json").write_bytes(files["zone_map.json"])
    assert load_zone_map(replay_map) == zone
    assert files["events.jsonl"] == b"".join(event.to_jsonl() for event in trace.events)
    assert [
        json.loads(line)["type"] for line in files["decisions.jsonl"].splitlines()
    ] == [
        "HOLD_ALERT",
        "RECOMMEND",
    ]
    (order,) = csv.DictReader(StringIO(files["orders.csv"].decode("utf-8")))
    assert order["status"] == "completed"
    assert order["queue_wait_ms"] == "8000" and order["distance_mm"] == "60000"
    (metrics,) = csv.DictReader(StringIO(files["metrics.csv"].decode("utf-8")))
    assert metrics["congestion_wait_s"] == "8.0"
    assert metrics["walking_distance_m"] == "60.0"
    assert json.loads(files["invariants.json"])["passed"]


def test_invalid_evidence_keeps_original_trace_and_blank_kpis(hand_check):
    zone, manifest, trace = hand_check
    malformed = replace(trace.events[3], payload={"picker_id": "P01"})
    trace = replace(trace, events=(*trace.events[:3], malformed, *trace.events[4:]))
    files = encode_run_evidence(
        zone, manifest, RunConfig(policy_id="static", routing_seed=101), trace
    )
    (metrics,) = csv.DictReader(StringIO(files["metrics.csv"].decode("utf-8")))
    assert metrics["valid_for_comparison"] == "False"
    assert metrics["congestion_wait_s"] == ""
    assert metrics["throughput_orders_per_hour"] == ""
    report = json.loads(files["invariants.json"])
    assert not report["passed"]
    assert report["issues"][0]["event_seq"] == malformed.seq
    assert malformed.to_jsonl() in files["events.jsonl"]
