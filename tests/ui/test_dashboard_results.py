import json
from dataclasses import replace
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pytest
from streamlit.testing.v1 import AppTest

from swarmflow import cli, policies, service, simulator
from swarmflow.domain import (
    Event,
    EventType,
    PolicyId,
    RunStatus,
    ScenarioId,
    TopologyAction,
    TopologyChange,
    WaveTrace,
)
from swarmflow.fixtures import load_scenario
from swarmflow.ui import dashboard

TESTS = Path(__file__).resolve().parents[1]
APP_PATH = TESTS.parent / "app.py"


def run_fork(case_id):
    app = AppTest.from_file(APP_PATH, default_timeout=15).run()
    app.selectbox(key="case_input").select(case_id)
    app.multiselect(key="policies_input").set_value([PolicyId.SWARM])
    app.button[0].click().run()
    assert not app.exception
    assert app.session_state.run_output[0].manifest.case_id == case_id
    return app


def test_real_fork_tracks_arrival_through_replanning_and_respects_cursor():
    app = run_fork("long_wait")
    result, archive = app.session_state.run_output
    assert app.dataframe[1].value["Forecast arrival (s)"].tolist() == [
        "36.000",
        "44.000",
    ]
    assert any("Virtual ants" in caption.value for caption in app.caption)
    assert len(app.get("download_button")) == 2
    key = "result_replay_swarm"
    app.button(key=f"{key}_next_decision").click().run()
    assert any("decision:P01:d2" in title.value for title in app.subheader)
    arrival = next(
        e
        for e in result.trace.events
        if e.type == EventType.GATE_EXIT
        and e.payload.get("to_node_id") == "T"
        and e.payload.get("picker_id") == "P01"
    )
    assert arrival.payload["decision_id"] == "decision:P01:d3"
    app.selectbox(key=f"{key}_cursor").select(arrival.seq - 1).run()
    app.selectbox(key=f"{key}_decision").select("decision:P01:d1").run()
    assert "Observed target arrival · Unavailable" in [c.value for c in app.caption]
    app.button(key=f"{key}_next").click().run()
    assert "Observed target arrival · 36.000 s" in [c.value for c in app.caption]
    assert "Measured first-gate wait (s) · 0.000" in [c.value for c in app.caption]
    assert app.session_state.run_output[1] == archive
    assert not app.exception


@pytest.mark.parametrize(
    ("case_id", "warning"),
    [
        ("decline_retry", "Recommendation declined"),
        ("timeout_retry", "Response timed out"),
    ],
)
def test_hold_keeps_rejected_forecast_and_never_claims_retry_arrival(case_id, warning):
    app = run_fork(case_id)
    app.button(key="result_replay_swarm_next_decision").click().run()
    assert warning in [item.value for item in app.warning]
    assert app.dataframe[1].value["Forecast arrival (s)"].iloc[0] == "24.000"
    result, _ = app.session_state.run_output
    app.selectbox(key="result_replay_swarm_cursor").select(
        len(result.trace.events)
    ).run()
    app.selectbox(key="result_replay_swarm_decision").select("decision:P01:d1").run()
    assert "Observed target arrival · Unavailable" in [c.value for c in app.caption]
    assert not app.exception


@pytest.fixture
def hand_check_engine(monkeypatch):
    """Exercise the real service and widgets with D02's hand-checked wave."""
    path = TESTS / "evaluation" / "fixtures" / "d02-hand-check.jsonl"
    events = [Event(**json.loads(line)) for line in path.read_bytes().splitlines()]
    zone, scenario = load_scenario("fork_demo", case_id="in_flight")
    controls = {
        EventType.CLOSURE: TopologyAction.CLOSE,
        EventType.REOPEN: TopologyAction.REOPEN,
    }
    changes = tuple(
        TopologyChange(
            t_ms=event.t_ms,
            action=controls[event.type],
            edge_ids=event.payload["edge_ids"],
        )
        for event in events
        if event.type in controls
    )

    # Attach optional policy evidence to the recorded recommendation and acceptance.
    recommendation = events[8]
    candidates = (
        {
            "edge_ids": recommendation.payload["chosen_edge_ids"],
            "estimate_kind": "live_eta",
            "predicted_arrival_ms": 49_000,
            "rank": 1,
            "edge_estimates": (
                {"walk_ms": 6_000, "wait_ms": 0, "commitment_tokens": ("m-earlier",)},
                {"walk_ms": 24_000, "wait_ms": 0},
                {"walk_ms": 6_000, "wait_ms": 0},
            ),
        },
        {
            "edge_ids": ("j-t",),
            "estimate_kind": "historical_score",
            "historical_score": 0.75,
        },
    )
    events[8] = replace(
        recommendation,
        payload=dict(
            recommendation.payload, observation_age_ms=0, candidates=candidates
        ),
    )
    events[9] = replace(
        events[9], payload=dict(events[9].payload, move_tokens=("m-target",))
    )
    terminal = events[-1]
    events[-1] = Event(
        run_id=terminal.run_id,
        seq=terminal.seq,
        t_ms=terminal.t_ms,
        type=EventType.TRAIL_UPDATE,
        payload={
            "move_token": "m-target",
            "edge_id": "north-t",
            "reward": 0.5,
            "score_after": 1.25,
        },
    )
    events.append(replace(terminal, seq=terminal.seq + 1))
    trace = WaveTrace(
        run_id=terminal.run_id, status=RunStatus.COMPLETED, events=tuple(events)
    )
    calls = []

    def simulate(zone, manifest, config, policy):
        calls.append((manifest, config, policy))
        return trace

    monkeypatch.setattr(
        dashboard,
        "load_scenario",
        lambda scenario_id, **kwargs: (
            zone,
            replace(scenario, topology_changes=changes),
        ),
    )
    monkeypatch.setattr(simulator, "simulate_wave", simulate, raising=False)
    return calls


