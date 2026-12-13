"""Show the published synthetic benchmark separately from the live session."""

import csv
import json
from hashlib import sha256
from pathlib import Path

import streamlit as st

from swarmflow.domain import PolicyId, ScenarioId

EVIDENCE = Path(__file__).resolve().parents[2] / "docs" / "submission" / "heldout_v1"
METRICS = {
    "pick_cycle_time_s": "Cycle (s)",
    "congestion_wait_s": "Wait (s)",
    "throughput_orders_per_hour": "Orders/hour",
    "walking_distance_m": "Metres/order",
}


def _read_snapshot() -> tuple[dict, list[dict[str, str]], list[dict[str, str]]]:
    # A partial download must never appear as a smaller, successful benchmark.
    checksums = (EVIDENCE / "checksums.sha256").read_text().splitlines()
    expected = {name: digest for digest, name in (line.split() for line in checksums)}

    def verified(name: str) -> str:
        data = (EVIDENCE / name).read_bytes()
        if sha256(data).hexdigest() != expected.get(name):
            raise ValueError(f"Unexpected benchmark digest for {name}")
        return data.decode("utf-8")

    return (
        json.loads(verified("plan.json")),
        list(csv.DictReader(verified("coverage.csv").splitlines())),
        list(csv.DictReader(verified("paired_summary.csv").splitlines())),
    )


def _change(row: dict[str, str]) -> str:
    if not row["ratio_median"]:
        return "Unavailable"
    return f"{float(row['ratio_median']) - 1:+.2%}"


def render_benchmark(scenarios: dict[str, str], policies: dict[str, str]) -> None:
    st.subheader("Frozen benchmark", anchor=False)
    try:
        plan, coverage, summary = _read_snapshot()
    except (OSError, ValueError, csv.Error):
        st.info("Benchmark files unavailable. Live comparisons still work.")
        return

    valid = sum(int(row["valid"]) for row in coverage)
    measured = {case["scenario_id"] for case in plan["workloads"]}
    seeds = {case["workload_seed"] for case in plan["workloads"]}
    st.caption(
        f"Recorded synthetic results · {valid}/{plan['planned_runs']} valid waves"
        f" · {len(seeds)} seeds per scenario · Build {plan['source_revision'][:7]}"
    )
    baseline = st.selectbox(
        "Compare SwarmFlow against",
        [policy for policy in plan["policies"] if policy != PolicyId.SWARM],
        format_func=policies.__getitem__,
        key="benchmark_baseline",
    )
    # The report takes the median of matched ratios, not a ratio of two medians.
    pairs = {
        (row["scenario_id"], row["metric"]): row
        for row in summary
        if row["baseline"] == baseline and row["candidate"] == PolicyId.SWARM
    }
    st.write(
        "Median change on the same workloads. Lower cycle time, wait and distance are better. Higher throughput is better."
    )
    st.table(
        [
            {
                "Scenario": label,
                **{
                    name: _change(pairs[scenario, metric])
                    for metric, name in METRICS.items()
                },
            }
            for scenario, label in scenarios.items()
            if scenario in measured
        ]
    )
    st.subheader("Peak congestion", anchor=False)
    rows = []
    for metric, name in METRICS.items():
        pair = pairs[ScenarioId.PEAK, metric]
        row = {"Measure": name}
        for field, label in (
            ("baseline_value", policies[baseline]),
            ("candidate_value", "SwarmFlow"),
            ("delta", "Paired difference"),
        ):
            value = pair[f"{field}_median"]
            row[label] = f"{float(value):,.2f}" if value else "Unavailable"
        row["Valid ratios"] = f"{pair['ratio_pairs']}/{pair['planned_pairs']}"
        if pair["target_ratio"]:
            rule = "≥" if pair["higher_is_better"] == "True" else "≤"
            row["Target vs static"] = f"{rule} {float(pair['target_ratio']):.2f}×"
            row["Seeds meeting target"] = (
                f"{pair['seeds_meeting_target']}/{pair['ratio_pairs']}"
            )
        rows.append(row)
    st.table(rows)
    st.caption(
        "Each column is a separate median. Each paired difference is SwarmFlow minus the selected baseline on one seed. The live controls do not change these results."
    )
