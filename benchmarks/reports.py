"""Paired differences and pre-registered targets for synthetic warehouse waves."""

import csv
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from statistics import median

from benchmarks.suites import POLICIES
from swarmflow.domain import PolicyId, RunStatus, ScenarioId

# Each comparison is (baseline, candidate). Keep the simpler comparators visible.
COMPARISONS = (
    (PolicyId.STATIC, PolicyId.LIVE_QUEUE),
    (PolicyId.STATIC, PolicyId.ANT_TRAILS),
    (PolicyId.STATIC, PolicyId.SWARM),
    (PolicyId.STATIC, PolicyId.SWARM_NO_TRAIL),
    (PolicyId.LIVE_QUEUE, PolicyId.SWARM),
    (PolicyId.ANT_TRAILS, PolicyId.SWARM),
    (PolicyId.SWARM_NO_TRAIL, PolicyId.SWARM),
)


@dataclass(frozen=True, slots=True)
class Target:
    ratio: float
    higher_is_better: bool = False

    def met(self, ratio: float | None) -> bool | None:
        if ratio is None:
            return None
        return ratio >= self.ratio if self.higher_is_better else ratio <= self.ratio


PEAK_TARGETS = {
    "pick_cycle_time_s": Target(0.85),
    "congestion_wait_s": Target(0.80),
    "throughput_orders_per_hour": Target(1.10, higher_is_better=True),
    "walking_distance_m": Target(1.05),
}


def paired_rows(rows: list[dict]) -> list[dict]:
    groups = defaultdict(dict)
    for row in rows:
        key = row["scenario_id"], row["workload_seed"]
        policy = row["policy_id"]
        if policy in groups[key]:
            raise ValueError(f"Duplicate policy {policy} for {key}.")
        groups[key][policy] = row

    pairs = []
    for (scenario, seed), runs in groups.items():
        if runs.keys() != set(POLICIES):
            raise ValueError(f"Missing or unexpected policies for {scenario}/{seed}.")
        if len({(r["manifest_digest"], r["routing_seed"]) for r in runs.values()}) != 1:
            raise ValueError(
                f"Unmatched workloads or routing seeds for {scenario}/{seed}."
            )
        for baseline, candidate in COMPARISONS:
            control, trial = runs[baseline], runs[candidate]
            valid = control["valid_for_comparison"] and trial["valid_for_comparison"]
            apply_targets = (
                scenario == ScenarioId.PEAK
                and baseline == PolicyId.STATIC
                and candidate == PolicyId.SWARM
            )
            for metric, target in PEAK_TARGETS.items():
                base, value = control.get(metric), trial.get(metric)
                # A zero baseline is a real observation. Only the ratio is undefined.
                delta = value - base if valid else None
                ratio = value / base if valid and base != 0 else None
                pairs.append(
                    {
                        "scenario_id": scenario,
                        "workload_seed": seed,
                        "manifest_digest": control["manifest_digest"],
                        "baseline": baseline,
                        "candidate": candidate,
                        "baseline_run_id": control.get("run_id"),
                        "candidate_run_id": trial.get("run_id"),
                        "metric": metric,
                        "higher_is_better": target.higher_is_better,
                        "baseline_value": base,
                        "candidate_value": value,
                        "valid_pair": valid,
                        "zero_baseline": base == 0,
                        "delta": delta,
                        "ratio": ratio,
                        "target_ratio": target.ratio if apply_targets else None,
                        "target_met": target.met(ratio) if apply_targets else None,
                    }
                )
    return pairs


def paired_summary(pairs: list[dict]) -> list[dict]:
    keys = ("scenario_id", "baseline", "candidate", "metric", "higher_is_better")
    groups = defaultdict(list)
    for pair in pairs:
        groups[tuple(pair[key] for key in keys)].append(pair)

    summaries = []
    for identity, group in groups.items():
        valid = [p for p in group if p["valid_pair"]]
        target = group[0]["target_ratio"]
        summary = dict(zip(keys, identity, strict=True))
        summary.update(
            planned_pairs=len(group),
            valid_pairs=len(valid),
            ratio_pairs=sum(p["ratio"] is not None for p in valid),
            zero_baselines=sum(p["zero_baseline"] for p in valid),
        )
        for field in ("baseline_value", "candidate_value", "delta", "ratio"):
            values = [p[field] for p in valid if p[field] is not None]
            for statistic in (min, median, max):
                summary[f"{field}_{statistic.__name__}"] = (
                    statistic(values) if values else None
                )
        summary.update(
            target_ratio=target,
            seeds_meeting_target=sum(p["target_met"] is True for p in valid)
            if target
            else None,
            median_meets_target=PEAK_TARGETS[summary["metric"]].met(
                summary["ratio_median"]
            )
            if target is not None
            else None,
        )
        summaries.append(summary)
    return summaries


def _write_csv(path: Path, rows: list[dict]) -> None:
    # A crashed policy has no run ID or measurements. Preserve its empty cells.
    columns = dict.fromkeys(key for row in rows for key in row)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=tuple(columns), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def write_reports(output: Path, rows: list[dict]) -> None:
    _write_csv(output / "metrics.csv", rows)
    pairs = paired_rows(rows)
    _write_csv(output / "pairs.csv", pairs)
    _write_csv(output / "paired_summary.csv", paired_summary(pairs))

    groups = defaultdict(list)
    for row in rows:
        groups[row["scenario_id"], row["policy_id"]].append(row)
    coverage = []
    for (scenario, policy), runs in groups.items():
        coverage.append(
            {
                "scenario_id": scenario,
                "policy_id": policy,
                "planned": len(runs),
                "traces": sum(r.get("run_id") is not None for r in runs),
                "completed": sum(r["status"] == RunStatus.COMPLETED for r in runs),
                "incomplete": sum(r["status"] == RunStatus.INCOMPLETE for r in runs),
                "failed": sum(r["status"] == RunStatus.FAILED for r in runs),
                "invariant_failures": sum(
                    bool(r.get("invariant_issues")) for r in runs
                ),
                "valid": sum(r["valid_for_comparison"] for r in runs),
            }
        )
    _write_csv(output / "coverage.csv", coverage)
