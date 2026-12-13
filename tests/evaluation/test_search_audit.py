"""Check search diagnostics and their provenance on a real simulated fork."""

import csv
import json
from dataclasses import replace
from hashlib import sha256

import pytest

from benchmarks.search_audit import audit_run
from swarmflow.domain import EventType, PolicyId, RunConfig, canonical_json_bytes
from swarmflow.evidence import load_replay_inputs, write_evidence
from swarmflow.fixtures import generate_workload, load_scenario
from swarmflow.metrics import evaluate_wave
from swarmflow.service import run_wave


@pytest.fixture
def fork_run():
    zone, scenario = load_scenario("fork_demo", case_id="long_wait")
    manifest = generate_workload(zone, scenario, 101)
    return run_wave(
        zone, manifest, RunConfig(policy_id=PolicyId.SWARM, routing_seed=101)
    )


def test_search_audit_reproduces_original_trace_and_preserves_output(
    fork_run, tmp_path
):
    folder = tmp_path / "swarm"
    output = tmp_path / "audit.csv"
    write_evidence(fork_run, folder)
    count = audit_run(folder, output)
    with output.open() as stream:
        rows = list(csv.DictReader(stream))
    assert (
        count
        == len(rows)
        == sum(event.type is EventType.RECOMMEND for event in fork_run.trace.events)
    )
    first = rows[0]
    assert first["run_id"] == fork_run.trace.run_id
    assert (
        first["swarm_arrival_ms"]
        == first["no_trail_arrival_ms"]
        == first["earliest_arrival_ms"]
        == "36000"
    )
    assert first["search_gap_ms"] == first["trail_delta_ms"] == "0"
    assert first["candidate_set_changed"] == first["winner_changed"] == "False"
    with pytest.raises(FileExistsError):
        audit_run(folder, output)


@pytest.mark.parametrize("changed", ["events.jsonl", "run_metadata.json"])
def test_search_audit_refuses_mismatched_evidence(fork_run, tmp_path, changed):
    folder = tmp_path / "swarm"
    output = tmp_path / "audit.csv"
    write_evidence(fork_run, folder)
    path = folder / changed
    if changed == "events.jsonl":
        path.write_bytes(b"")
    else:
        metadata = json.loads(path.read_bytes())
        metadata["events_sha256"] = "0" * 64
        path.write_bytes(canonical_json_bytes(metadata))
    with pytest.raises(ValueError, match="did not reproduce"):
        audit_run(folder, output)
    assert not output.exists()


def test_replay_rejects_a_rehashed_nonadvancing_clock(fork_run, tmp_path):
    folder = tmp_path / "swarm"
    write_evidence(fork_run, folder)
    path = folder / "manifest.json"
    manifest = json.loads(path.read_bytes())
    del manifest["manifest_digest"]
    manifest["observation_schedule"]["interval_ms"] = 0
    manifest["manifest_digest"] = sha256(canonical_json_bytes(manifest)).hexdigest()
    path.write_bytes(canonical_json_bytes(manifest))
    with pytest.raises(ValueError, match="interval_ms"):
        load_replay_inputs(folder / "zone_map.json", path, folder / "config.json")


@pytest.mark.parametrize(
    ("kind", "changes"),
    [
        (EventType.GATE_ADMIT, {"queue_wait_ms": 17}),
        (EventType.PASSAGE_DELIVERED, {"snapshot_id": "wrong"}),
        (EventType.PASSAGE_DELIVERED, {"exit_ms": 5}),
        (EventType.TRAIL_UPDATE, {"completion_id": "unobserved"}),
        (EventType.TRAIL_UPDATE, {"observed_ms": 1}),
        (EventType.TRAIL_UPDATE, {"edge_id": "t-j"}),
    ],
)
def test_corrupted_movement_evidence_invalidates_comparison(fork_run, kind, changes):
    events = list(fork_run.trace.events)
    index = next(i for i, event in enumerate(events) if event.type is kind)
    original = events[index]
    events[index] = replace(original, payload=dict(original.payload, **changes))
    trace = replace(fork_run.trace, events=tuple(events))
    evaluation = evaluate_wave(fork_run.zone, fork_run.manifest, trace)
    assert not evaluation.metrics.valid_for_comparison
    assert evaluation.invariants.issues[0].event_seq == original.seq


@pytest.mark.parametrize("kind", [EventType.PASSAGE_DELIVERED, EventType.TRAIL_UPDATE])
def test_one_completion_cannot_be_counted_twice(fork_run, kind):
    events = list(fork_run.trace.events)
    index = next(i for i, event in enumerate(events) if event.type is kind)
    events.insert(index + 1, events[index])
    trace = replace(
        fork_run.trace, events=tuple(replace(e, seq=i) for i, e in enumerate(events, 1))
    )
    evaluation = evaluate_wave(fork_run.zone, fork_run.manifest, trace)
    assert evaluation.invariants.issues[0].event_seq == index + 2
    assert not evaluation.metrics.valid_for_comparison