def test_run_exposes_only_evidence_visible_at_the_selected_event(hand_check_engine):
    app = AppTest.from_file(APP_PATH, default_timeout=15).run()
    app.multiselect(key="policies_input").set_value([PolicyId.STATIC])
    app.button[0].click().run()

    assert not app.exception
    assert app.dataframe[0].value.iloc[0]["Pick cycle (s)"] == "75.00"
    assert "Closed directed edges" in app.warning[0].value
    cursor_key = "result_replay_static_cursor"
    assert app.selectbox(key=cursor_key).value == 7

    app.selectbox(key=cursor_key).select(9).run()
    candidates = app.dataframe[1].value
    assert candidates["Estimate"].tolist() == ["Live ETA", "Historical score"]
    assert candidates["Forecast arrival (s)"].tolist() == ["49.000", "Unavailable"]
    assert candidates["Estimated wait (s)"].tolist() == ["0.000", "Unavailable"]
    assert candidates["Used intent tokens"].tolist() == ["m-earlier", "—"]
    assert candidates["Historical score (unitless)"].tolist() == ["Unavailable", "0.75"]
    assert "Observation age · 0 ms" in [caption.value for caption in app.caption]
    assert "Observed target arrival · Unavailable" in [
        caption.value for caption in app.caption
    ]

    app.selectbox(key=cursor_key).select(21).run()
    assert "Observed target arrival · 49.000 s" in [
        caption.value for caption in app.caption
    ]
    assert "No linked trail updates recorded at this event." in [
        caption.value for caption in app.caption
    ]
    app.selectbox(key=cursor_key).select(28).run()
    assert app.dataframe[2].value.iloc[0]["Reward"] == 0.5
    assert len(hand_check_engine) == 1


def test_policy_switching_restores_cursor_and_preserves_evidence(
    hand_check_engine, monkeypatch
):
    available = (PolicyId.STATIC, PolicyId.LIVE_QUEUE)
    monkeypatch.setitem(
        policies._POLICY_FACTORIES, PolicyId.LIVE_QUEUE, policies.StaticPolicy
    )
    monkeypatch.setattr(dashboard, "AVAILABLE_POLICY_IDS", available)
    monkeypatch.setattr(service, "AVAILABLE_POLICY_IDS", available)
    app = AppTest.from_file(APP_PATH, default_timeout=15).run()
    app.button[0].click().run()
    result, archive = app.session_state.run_output
    static_call, live_call = hand_check_engine
    assert static_call[0] is live_call[0] is result.manifest
    assert static_call[2] is not live_call[2]

    static_cursor = "result_replay_static_cursor"
    app.selectbox(key=static_cursor).select(9).run()
    app.selectbox(key="result_policy").select(PolicyId.LIVE_QUEUE).run()
    assert app.selectbox(key="result_replay_live_queue_cursor").value == 7
    app.selectbox(key="result_policy").select(PolicyId.STATIC).run()
    assert app.selectbox(key=static_cursor).value == 9
    assert len(hand_check_engine) == 2

    with ZipFile(BytesIO(archive)) as bundle:
        assert (
            json.loads(bundle.read("manifest.json"))["manifest_digest"]
            == result.manifest.manifest_digest
        )
        for run in result.runs:
            prefix = run.config.policy_id
            assert (
                json.loads(bundle.read(f"{prefix}/config.json"))["policy_id"] == prefix
            )
            events = bundle.read(f"{prefix}/events.jsonl")
            assert events == b"".join(event.to_jsonl() for event in run.trace.events)
            metadata = json.loads(bundle.read(f"{prefix}/run_metadata.json"))
            assert metadata["events_sha256"] == sha256(events).hexdigest()

    monkeypatch.delattr(simulator, "simulate_wave")
    app.number_input(key="seed_input").set_value(106)
    app.button[0].click().run()
    assert "Simulation service unavailable" in app.error[0].value
    assert app.session_state.run_output == (result, archive)
    assert any(
        "Current run · Routing fork · Seed 101" in item.value for item in app.markdown
    )
    assert not app.exception


