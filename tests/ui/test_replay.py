import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from swarmflow.domain import Event, EventType, PolicyId, ResponseAction, RunConfig
from swarmflow.fixtures import generate_workload, load_scenario
from swarmflow.replay import PickerStatus, project_frame
from swarmflow.service import run_wave
from swarmflow.ui.warehouse_map import build_warehouse_map

TESTS = Path(__file__).resolve().parents[1]
PREVIEW_PATH = Path(__file__).with_name("replay_preview.py")


def read_events(path):
    return tuple(
        Event(**json.loads(line))
        for line in path.read_text(encoding="utf-8").splitlines()
    )


@pytest.fixture
def fork():
    zone, _ = load_scenario("fork_demo")
    events = read_events(TESTS / "simulator" / "fixtures" / "a01-events.jsonl")
    return zone, events


def test_equal_time_sequences_separate_intent_from_admission(fork):
    zone, events = fork
    accepted = project_frame(zone, events, 12)
    admitted = project_frame(zone, events, 15)
    closed = project_frame(zone, events, 16)

    assert accepted.event.t_ms == admitted.event.t_ms == 0
    assert accepted.event.type is EventType.DECISION_RESPONSE
    assert accepted.decisions[0].response is ResponseAction.ACCEPT
    assert accepted.decisions[0].edge_ids == ("j-t",)
    assert accepted.decisions[0].target_node_id == "T"
    assert accepted.pickers[0].edge_id is None
    assert admitted.pickers[0].status is PickerStatus.TRAVERSING
    assert admitted.pickers[0].edge_id == "j-t"
    assert closed.pickers == admitted.pickers
    assert closed.closed_edge_ids == {"j-t", "t-j"}
    assert project_frame(zone, events, 12) == accepted
    assert project_frame(zone, events, None).decisions == ()


def test_playback_projects_queue_cancellation_reopen_and_return():
    zone, _ = load_scenario("fork_demo")
    events = read_events(TESTS / "evaluation" / "fixtures" / "d02-hand-check.jsonl")

    queued = project_frame(zone, events, 4)
    closed = project_frame(zone, events, 5)
    cancelled = project_frame(zone, events, 6)
    held = project_frame(zone, events, 7)
    reopened = project_frame(zone, events, 8)
    bypass = project_frame(zone, events, 10)
    at_target = project_frame(zone, events, 21)
    returned = project_frame(zone, events, 27)

    assert queued.pickers[0].status is PickerStatus.QUEUED
    assert queued.pickers[0].node_id == "J"
    assert closed.pickers == queued.pickers
    assert cancelled.pickers[0].edge_id is None
    assert held.pickers[0].status is PickerStatus.HOLDING
    assert reopened.closed_edge_ids == {"j-t", "t-j"}
    assert bypass.decisions[-1].edge_ids == ("j-east", "east-north", "north-t")
    assert bypass.pickers[0].status is PickerStatus.AT_NODE
    assert at_target.pickers[0].node_id == "T"
    assert returned.pickers[0].node_id == zone.packing_node_id


def test_map_keeps_equal_scale_and_distinguishes_opposing_directions(fork):
    zone, events = fork
    frame = project_frame(zone, events, 16)
    figure = build_warehouse_map(zone, frame, "P01", frame.decisions[0])

    assert figure.layout.yaxis.scaleanchor == "x"
    assert figure.layout.yaxis.scaleratio == 1
    direct = next(trace for trace in figure.data if "(j-t)" in trace.hovertemplate)
    reverse = next(trace for trace in figure.data if "(t-j)" in trace.hovertemplate)
    assert tuple(reversed(direct.x[::2])) == reverse.x[::2]
    assert abs(direct.x[-1] - direct.x[0]) == 24
    assert direct.y[0] != reverse.y[0]
    assert direct.marker.symbol == reverse.marker.symbol == "arrow"
    assert direct.line.dash == reverse.line.dash == "dash"
    assert "gate-direct (shared gate, capacity 1)" in direct.hovertemplate
    assert any(trace.customdata == ("P01",) for trace in figure.data)
    assert any(trace.name == "Target" and trace.x == (24.0,) for trace in figure.data)


def test_preview_steps_and_seeks_by_sequence_with_keyboard_controls():
    app = AppTest.from_file(PREVIEW_PATH).run()

    assert not app.exception
    assert any("Synthetic test timeline" in item.value for item in app.caption)
    assert app.button(key="replay_previous").disabled
    assert app.selectbox(key="replay_cursor").options == [
        "Before first event",
        "#12 | 0 ms | Decision response",
        "#15 | 0 ms | Gate admit",
        "#16 | 10,000 ms | Closure",
    ]

    app.button(key="replay_next").click().run()
    assert app.selectbox(key="replay_cursor").value == 1
    assert app.selectbox(key="replay_picker").options == ["P01"]
    assert app.selectbox(key="replay_decision").options == [
        "Latest for picker",
        "d-001",
    ]
    assert any("Location unavailable" in item.value for item in app.markdown)

    app.button(key="replay_next").click().run()
    assert app.selectbox(key="replay_cursor").value == 2
    assert any("Traversing" in item.value for item in app.markdown)
    assert not app.warning

    app.selectbox(key="replay_cursor").select(3).run()
    assert app.warning[0].value == "Closed directed edges | j-t, t-j"
    assert app.button(key="replay_next").disabled

    app.button(key="replay_previous").click().run()
    assert app.selectbox(key="replay_cursor").value == 2
    assert not app.warning
    assert not app.exception


def test_junction_picks_the_latest_decision_at_or_before_the_cursor():
    zone, scenario = load_scenario("fork_demo", case_id="in_flight")
    result = run_wave(
        zone,
        generate_workload(zone, scenario, 101),
        RunConfig(policy_id=PolicyId.STATIC, routing_seed=101),
    )
    events = result.trace.events

    def junctions(seq):
        frame = project_frame(zone, events, seq)
        figure = build_warehouse_map(zone, frame, "P01", None)
        nodes = next(trace for trace in figure.data if trace.name == "Junction")
        by_node = dict(zip(nodes.text, nodes.customdata, strict=True))
        # A click can land on either edge endpoint instead of the node.
        direct = next(trace for trace in figure.data if "(j-t)" in trace.hovertemplate)
        assert direct.customdata == (by_node["J"], None, by_node["T"])
        return by_node

    assert junctions(4)["J"] is None
    assert junctions(19)["J"] == {"decision_id": "decision:P01:d1"}
    assert junctions(22)["J"] == {"decision_id": "decision:P01:d2"}
    assert junctions(22)["EAST"] is None
    assert junctions(35)["J"] == junctions(22)["J"]
    assert junctions(35)["EAST"] == {"decision_id": "decision:P01:d3"}
