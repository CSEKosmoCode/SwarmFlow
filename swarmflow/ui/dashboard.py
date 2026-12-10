"""Run setup and submission state for the reviewer dashboard."""

from dataclasses import dataclass

import streamlit as st

from swarmflow.domain import PolicyId, ScenarioId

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
MIN_SEED = 0
MAX_SEED = 999_999


@dataclass(frozen=True, slots=True, kw_only=True)
class RunSettings:
    scenario_id: ScenarioId
    workload_seed: int
    policy_ids: tuple[PolicyId, ...]


def render_run_form() -> RunSettings | None:
    with st.form("run_setup"):
        st.subheader("Run setup", anchor=False)
        scenario_column, seed_column = st.columns([2, 1])
        scenario_id = scenario_column.selectbox(
            "Scenario",
            options=tuple(SCENARIO_LABELS),
            format_func=SCENARIO_LABELS.__getitem__,
            key="scenario_input",
            required=True,
        )
        seed = seed_column.number_input(
            "Workload seed",
            min_value=MIN_SEED,
            max_value=MAX_SEED,
            value=101,
            step=1,
            key="seed_input",
            help="Reuse a seed to reproduce the same synthetic workload.",
            required=True,
        )
        policy_ids = st.multiselect(
            "Routing policies",
            options=tuple(POLICY_LABELS),
            default=DEFAULT_POLICIES,
            format_func=POLICY_LABELS.__getitem__,
            key="policies_input",
        )
        st.caption("Static shortest distance is the comparison baseline.")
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
        )
    return None


def submit_run(settings: RunSettings) -> None:
    # Keep submitted settings separate from the widgets so reruns preserve them.
    st.session_state.submitted_settings = settings
    st.session_state.run_error = (
        "Simulation service unavailable. Your settings are saved for this session."
    )


def render_run_status() -> None:
    st.subheader("Results", anchor=False)
    error = st.session_state.get("run_error")
    settings = st.session_state.get("submitted_settings")
    if error:
        st.error(error)
    else:
        st.info("Results will appear here once the simulation service is connected.")

    if settings is not None:
        st.markdown("**Last submitted settings**")
        st.write(
            f"{SCENARIO_LABELS[settings.scenario_id]} · Seed {settings.workload_seed}"
        )
        st.caption(
            ", ".join(POLICY_LABELS[policy_id] for policy_id in settings.policy_ids)
        )


def render_dashboard() -> None:
    st.set_page_config(page_title="SwarmFlow", layout="centered")
    st.title("SwarmFlow", anchor=False)
    st.caption("Synthetic warehouse data")
    st.write("Compare picking routes under aisle congestion and closures.")

    submitted = render_run_form()
    if submitted is not None:
        submit_run(submitted)

    render_run_status()
