"""D05 suite integrity and D06 coverage, including invalid and zero-baseline pairs."""

import csv
import json
from dataclasses import asdict, replace
from hashlib import sha256

import pytest

from benchmarks import batch, suites
from benchmarks.reports import paired_rows, paired_summary
from benchmarks.suites import POLICIES, Suite
from swarmflow import cli, simulator
from swarmflow.domain import EventType, PolicyId, RunStatus, ScenarioId
from swarmflow.fixtures import generate_workload, load_scenario
from swarmflow.policy_defaults import DEFAULTS


def read_rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


@pytest.mark.parametrize(("release_ms", "elapsed_s"), [(10_000, 104), (80_000, 132)])
def test_free_flow_bounds_keep_service_returns_and_picker_availability(
    release_ms, elapsed_s
):
    zone, scenario = load_scenario("fork_demo", case_id="long_wait")
    manifest = generate_workload(zone, scenario, 101)
    first = manifest.orders[0]
    second = replace(first, order_id="second", release_at_ms=release_ms)
    case = suites.Workload(
        zone=zone, manifest=replace(manifest, orders=(second, first)), configs=()
    )
    # Even with no contention the picker walks 24 s each way and picks for 4 s.
    bounds = batch.free_flow_bounds(case)
    assert bounds["cycle_floor_s"] == 52
    assert bounds["throughput_ceiling_orders_per_hour"] == pytest.approx(
        7200 / elapsed_s
    )


@pytest.mark.parametrize(
    ("suite", "seeds"),
    [(Suite.DEVELOPMENT, range(101, 107)), (Suite.HELD_OUT, range(1001, 1021))],
)
def test_plan_is_complete_before_any_wave_runs(tmp_path, monkeypatch, suite, seeds):
    monkeypatch.setattr(batch, "run_wave", lambda *args: pytest.fail("Plan only"))
    monkeypatch.setattr(batch, "source_revision", lambda: "a" * 40)
    output = tmp_path / "plan"
    args = ["batch", "--suite", suite, "--out", str(output), "--plan-only"]
    assert cli.main(args) == 0
    plan = json.loads((output / "plan.json").read_bytes())
    assert plan["source_revision"] == "a" * 40
    assert plan["planned_runs"] == 4 * len(seeds) * 5
    assert plan["policies"] == list(PolicyId)
    assert plan["runtime_versions"]["python"]
    assert set(plan["lock_sha256"]) == {"requirements.txt", "requirements-dev.txt"}
    cases = plan["workloads"]
    assert (
        len({case["manifest_digest"] for case in cases}) == len(cases) == 4 * len(seeds)
    )
    assert {(case["scenario_id"], case["workload_seed"]) for case in cases} == {
        (scenario, seed)
        for scenario in ("normal", "peak", "closure", "sparse")
        for seed in seeds
    }
    for case in cases:
        configs = case["configs"]
        assert [config["policy_id"] for config in configs] == list(PolicyId)
        assert {config["routing_seed"] for config in configs} == {case["workload_seed"]}
        assert configs[0]["parameters"] == {}
        assert all(config["parameters"] == asdict(DEFAULTS) for config in configs[1:])
    assert cli.main(args) == 2  # Keep the original evidence directory intact.


@pytest.mark.parametrize("revision", [None, "b" * 40 + "-dirty"])
def test_held_out_execution_needs_a_frozen_build(tmp_path, monkeypatch, revision):
    monkeypatch.setattr(batch, "source_revision", lambda: revision)
    output = tmp_path / "results"
    assert cli.main(["batch", "--suite", "heldout_v1", "--out", str(output)]) == 2
    assert not output.exists()


@pytest.fixture
def fork_suite(monkeypatch):
    # Use the real engine on a small fixture. The release suites exclude the fork.
    monkeypatch.setattr(suites, "SCENARIOS", (ScenarioId.FORK_DEMO,))
    monkeypatch.setitem(suites.SEEDS, Suite.DEVELOPMENT, range(101, 103))


