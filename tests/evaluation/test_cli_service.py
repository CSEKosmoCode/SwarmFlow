import csv
import json
from dataclasses import asdict, replace
from io import BytesIO
from zipfile import ZipFile

import pytest

from swarmflow import cli, service, simulator
from swarmflow.domain import Event, EventType, PolicyId, RunConfig, RunStatus
from swarmflow.evidence import build_evidence_zip, load_replay_inputs, write_evidence
from swarmflow.policy_defaults import DEFAULTS


def _run_args(out):
    return ["run", "--scenario", "fork_demo", "--seed", "101", "--out", str(out)]


def _replay_args(original, out):
    return [
        "replay",
        "--map",
        str(original / "zone_map.json"),
        "--manifest",
        str(original / "manifest.json"),
        "--config",
        str(original / "config.json"),
        "--out",
        str(out),
    ]


def _file_contents(directory):
    return {
        path.relative_to(directory).as_posix(): path.read_bytes()
        for path in directory.rglob("*")
        if path.is_file()
    }


@pytest.fixture
def hand_check_cli(monkeypatch, hand_check_scenario):
    zone, scenario, trace = hand_check_scenario
    monkeypatch.setattr(cli, "load_scenario", lambda *args, **kwargs: (zone, scenario))
    monkeypatch.setattr(service, "source_revision", lambda: "test-revision")
    monkeypatch.setattr(simulator, "simulate_wave", lambda *args: trace, raising=False)


def test_cli_run_and_replay_share_exact_inputs(
    hand_check_cli, hand_check, tmp_path, monkeypatch
):
    zone, manifest, trace = hand_check
    calls = []

    def simulate(zone, manifest, config, policy):
        calls.append((zone, manifest, config, policy))
        return trace

    monkeypatch.setattr(simulator, "simulate_wave", simulate)
    first = tmp_path / "first"
    assert cli.main([*_run_args(first), "--routing-seed", "106"]) == 0
    metadata = json.loads((first / "run_metadata.json").read_bytes())
    assert metadata["workload_seed"] == 101
    assert metadata["routing_seed"] == 106
    assert metadata["source_revision"] == "test-revision"
    assert json.loads((first / "invariants.json").read_bytes())["passed"]

    def fail_generate(*args):
        pytest.fail("Replay must use the exported workload.")

    monkeypatch.setattr(cli, "generate_workload", fail_generate)
    replay = tmp_path / "replay"
    assert (
        cli.main(
            [
                *_replay_args(first, replay),
                "--expect-events-sha256",
                metadata["events_sha256"],
            ]
        )
        == 0
    )
    assert _file_contents(first) == _file_contents(replay)
    initial, repeated = calls
    assert initial[:3] == repeated[:3]
    assert repeated[:2] == (zone, manifest)
    assert initial[3] is not repeated[3]


def test_replay_digest_mismatch_preserves_evidence(hand_check_cli, tmp_path, capsys):
    first = tmp_path / "first"
    assert cli.main(_run_args(first)) == 0
    replay = tmp_path / "mismatch"
    assert (
        cli.main([*_replay_args(first, replay), "--expect-events-sha256", "0" * 64])
        == 1
    )
    assert "Replay digest mismatch" in capsys.readouterr().err
    assert _file_contents(first) == _file_contents(replay)


def test_replay_reports_the_executing_revision(hand_check_cli, tmp_path, monkeypatch):
    original, replay = tmp_path / "original", tmp_path / "replay"
    assert cli.main(_run_args(original)) == 0
    monkeypatch.setattr(service, "source_revision", lambda: "new-revision")
    assert cli.main(_replay_args(original, replay)) == 0
    metadata = json.loads((replay / "run_metadata.json").read_bytes())
    assert metadata["source_revision"] == "new-revision"
    assert (original / "events.jsonl").read_bytes() == (
        replay / "events.jsonl"
    ).read_bytes()


@pytest.mark.parametrize(
    ("filename", "key", "message"),
    [
        ("manifest.json", "workload_seed", "Manifest digest does not match"),
        ("config.json", "routing_seed", "saved config_digest does not match"),
    ],
)
def test_replay_rejects_changed_inputs(
    hand_check_cli, tmp_path, capsys, filename, key, message
):
    first = tmp_path / "first"
    assert cli.main(_run_args(first)) == 0
    path = first / filename
    record = json.loads(path.read_bytes())
    record[key] += 1
    path.write_text(json.dumps(record), encoding="utf-8")
    replay = tmp_path / "replay"
    assert cli.main(_replay_args(first, replay)) == 2
    assert message in capsys.readouterr().err
    assert not replay.exists()