def test_incomplete_wave_keeps_download_and_missing_metrics(
    hand_check_engine, monkeypatch
):
    simulate = simulator.simulate_wave

    def interrupt(*args):
        trace = simulate(*args)
        terminal = replace(
            trace.events[-1],
            seq=5,
            t_ms=6_000,
            payload={"status": RunStatus.INCOMPLETE, "reason": "Test interruption"},
        )
        return replace(
            trace, status=RunStatus.INCOMPLETE, events=(*trace.events[:4], terminal)
        )

    monkeypatch.setattr(simulator, "simulate_wave", interrupt)
    app = AppTest.from_file(APP_PATH, default_timeout=15).run()
    app.multiselect(key="policies_input").set_value([PolicyId.STATIC])
    app.button[0].click().run()

    assert not app.exception and not app.error
    assert app.warning[0].value == "Test interruption"
    metrics = app.dataframe[0].value.iloc[0]
    assert metrics["Status"] == "Incomplete"
    assert metrics["Throughput (orders/h)"] == "Unavailable"
    assert app.get("download_button")
    _, archive = app.session_state.run_output
    with ZipFile(BytesIO(archive)) as bundle:
        assert (
            json.loads(bundle.read("run_metadata.json"))["status"]
            == RunStatus.INCOMPLETE
        )


def test_selected_policy_metrics_compare_the_same_workload_to_static():
    app = AppTest.from_file(APP_PATH, default_timeout=15).run()
    app.selectbox(key="case_input").select("long_wait")
    app.button[0].click().run()
    assert not app.exception
    assert [metric.value for metric in app.metric] == [
        "72.00",
        "20.00",
        "50.00",
        "48.00",
    ]
    app.selectbox(key="result_policy").select(PolicyId.SWARM).run()
    assert not app.exception
    assert [metric.value for metric in app.metric] == [
        "64.00",
        "0.00",
        "56.25",
        "60.00",
    ]
    assert [metric.delta for metric in app.metric] == [
        "-8.00",
        "-20.00",
        "+6.25",
        "+12.00",
    ]


def test_static_dashboard_archive_replays_through_cli(tmp_path):
    app = AppTest.from_file(APP_PATH, default_timeout=15).run()
    app.multiselect(key="policies_input").set_value([PolicyId.STATIC])
    app.button[0].click().run()
    assert not app.exception and not app.error
    _, archive = app.session_state.run_output
    with ZipFile(BytesIO(archive)) as bundle:
        for name in (
            "zone_map.json",
            "manifest.json",
            "config.json",
            "run_metadata.json",
        ):
            (tmp_path / name).write_bytes(bundle.read(name))
        expected = bundle.read("events.jsonl")
    assert (
        cli.main(
            [
                "replay",
                "--map",
                str(tmp_path / "zone_map.json"),
                "--manifest",
                str(tmp_path / "manifest.json"),
                "--config",
                str(tmp_path / "config.json"),
                "--expect-events-sha256",
                sha256(expected).hexdigest(),
                "--out",
                str(tmp_path / "replayed"),
            ]
        )
        == 0
    )
    assert (tmp_path / "replayed" / "events.jsonl").read_bytes() == expected


def test_closure_shortcuts_seek_the_actual_control_events_without_rerunning():
    app = run_fork("in_flight")
    run, archive = app.session_state.run_output
    for kind, time_ms in [(EventType.CLOSURE, 10_000), (EventType.REOPEN, 30_000)]:
        app.button(key=f"result_replay_swarm_{kind}").click().run()
        assert not app.exception
        cursor = app.selectbox(key="result_replay_swarm_cursor").value
        event = run.trace.events[cursor - 1]
        assert event.type == kind and event.t_ms == time_ms
        assert app.session_state.run_output[1] == archive


def test_new_comparison_starts_with_its_own_first_policy_and_event():
    app = AppTest.from_file(APP_PATH, default_timeout=15).run()
    app.selectbox(key="case_input").select("long_wait")
    app.button[0].click().run()
    app.selectbox(key="result_policy").select(PolicyId.SWARM).run()
    app.selectbox(key="result_replay_swarm_cursor").select(66).run()
    app.selectbox(key="case_input").select("in_flight")
    app.button[0].click().run()
    assert app.selectbox(key="result_policy").value == PolicyId.STATIC
    app.button(key="result_replay_static_CLOSURE").click().run()
    assert app.selectbox(key="result_replay_static_cursor").value == 18
    assert "Closed directed edges" in app.warning[0].value
    assert not app.exception


def test_stale_shortcut_focuses_the_picker_and_corresponding_recommendation():
    app = AppTest.from_file(APP_PATH, default_timeout=30).run()
    app.selectbox(key="scenario_input").select(ScenarioId.SPARSE).run()
    app.number_input(key="seed_input").set_value(1001)
    app.multiselect(key="policies_input").set_value([PolicyId.SWARM])
    app.button[0].click().run()
    app.button(key="result_replay_swarm_STALE_FALLBACK").click().run()
    assert not app.exception
    assert app.selectbox(key="result_replay_swarm_picker").value == "P04"
    assert app.selectbox(key="result_replay_swarm_cursor").value == 281
    assert any("decision:P04:d6" in title.value for title in app.subheader)
