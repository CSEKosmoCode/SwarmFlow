import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from swarmflow import simulator

ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.skipif(
    not callable(getattr(simulator, "simulate_wave", None)),
    reason="A04 supplies the full-wave simulator for the real fork run",
)


def run_cli(*args: str) -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "swarmflow.cli",
            *args,
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, f"{result.stdout}\n{result.stderr}"


def run_static_fork(output_path: Path) -> None:
    run_cli(
        "run",
        "--scenario",
        "fork_demo",
        "--seed",
        "101",
        "--policy",
        "static",
        "--out",
        str(output_path),
    )


def test_static_fork_completes_an_order_and_exports_a_decision(tmp_path):
    output_path = tmp_path / "fork"
    run_static_fork(output_path)

    with (output_path / "orders.csv").open(encoding="utf-8", newline="") as handle:
        orders = list(csv.DictReader(handle))
    assert any(row.get("status", "").lower() == "completed" for row in orders)
    assert json.loads((output_path / "invariants.json").read_bytes())["passed"]

    events_path = output_path / "events.jsonl"
    event_lines = events_path.read_text(encoding="utf-8").splitlines()
    events = [json.loads(line) for line in event_lines]
    assert any(
        event["type"] == "RECOMMEND" and event["payload"]["chosen_edge_ids"]
        for event in events
    )

    sequence = [event["seq"] for event in events]
    timestamps = [event["t_ms"] for event in events]
    assert all(type(number) is int for number in sequence + timestamps)
    assert sequence == sorted(set(sequence))
    assert timestamps == sorted(timestamps)


def test_repeated_and_replayed_static_fork_have_the_same_canonical_event_digest(
    tmp_path,
):
    first = tmp_path / "first"
    second = tmp_path / "second"
    run_static_fork(first)
    run_static_fork(second)

    first_events = (first / "events.jsonl").read_bytes()
    second_events = (second / "events.jsonl").read_bytes()
    assert first_events.strip() and second_events.strip()
    first_digest = hashlib.sha256(first_events).hexdigest()
    second_digest = hashlib.sha256(second_events).hexdigest()
    assert first_digest == second_digest
    assert (
        json.loads((first / "run_metadata.json").read_bytes())["events_sha256"]
        == first_digest
    )

    replay = tmp_path / "replay"
    run_cli(
        "replay",
        "--map",
        str(first / "zone_map.json"),
        "--manifest",
        str(first / "manifest.json"),
        "--config",
        str(first / "config.json"),
        "--expect-events-sha256",
        first_digest,
        "--out",
        str(replay),
    )
    assert (replay / "events.jsonl").read_bytes() == first_events