def test_compare_reuses_one_workload_with_independent_sessions(
    hand_check, monkeypatch, tmp_path
):
    zone, manifest, trace = hand_check
    calls = []

    def simulate(run_zone, workload, config, policy):
        assert run_zone is zone and workload is manifest
        calls.append((config, policy))
        return trace

    monkeypatch.setattr(simulator, "simulate_wave", simulate, raising=False)
    available = (PolicyId.STATIC, PolicyId.LIVE_QUEUE)
    configs = tuple(
        RunConfig(policy_id=policy, routing_seed=101) for policy in available
    )
    result = service.compare_wave(zone, manifest, configs)
    assert result.manifest is manifest
    assert tuple(config for config, _ in calls) == tuple(
        run.config for run in result.runs
    )
    assert result.runs[0].config.parameters == {}
    assert result.runs[1].config.parameters == asdict(DEFAULTS)
    assert calls[0][1] is not calls[1][1]
    assert all(run.evaluation.metrics.valid_for_comparison for run in result.runs)

    destination = tmp_path / "evidence"
    write_evidence(result, destination)
    expected = _file_contents(destination)
    with pytest.raises(FileExistsError):
        write_evidence(result, destination)
    assert _file_contents(destination) == expected
    archive = build_evidence_zip(result)
    assert archive == build_evidence_zip(result)
    with ZipFile(BytesIO(archive)) as bundle:
        assert {name: bundle.read(name) for name in bundle.namelist()} == expected
    with (destination / "metrics.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert [row["policy_id"] for row in rows] == list(available)
    assert {row["manifest_digest"] for row in rows} == {manifest.manifest_digest}
    for run in result.runs:
        config = run.config
        folder = destination / config.policy_id
        assert load_replay_inputs(
            folder / "zone_map.json", folder / "manifest.json", folder / "config.json"
        ) == (zone, manifest, config)


def test_sampling_uses_workload_digest_and_resolved_overrides(hand_check, monkeypatch):
    zone, manifest, trace = hand_check
    factory = service.create_policy
    keys = []

    def record_key(config, *, zone, manifest_digest):
        keys.append((config.policy_id, manifest_digest, config.routing_seed))
        return factory(config, zone=zone, manifest_digest=manifest_digest)

    monkeypatch.setattr(service, "create_policy", record_key)
    monkeypatch.setattr(simulator, "simulate_wave", lambda *args: trace)
    modes = (PolicyId.SWARM, PolicyId.SWARM_NO_TRAIL)
    configs = tuple(
        RunConfig(policy_id=mode, routing_seed=105, parameters={"ant_attempts": 8})
        for mode in modes
    )
    result = service.compare_wave(zone, manifest, configs)
    assert keys == [(mode, manifest.manifest_digest, 105) for mode in modes]
    for run in result.runs:
        assert run.config.parameters == {**asdict(DEFAULTS), "ant_attempts": 8}


def test_cli_compare_accepts_an_explicit_subset(hand_check_cli, tmp_path):
    destination = tmp_path / "comparison"
    assert (
        cli.main(
            [
                "compare",
                "--scenario",
                "fork_demo",
                "--policies",
                "static",
                "--out",
                str(destination),
            ]
        )
        == 0
    )
    assert (destination / "static" / "events.jsonl").is_file()
    assert (destination / "metrics.csv").read_bytes() == (
        destination / "static" / "metrics.csv"
    ).read_bytes()


@pytest.mark.parametrize("status", [RunStatus.INCOMPLETE, RunStatus.FAILED])
def test_cli_retains_unfinished_run_evidence(
    hand_check_cli, hand_check, monkeypatch, tmp_path, status
):
    _, _, trace = hand_check
    terminal = Event(
        run_id=trace.run_id,
        seq=5,
        t_ms=6_000,
        type=EventType.RUN_TERMINATED,
        payload={"status": status, "reason": "test interruption"},
    )
    partial = replace(trace, status=status, events=(*trace.events[:4], terminal))
    monkeypatch.setattr(simulator, "simulate_wave", lambda *args: partial)
    destination = tmp_path / "partial"
    assert cli.main(_run_args(destination)) == 1
    assert (destination / "events.jsonl").read_bytes() == b"".join(
        event.to_jsonl() for event in partial.events
    )
    metadata = json.loads((destination / "run_metadata.json").read_bytes())
    assert metadata["status"] == status
    assert metadata["termination_reason"] == "test interruption"


def test_cli_names_the_missing_engine(monkeypatch, tmp_path, capsys):
    monkeypatch.delattr(simulator, "simulate_wave", raising=False)
    destination = tmp_path / "unavailable"
    assert cli.main(_run_args(destination)) == 2
    assert "A04 order loop" in capsys.readouterr().err
    assert not destination.exists()
