"""Display one submitted comparison and its original evidence."""

from io import BytesIO
from zipfile import ZipFile

import streamlit as st

from swarmflow.domain import EventType, PolicyId
from swarmflow.metrics import WaveMetrics
from swarmflow.service import PairedResult, RunResult
from swarmflow.ui.replay_panel import render_replay

type WaveResult = RunResult | PairedResult
THROUGHPUT = "Throughput (orders/h)"


def _metric(value: float | None) -> str:
    return "Unavailable" if value is None else f"{value:,.2f}"


def _kpis(metrics: WaveMetrics) -> dict[str, float | None]:
    return {
        "Pick cycle (s)": metrics.pick_cycle_time_s,
        "Queue wait (s)": metrics.congestion_wait_s,
        THROUGHPUT: metrics.throughput_orders_per_hour,
        "Walked (m/order)": metrics.walking_distance_m,
    }


def _selected_metrics(run: RunResult, static: RunResult | None) -> None:
    metrics = run.evaluation.metrics
    if not metrics.valid_for_comparison:
        return
    baseline = {}
    if (
        static is not None
        and static is not run
        and static.evaluation.metrics.valid_for_comparison
    ):
        baseline = _kpis(static.evaluation.metrics)
        st.caption(
            "Changes show the difference from static routing on this workload, in the units shown."
        )
    with st.container(horizontal=True):
        for label, value in _kpis(metrics).items():
            reference = baseline.get(label)
            difference = (
                None
                if reference is None or value is None
                else round(value - reference, 2)
            )
            st.metric(
                "Orders/hour" if label == THROUGHPUT else label,
                _metric(value),
                delta=f"{difference:+,.2f}" if difference else None,
                delta_color="normal" if label == THROUGHPUT else "inverse",
                width=160,
                border=True,
            )


def _comparison_row(label: str, run: RunResult) -> dict[str, str]:
    metrics = run.evaluation.metrics
    return {
        "Policy": label,
        "Status": metrics.status.capitalize(),
        "Completed orders": f"{metrics.completed_orders}/{metrics.assigned_orders}",
        "Audit": "Passed" if run.evaluation.invariants.passed else "Issues found",
        **{name: _metric(value) for name, value in _kpis(metrics).items()},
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
    if manifest.case_id:
        st.caption(f"Fork case · {manifest.case_id.replace('_', ' ').capitalize()}")
    st.dataframe(
        [_comparison_row(policy_labels[run.config.policy_id], run) for run in runs],
        hide_index=True,
        width="stretch",
    )
    case = f"-{manifest.case_id}" if manifest.case_id else ""
    filename = f"swarmflow-{manifest.scenario_id}{case}-{manifest.workload_seed}"
    # Use the exact exported measurements, including full precision and run IDs.
    with st.container(horizontal=True), ZipFile(BytesIO(archive)) as evidence:
        st.download_button(
            "Download run evidence",
            data=archive,
            file_name=f"{filename}.zip",
            mime="application/zip",
            on_click="ignore",
        )
        st.download_button(
            "Download metrics CSV",
            data=evidence.read("metrics.csv"),
            file_name=f"{filename}.csv",
            mime="text/csv",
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
    st.caption(f"{policy_labels[policy_id]} · Run ID · {run.trace.run_id}")
    _selected_metrics(run, by_policy.get(PolicyId.STATIC))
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
