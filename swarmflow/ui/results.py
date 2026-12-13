"""Display one submitted comparison and its original evidence."""

import streamlit as st

from swarmflow.domain import EventType
from swarmflow.service import PairedResult, RunResult
from swarmflow.ui.replay_panel import render_replay

type WaveResult = RunResult | PairedResult


def _metric(value: float | None) -> str:
    return "Unavailable" if value is None else f"{value:,.2f}"


def _comparison_row(label: str, run: RunResult) -> dict[str, str]:
    metrics = run.evaluation.metrics
    return {
        "Policy": label,
        "Status": metrics.status.capitalize(),
        "Completed orders": f"{metrics.completed_orders}/{metrics.assigned_orders}",
        "Audit": "Passed" if run.evaluation.invariants.passed else "Issues found",
        "Pick cycle (s)": _metric(metrics.pick_cycle_time_s),
        "Queue wait (s)": _metric(metrics.congestion_wait_s),
        "Throughput (orders/h)": _metric(metrics.throughput_orders_per_hour),
        "Walked (m/order)": _metric(metrics.walking_distance_m),
        "Hold (s/order)": _metric(metrics.mean_hold_s),
    }


def render_results(
    result: WaveResult,
    archive: bytes,
    scenario_label: str,
    policy_labels: dict[str, str],
) -> None:
    runs = (result,) if isinstance(result, RunResult) else result.runs
    manifest = result.manifest
    st.markdown(f"**Current run · {scenario_label} · Seed {manifest.workload_seed}**")
    st.dataframe(
        [_comparison_row(policy_labels[run.config.policy_id], run) for run in runs],
        hide_index=True,
        width="stretch",
    )
    st.download_button(
        "Download run evidence",
        data=archive,
        file_name=f"swarmflow-{manifest.scenario_id}-{manifest.workload_seed}.zip",
        mime="application/zip",
        on_click="ignore",
    )

    by_policy = {run.config.policy_id: run for run in runs}
    policy_id = next(iter(by_policy))
    if len(by_policy) > 1:
        policy_id = st.selectbox(
            "Policy to replay",
            tuple(by_policy),
            format_func=policy_labels.__getitem__,
            key="result_policy",
        )
    run = by_policy[policy_id]
    metrics = run.evaluation.metrics
    if not metrics.valid_for_comparison:
        st.warning(
            metrics.termination_reason
            or "This wave has no valid full-wave comparison metrics."
        )
    if issues := run.evaluation.invariants.issues:
        with st.expander("Invariant issues"):
            for issue in issues:
                location = (
                    f" · Event #{issue.event_seq}"
                    if issue.event_seq is not None
                    else ""
                )
                st.write(f"{issue.code}{location} · {issue.message}")

    events = run.trace.events
    first_decision = next(
        (
            index
            for index, event in enumerate(events, start=1)
            if event.type in (EventType.RECOMMEND, EventType.HOLD_ALERT)
        ),
        0,
    )
    render_replay(
        run.zone, events, key=f"result_replay_{policy_id}", initial_index=first_decision
    )