def run_development(output, workers=1):
    return cli.main(
        [
            "batch",
            "--suite",
            "development_v1",
            "--out",
            str(output),
            "--workers",
            str(workers),
        ]
    )


def test_development_horizon_only_changes_both_swarm_configs(tmp_path, fork_suite):
    out = tmp_path / "trial"
    args = ["batch", "--suite", "development_v1", "--plan-only", "--out", str(out)]
    assert cli.main([*args, "--commitment-horizon-ms", "24000"]) == 0
    plan = json.loads((out / "plan.json").read_bytes())
    for workload in plan["workloads"]:
        for config in workload["configs"]:
            policy = config["policy_id"]
            expected = {} if policy == PolicyId.STATIC else asdict(DEFAULTS)
            if policy in (PolicyId.SWARM, PolicyId.SWARM_NO_TRAIL):
                expected["commitment_horizon_ms"] = 24_000
            assert config["parameters"] == expected


@pytest.mark.parametrize(
    ("suite", "value"), [("heldout_v1", "24000"), ("development_v1", "-1")]
)
def test_invalid_horizon_trial_creates_no_evidence(tmp_path, suite, value):
    out = tmp_path / "trial"
    args = ["batch", "--suite", suite, "--plan-only", "--out", str(out)]
    assert cli.main([*args, "--commitment-horizon-ms", value]) == 2
    assert not out.exists()


def test_parallel_and_sequential_exports_are_identical(tmp_path, fork_suite):
    first, second = tmp_path / "first", tmp_path / "second"
    assert run_development(first) == run_development(second, workers=2) == 0
    checksums = (first / "checksums.sha256").read_bytes()
    assert (second / "checksums.sha256").read_bytes() == checksums
    for entry in checksums.decode().splitlines():
        digest, name = entry.split("  ", 1)
        assert sha256((first / name).read_bytes()).hexdigest() == digest
    rows = read_rows(first / "metrics.csv")
    assert len(rows) == len({row["run_id"] for row in rows}) == 10
    for row in rows:
        folder = first / row["evidence"]
        metadata = json.loads((folder / "run_metadata.json").read_bytes())
        for key in ("run_id", "manifest_digest", "config_digest", "events_sha256"):
            assert row[key] == metadata[key]
        assert row["valid_for_comparison"] == "True"
        assert float(row["cycle_floor_s"]) <= float(row["pick_cycle_time_s"])
        assert float(row["throughput_ceiling_orders_per_hour"]) >= float(
            row["throughput_orders_per_hour"]
        )
        sampled = row["policy_id"] in (
            PolicyId.ANT_TRAILS,
            PolicyId.SWARM,
            PolicyId.SWARM_NO_TRAIL,
        )
        attempts = int(row["recommendations"]) * DEFAULTS.ant_attempts if sampled else 0
        assert int(row["ant_attempts"]) == attempts
        assert (
            0
            <= int(row["new_ant_paths"])
            <= int(row["completed_ant_walks"])
            <= attempts
        )


def test_damaged_export_stops_the_report(tmp_path, fork_suite, monkeypatch, capsys):
    write = batch.write_evidence

    def truncate_log(run, path):
        write(run, path)
        (path / "events.jsonl").write_bytes(b"")

    monkeypatch.setattr(batch, "write_evidence", truncate_log)
    output = tmp_path / "damaged"
    assert run_development(output) == 2
    assert "Export differs" in capsys.readouterr().err
    assert (output / "plan.json").is_file()
    assert not (output / "paired_summary.csv").exists()


