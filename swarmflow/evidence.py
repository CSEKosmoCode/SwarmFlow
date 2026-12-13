"""Export run evidence and reload the inputs needed to reproduce it."""

import csv
import json
from collections.abc import Iterable
from dataclasses import asdict, fields
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Final
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from swarmflow.domain import (
    SCHEMA_VERSION,
    EventType,
    InitialTraversal,
    JsonValue,
    ObservationSchedule,
    OrderLine,
    OrderSpec,
    PickerSpec,
    ResponseAction,
    RunConfig,
    ScriptedResponse,
    TopologyAction,
    TopologyChange,
    WaveTrace,
    WorkloadManifest,
    ZoneMap,
    canonical_json_bytes,
)
from swarmflow.fixtures import (
    FixtureError,
    JsonObject,
    load_zone_map,
    validate_workload,
)
from swarmflow.invariants import OrderSummary
from swarmflow.metrics import WaveEvaluation, evaluate_wave
from swarmflow.service import PairedResult, RunResult

EVIDENCE_SCHEMA_VERSION: Final = 1


def _csv(column_names: tuple[str, ...], rows: Iterable[dict[str, object]]) -> bytes:
    output = StringIO(newline="")
    writer = csv.DictWriter(output, column_names, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode("utf-8")


def config_record(config: RunConfig) -> dict[str, JsonValue]:
    """Serialize the resolved inputs identically in batch plans and run exports."""
    return {
        "schema_version": config.schema_version,
        "run_version": config.run_version,
        "policy_id": config.policy_id,
        "policy_version": config.policy_version,
        "routing_seed": config.routing_seed,
        "parameters": dict(config.parameters),
        "source_revision": config.source_revision,
        "runtime_versions": dict(config.runtime_versions),
    }


def encode_run_evidence(
    zone: ZoneMap, manifest: WorkloadManifest, config: RunConfig, trace: WaveTrace
) -> dict[str, bytes]:
    """Return deterministic versioned files for one run, including failed runs."""
    return _encode_evaluation(
        zone, manifest, config, trace, evaluate_wave(zone, manifest, trace)
    )


def _encode_evaluation(
    zone: ZoneMap,
    manifest: WorkloadManifest,
    config: RunConfig,
    trace: WaveTrace,
    evaluation: WaveEvaluation,
) -> dict[str, bytes]:
    events = BytesIO()
    decisions = BytesIO()
    for event in trace.events:
        line = event.to_jsonl()
        events.write(line)
        if event.type in (EventType.RECOMMEND, EventType.HOLD_ALERT):
            decisions.write(line)
    event_log = events.getvalue()
    config_bytes = canonical_json_bytes(config_record(config))
    metadata = {
        "schema_version": EVIDENCE_SCHEMA_VERSION,
        "run_id": trace.run_id,
        "status": trace.status,
        "termination_reason": evaluation.metrics.termination_reason,
        "scenario_id": manifest.scenario_id,
        "case_id": manifest.case_id,
        "provenance": manifest.provenance,
        "workload_seed": manifest.workload_seed,
        "routing_seed": config.routing_seed,
        "policy_id": config.policy_id,
        "map_digest": zone.graph_digest,
        "manifest_digest": manifest.manifest_digest,
        "config_digest": sha256(config_bytes).hexdigest(),
        "events_sha256": sha256(event_log).hexdigest(),
        "source_revision": config.source_revision,
        "runtime_versions": config.runtime_versions,
    }
    order_columns = ("run_id", *(column.name for column in fields(OrderSummary)))
    order_rows = (
        {"run_id": trace.run_id, **asdict(order)} for order in evaluation.orders
    )
    metric_row = {
        "run_id": trace.run_id,
        "manifest_digest": manifest.manifest_digest,
        "scenario_id": manifest.scenario_id,
        "workload_seed": manifest.workload_seed,
        "policy_id": config.policy_id,
        **asdict(evaluation.metrics),
    }
    report = {
        "schema_version": EVIDENCE_SCHEMA_VERSION,
        "run_id": trace.run_id,
        "passed": evaluation.invariants.passed,
        "issues": [asdict(issue) for issue in evaluation.invariants.issues],
    }
    return {
        "zone_map.json": canonical_json_bytes(asdict(zone)) + b"\n",
        "manifest.json": canonical_json_bytes(asdict(manifest)) + b"\n",
        "config.json": config_bytes + b"\n",
        "events.jsonl": event_log,
        "decisions.jsonl": decisions.getvalue(),
        "orders.csv": _csv(order_columns, order_rows),
        "metrics.csv": _csv(tuple(metric_row), (metric_row,)),
        "invariants.json": canonical_json_bytes(report) + b"\n",
        "run_metadata.json": canonical_json_bytes(metadata) + b"\n",
    }


def evidence_files(result: RunResult | PairedResult) -> dict[str, bytes]:
    """Return the same file contents for directory and ZIP exports."""
    if isinstance(result, RunResult):
        return _encode_evaluation(
            result.zone, result.manifest, result.config, result.trace, result.evaluation
        )

    files: dict[str, bytes] = {}
    metric_rows: list[bytes] = []
    for run in result.runs:
        members = evidence_files(run)
        header, _, rows = members["metrics.csv"].partition(b"\n")
        if not metric_rows:
            files["manifest.json"] = members["manifest.json"]
            files["zone_map.json"] = members["zone_map.json"]
            metric_rows.append(header + b"\n")
        metric_rows.append(rows)
        files.update(
            {f"{run.config.policy_id}/{name}": data for name, data in members.items()}
        )
    files["metrics.csv"] = b"".join(metric_rows)
    return files


def write_evidence(result: RunResult | PairedResult, destination: Path) -> None:
    """Publish complete evidence to a fresh directory after all files are written."""
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"Evidence directory already exists: {destination}")
    files = evidence_files(result)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(
        prefix=".swarmflow-evidence-", dir=destination.parent
    ) as scratch:
        staging = Path(scratch)
        for name, contents in files.items():
            path = staging / name
            if not path.is_relative_to(staging) or ".." in Path(name).parts:
                raise ValueError(f"Invalid evidence file name: {name!r}")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(contents)
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(f"Evidence directory already exists: {destination}")
        staging.rename(destination)


