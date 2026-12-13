"""Run setup and submission state for the reviewer dashboard."""

from dataclasses import dataclass
from platform import python_implementation, python_version

import streamlit as st

from swarmflow.domain import PolicyId, RunConfig, ScenarioId
from swarmflow.evidence import build_evidence_zip
from swarmflow.fixtures import generate_workload, load_scenario
from swarmflow.policies import AVAILABLE_POLICY_IDS
from swarmflow.service import SimulatorUnavailable, compare_wave, run_wave
from swarmflow.ui.benchmark_panel import render_benchmark
from swarmflow.ui.results import render_results

SCENARIO_LABELS = {
    ScenarioId.FORK_DEMO: "Routing fork",
    ScenarioId.NORMAL: "Normal",
    ScenarioId.PEAK: "Peak congestion",
    ScenarioId.CLOSURE: "Aisle closure",
    ScenarioId.SPARSE: "Sparse observations",
}
POLICY_LABELS = {
    PolicyId.STATIC: "Static shortest distance",
    PolicyId.LIVE_QUEUE: "Live queue-aware",
    PolicyId.ANT_TRAILS: "Ant trails",
    PolicyId.SWARM: "SwarmFlow",
    PolicyId.SWARM_NO_TRAIL: "SwarmFlow without trails",
}
DEFAULT_POLICIES = (PolicyId.STATIC, PolicyId.LIVE_QUEUE, PolicyId.SWARM)
FORK_CASES = {
    "clear": "Clear aisle",
    "short_wait": "Short queue · 5 s",
    "tie": "Equal travel times · 12 s wait",
    "long_wait": "Bypass opportunity · 20 s wait",
    "direct_closed": "Direct aisle closed",
    "both_closed": "No permitted route",
    "disconnected": "Hold and reopen",
    "in_flight": "Closure during traversal",
    "decline_retry": "Picker declines and retries",
    "timeout_retry": "Response timeout and retry",
}
MIN_SEED = 0
MAX_SEED = 999_999


@dataclass(frozen=True, slots=True, kw_only=True)
class RunSettings:
    scenario_id: ScenarioId
    workload_seed: int
    policy_ids: tuple[PolicyId, ...]
    case_id: str | None = None


def render_run_form() -> RunSettings | None:
    available = tuple(
        policy for policy in POLICY_LABELS if policy in AVAILABLE_POLICY_IDS
    )
    st.subheader("Run setup", anchor=False)
    # Change the relevant controls immediately, but simulate only on submission.
    scenario_id = st.selectbox(
        "Scenario",
        options=tuple(SCENARIO_LABELS),
        format_func=SCENARIO_LABELS.__getitem__,
        key="scenario_input",
    )
    with st.form("run_setup"):
        case_id = None
        seed_input, policy_input = st.columns([1, 2])
        if scenario_id == ScenarioId.FORK_DEMO:
            case_id = seed_input.selectbox(
                "Routing fork case",
                tuple(FORK_CASES),
                format_func=FORK_CASES.__getitem__,
                key="case_input",
            )
        seed = seed_input.number_input(
            "Workload seed",
            min_value=MIN_SEED,
            max_value=MAX_SEED,
            value=101,
            step=1,
            key="seed_input",
            help="Reuse a seed to reproduce the same synthetic workload.",
            required=True,
        )
        policy_ids = policy_input.multiselect(
            "Routing policies",
            options=available,
            default=tuple(policy for policy in DEFAULT_POLICIES if policy in available),
            format_func=POLICY_LABELS.__getitem__,
            key="policies_input",
        )
        policy_input.caption("Static shortest distance is the comparison baseline.")
        if scenario_id == ScenarioId.FORK_DEMO:
            policy_input.caption(
                "Try Bypass opportunity to see when a longer walk gets a picker there sooner."
            )
        submitted = st.form_submit_button("Run comparison", type="primary")

    if not submitted:
        return None
    if scenario_id is None:
        st.session_state.run_error = "Select a scenario."
    elif type(seed) is not int or not MIN_SEED <= seed <= MAX_SEED:
        st.session_state.run_error = (
            f"Enter a whole-number seed from {MIN_SEED} to {MAX_SEED:,}."
        )
    elif not policy_ids:
        st.session_state.run_error = "Select at least one routing policy."
    else:
        return RunSettings(
            scenario_id=scenario_id,
            workload_seed=seed,
            policy_ids=tuple(policy_ids),
            case_id=case_id if scenario_id == ScenarioId.FORK_DEMO else None,
        )
    return None


def submit_run(settings: RunSettings) -> None:
    st.session_state.submitted_settings = settings
    try:
        with st.spinner("Simulating the warehouse wave…"):
            zone, scenario = load_scenario(
                settings.scenario_id, case_id=settings.case_id
            )
            manifest = generate_workload(zone, scenario, settings.workload_seed)
            runtime = {
                "python": python_version(),
                "implementation": python_implementation(),
            }
            configs = tuple(
                RunConfig(
                    policy_id=policy_id,
                    routing_seed=settings.workload_seed,
                    runtime_versions=runtime,
                )
                for policy_id in settings.policy_ids
            )
            result = (
                run_wave(zone, manifest, configs[0])
                if len(configs) == 1
                else compare_wave(zone, manifest, configs)
            )
            archive = build_evidence_zip(result)
    except SimulatorUnavailable:
        st.session_state.run_error = (
            "Simulation service unavailable. Check the installation and try again."
        )
        return
    except (ValueError, OSError) as error:
        st.session_state.run_error = str(error)
        return

    # Set the result and download together, then clear the previous result's controls.
    st.session_state.run_output = (result, archive)
    st.session_state.run_error = None
    for key in tuple(st.session_state):
        if key == "result_policy" or key.startswith("result_replay_"):
            del st.session_state[key]
    # Reset the browser's selection as well as Python's cached replay state.
    if len(settings.policy_ids) > 1:
        st.session_state.result_policy = settings.policy_ids[0]


def render_run_status() -> None:
    st.subheader("Results", anchor=False)
    error = st.session_state.get("run_error")
    settings = st.session_state.get("submitted_settings")
    output = st.session_state.get("run_output")
    if error:
        st.error(error)
    if output is not None:
        result, archive = output
        render_results(
            result, archive, SCENARIO_LABELS[result.manifest.scenario_id], POLICY_LABELS
        )
    elif settings is not None:
        st.markdown("**Last submitted settings**")
        st.write(
            f"{SCENARIO_LABELS[settings.scenario_id]} · Seed {settings.workload_seed}"
        )
        st.caption(
            ", ".join(POLICY_LABELS[policy_id] for policy_id in settings.policy_ids)
        )
    elif not error:
        st.info("Results will appear here after you run a scenario.")


def render_dashboard() -> None:
    st.set_page_config(page_title="SwarmFlow", layout="wide")
    st.title("SwarmFlow", anchor=False)
    st.caption("Synthetic warehouse data")
    st.write("Compare picking routes under aisle congestion and closures.")

    live, benchmark = st.tabs(["Live comparison", "Held-out results"])
    with live:
        submitted = render_run_form()
        if submitted is not None:
            submit_run(submitted)
        render_run_status()
    with benchmark:
        render_benchmark(SCENARIO_LABELS, POLICY_LABELS)
