from pathlib import Path

from streamlit.testing.v1 import AppTest

from swarmflow.domain import PolicyId, ScenarioId
from swarmflow.ui.dashboard import MAX_SEED, MIN_SEED, RunSettings

APP_PATH = Path(__file__).resolve().parents[2] / "app.py"


def test_dashboard_starts_with_bounded_controls_and_an_empty_result():
    app = AppTest.from_file(APP_PATH).run()

    assert not app.exception
    assert app.title[0].value == "SwarmFlow"
    assert "Synthetic warehouse data" in [item.value for item in app.caption]
    assert any("comparison baseline" in item.value for item in app.caption)
    scenario = app.selectbox(key="scenario_input")
    assert scenario.value == ScenarioId.FORK_DEMO
    assert scenario.options == [
        "Routing fork",
        "Normal",
        "Peak congestion",
        "Aisle closure",
        "Sparse observations",
    ]
    seed = app.number_input(key="seed_input")
    assert (seed.min, seed.max, seed.value) == (MIN_SEED, MAX_SEED, 101)
    policies = app.multiselect(key="policies_input")
    assert policies.value == [PolicyId.STATIC, PolicyId.LIVE_QUEUE, PolicyId.SWARM]
    assert policies.options == [
        "Static shortest distance",
        "Live queue-aware",
        "Ant trails",
        "SwarmFlow",
        "SwarmFlow without trails",
    ]
    assert "Results will appear here" in app.info[0].value
    assert "submitted_settings" not in app.session_state


def test_submission_retains_settings_and_shows_unavailable_service():
    app = AppTest.from_file(APP_PATH).run()
    app.selectbox(key="scenario_input").select(ScenarioId.CLOSURE)
    app.number_input(key="seed_input").set_value(106)
    app.multiselect(key="policies_input").set_value([PolicyId.SWARM_NO_TRAIL])
    app.button[0].click().run()

    assert not app.exception
    assert app.session_state.submitted_settings == RunSettings(
        scenario_id=ScenarioId.CLOSURE,
        workload_seed=106,
        policy_ids=(PolicyId.SWARM_NO_TRAIL,),
    )
    assert "Simulation service unavailable" in app.error[0].value
    assert "Aisle closure · Seed 106" in [item.value for item in app.markdown]
    assert "SwarmFlow without trails" in [item.value for item in app.caption]


def test_edits_and_invalid_attempts_preserve_the_last_submitted_settings():
    app = AppTest.from_file(APP_PATH).run()
    app.button[0].click().run()
    original = app.session_state.submitted_settings

    app.number_input(key="seed_input").set_value(MAX_SEED).run()
    assert app.session_state.submitted_settings == original
    assert "Routing fork · Seed 101" in [item.value for item in app.markdown]

    app.selectbox(key="scenario_input").select(ScenarioId.PEAK)
    app.number_input(key="seed_input").set_value(MAX_SEED)
    app.multiselect(key="policies_input").set_value([])
    app.button[0].click().run()
    assert app.error[0].value == "Select at least one routing policy."
    assert app.session_state.submitted_settings == original

    app.multiselect(key="policies_input").set_value([PolicyId.STATIC])
    app.button[0].click().run()
    assert app.session_state.submitted_settings == RunSettings(
        scenario_id=ScenarioId.PEAK,
        workload_seed=MAX_SEED,
        policy_ids=(PolicyId.STATIC,),
    )
    assert "Simulation service unavailable" in app.error[0].value


def test_submitted_settings_are_session_local():
    first = AppTest.from_file(APP_PATH).run()
    first.button[0].click().run()
    second = AppTest.from_file(APP_PATH).run()

    assert "submitted_settings" in first.session_state
    assert "submitted_settings" not in second.session_state
    assert not second.error