def build_evidence_zip(result: RunResult | PairedResult) -> bytes:
    """Build a ZIP for the dashboard with the same evidence bytes as the CLI."""
    target = BytesIO()
    with ZipFile(target, "w") as archive:
        for name, contents in sorted(evidence_files(result).items()):
            # ZipInfo has a fixed timestamp so packaging time stays out of the archive.
            archive.writestr(ZipInfo(name), contents, compress_type=ZIP_DEFLATED)
    return target.getvalue()


def _read_json_record(
    path: Path, *, schema_version: int = SCHEMA_VERSION
) -> JsonObject:
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise FixtureError(f"Could not read evidence input {path}: {error}") from error
    if not isinstance(record, dict):
        raise FixtureError(f"Evidence input {path} must contain a JSON object.")
    version = record.get("schema_version")
    if type(version) is not int or version != schema_version:
        raise ValueError(f"Unsupported schema version in {path}.")
    return record


def _load_manifest(path: Path) -> WorkloadManifest:
    record = _read_json_record(path)
    digest = record.pop("manifest_digest", None)
    if digest != sha256(canonical_json_bytes(record)).hexdigest():
        raise ValueError(f"Manifest digest does not match {path}.")
    try:
        record["pickers"] = tuple(PickerSpec(**picker) for picker in record["pickers"])
        record["orders"] = tuple(
            OrderSpec(
                **(
                    order
                    | {"lines": tuple(OrderLine(**line) for line in order["lines"])}
                )
            )
            for order in record["orders"]
        )
        record["observation_schedule"] = ObservationSchedule(
            **record["observation_schedule"]
        )
        record["topology_changes"] = tuple(
            TopologyChange(**(item | {"action": TopologyAction(item["action"])}))
            for item in record.get("topology_changes", ())
        )
        record["scripted_responses"] = tuple(
            ScriptedResponse(**(item | {"action": ResponseAction(item["action"])}))
            for item in record.get("scripted_responses", ())
        )
        record["initial_traversals"] = tuple(
            InitialTraversal(**item) for item in record.get("initial_traversals", ())
        )
        return WorkloadManifest(manifest_digest=digest, **record)
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"Invalid workload manifest {path}: {error}") from error


def load_replay_inputs(
    map_path: Path, manifest_path: Path, config_path: Path
) -> tuple[ZoneMap, WorkloadManifest, RunConfig]:
    """Load the exported workload exactly, without generating from its seed."""
    zone = load_zone_map(map_path)
    manifest = _load_manifest(manifest_path)
    try:
        # A matching digest alone cannot establish that the clock will advance.
        validate_workload(zone, manifest)
    except (TypeError, ValueError) as error:
        raise ValueError(
            f"Invalid workload manifest {manifest_path}: {error}"
        ) from error
    try:
        config = RunConfig(**_read_json_record(config_path))
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"Invalid run configuration {config_path}: {error}") from error
    metadata_path = config_path.with_name("run_metadata.json")
    if metadata_path.exists():
        metadata = _read_json_record(
            metadata_path, schema_version=EVIDENCE_SCHEMA_VERSION
        )
        inputs = {
            "map_digest": zone.graph_digest,
            "manifest_digest": manifest.manifest_digest,
            "config_digest": sha256(
                canonical_json_bytes(config_record(config))
            ).hexdigest(),
        }
        for name, digest in inputs.items():
            if metadata.get(name) != digest:
                raise ValueError(f"The saved {name} does not match {metadata_path}.")
    return zone, manifest, config
