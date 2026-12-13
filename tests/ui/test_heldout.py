"""The published benchmark and a viewer's live wave have separate lifecycles."""

import csv
import json
import shutil
from hashlib import sha256
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from benchmarks.reports import paired_rows, paired_summary
from swarmflow.domain import PolicyId
from swarmflow.ui import benchmark_panel, dashboard

APP = Path(__file__).resolve().parents[2] / "app.py"


def test_published_summary_reduces_the_same_matched_runs():
    folder = benchmark_panel.EVIDENCE
    for line in (folder / "checksums.sha256").read_text().splitlines():
        digest, name = line.split("  ")
        assert sha256((folder / name).read_bytes()).hexdigest() == digest
    plan = json.loads((folder / "plan.json").read_bytes())
    with (folder / "metrics.csv").open() as stream:
        records = list(csv.DictReader(stream))
    assert len(records) == plan["planned_runs"] == 400
    assert {r["manifest_digest"] for r in records} == {
        workload["manifest_digest"] for workload in plan["workloads"]
    }
    with (folder / "search_audit.csv").open() as stream:
        audit = list(csv.DictReader(stream))
    swarm = [row for row in records if row["policy_id"] == PolicyId.SWARM]
    for run, check, workload in zip(swarm, audit, plan["workloads"], strict=True):
        config = next(
            c for c in workload["configs"] if c["policy_id"] == PolicyId.SWARM
        )
        attempts = config["parameters"]["ant_attempts"]
        assert run["run_id"] == check["run_id"]
        assert int(check["sampled_decisions"]) * attempts == int(run["ant_attempts"])
        assert int(check["earlier_eta"]) + int(check["later_eta"]) <= int(
            check["routes_changed"]
        )
    for record in records:
        record["valid_for_comparison"] = record["valid_for_comparison"] == "True"
        for metric in benchmark_panel.METRICS:
            record[metric] = float(record[metric]) if record[metric] else None
    recomputed = paired_summary(paired_rows(records))
    with (folder / "paired_summary.csv").open() as stream:
        published = list(csv.DictReader(stream))
    assert published == [
        {key: "" if value is None else str(value) for key, value in row.items()}
        for row in recomputed
    ]


def test_switching_baselines_keeps_live_run_and_only_shows_applicable_targets():
    app = AppTest.from_file(APP, default_timeout=15).run()
    assert not app.exception
    peak = app.table[0].value.iloc[1]
    assert peak["Wait (s)"] == "-69.24%"
    assert app.table[1].value.iloc[1]["Seeds meeting target"] == "20/20"
    app.button[0].click().run()
    before = app.session_state.run_output
    selector = app.selectbox(key="benchmark_baseline")
    selector.select(PolicyId.SWARM_NO_TRAIL).run()
    assert not app.exception
    assert app.table[0].value.iloc[1]["Cycle (s)"] == "+0.00%"
    assert "Target vs static" not in app.table[1].value
    assert any("82 of 22,464" in message.value for message in app.info)
    assert app.session_state.run_output == before


@pytest.mark.parametrize("damaged", [False, True])
def test_optional_snapshot_cannot_disable_the_live_simulator(
    monkeypatch, tmp_path, damaged
):
    if damaged:
        shutil.copytree(benchmark_panel.EVIDENCE, tmp_path, dirs_exist_ok=True)
        (tmp_path / "paired_summary.csv").write_text("truncated")
    monkeypatch.setattr(benchmark_panel, "EVIDENCE", tmp_path)
    app = AppTest.from_file(APP, default_timeout=15).run()
    app.button[0].click().run()
    assert not app.exception
    assert "run_output" in app.session_state
    assert any("Benchmark files unavailable" in item.value for item in app.info)


def test_live_options_added_after_the_study_stay_out_of_the_frozen_tables(monkeypatch):
    monkeypatch.setitem(dashboard.SCENARIO_LABELS, "extra_case", "Extra workload")
    monkeypatch.setitem(dashboard.POLICY_LABELS, "extra_policy", "Extra policy")
    app = AppTest.from_file(APP, default_timeout=15).run()
    assert not app.exception
    assert "Extra policy" not in app.selectbox(key="benchmark_baseline").options
    assert "Extra workload" not in app.table[0].value["Scenario"].tolist()