def test_invalid_and_crashed_waves_stay_visible(tmp_path, fork_suite, monkeypatch):
    simulate = simulator.simulate_wave

    def simulate_with_failures(zone, manifest, config, policy):
        if config.policy_id == PolicyId.ANT_TRAILS:
            raise RuntimeError("Injected policy failure")
        trace = simulate(zone, manifest, config, policy)
        if config.policy_id == PolicyId.LIVE_QUEUE:
            events = tuple(e for e in trace.events if e.type != EventType.ORDER_RETURN)
            return replace(trace, events=events)
        if config.policy_id == PolicyId.SWARM:
            terminal = replace(
                trace.events[-1], payload={"status": "incomplete", "reason": "WATCHDOG"}
            )
            return replace(
                trace, status=RunStatus.INCOMPLETE, events=(*trace.events[:3], terminal)
            )
        return trace

    monkeypatch.setattr(simulator, "simulate_wave", simulate_with_failures)
    output = tmp_path / "results"
    assert run_development(output) == 1
    rows = read_rows(output / "metrics.csv")
    assert len(rows) == 10
    assert "Injected policy failure" in rows[2]["termination_reason"]
    assert rows[2]["run_id"] == rows[2]["evidence"] == ""
    assert rows[3]["termination_reason"] == "WATCHDOG"
    assert (output / rows[3]["evidence"] / "events.jsonl").is_file()
    coverage = {r["policy_id"]: r for r in read_rows(output / "coverage.csv")}
    assert coverage["live_queue"]["invariant_failures"] == "2"
    assert coverage["ant_trails"]["failed"] == coverage["swarm"]["incomplete"] == "2"
    assert coverage["swarm_no_trail"]["valid"] == "2"
    pairs = read_rows(output / "pairs.csv")
    assert all(
        row["valid_pair"] == "False" and not row["delta"] and not row["ratio"]
        for row in pairs
        if row["candidate"] == "swarm"
    )


def sample_rows(seed, base, value):
    return [
        {
            "scenario_id": "peak",
            "workload_seed": seed,
            "manifest_digest": f"m-{seed}",
            "routing_seed": seed,
            "policy_id": policy,
            "run_id": f"{seed}-{policy}",
            "valid_for_comparison": True,
            "congestion_wait_s": base if policy == "static" else value,
            "throughput_orders_per_hour": 10 if policy == "static" else 11,
            "pick_cycle_time_s": 100,
            "walking_distance_m": 10,
        }
        for policy in POLICIES
    ]


def test_targets_use_median_of_valid_ratios_and_keep_zero_baseline_deltas():
    rows = sample_rows(101, 0, 3) + sample_rows(102, 10, 8) + sample_rows(103, 100, 60)
    pairs = [p for p in paired_rows(rows) if p["target_ratio"] is not None]
    zero = next(p for p in pairs if p["zero_baseline"])
    assert zero["delta"] == 3
    assert zero["ratio"] is zero["target_met"] is None
    summary = {s["metric"]: s for s in paired_summary(pairs)}
    wait = summary["congestion_wait_s"]
    assert (wait["valid_pairs"], wait["ratio_pairs"], wait["zero_baselines"]) == (
        3,
        2,
        1,
    )
    assert wait["ratio_median"] == pytest.approx(0.7)
    assert wait["delta_min"] == -40 and wait["delta_max"] == 3
    assert wait["seeds_meeting_target"] == 2 and wait["median_meets_target"]
    assert summary["throughput_orders_per_hour"]["median_meets_target"]
    assert not summary["pick_cycle_time_s"]["median_meets_target"]
    assert summary["walking_distance_m"]["median_meets_target"]


@pytest.mark.parametrize(("distance", "passes"), [(10.5, True), (10.51, False)])
def test_walking_allowance_is_an_inclusive_ceiling(distance, passes):
    rows = sample_rows(101, 10, 7)
    swarm = next(row for row in rows if row["policy_id"] == PolicyId.SWARM)
    swarm["walking_distance_m"] = distance
    walking = next(
        p
        for p in paired_rows(rows)
        if p["metric"] == "walking_distance_m" and p["target_ratio"] is not None
    )
    assert walking["target_met"] is passes


def test_refuse_to_pair_unmatched_or_duplicate_runs():
    rows = sample_rows(101, 10, 7)
    with pytest.raises(ValueError, match="Duplicate"):
        paired_rows([*rows, rows[0]])
    with pytest.raises(ValueError, match="Missing"):
        paired_rows(rows[:-1])
    rows[0]["manifest_digest"] = "different"
    with pytest.raises(ValueError, match="Unmatched"):
        paired_rows(rows)
