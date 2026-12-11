"""Encode a run's inputs, canonical trace and evaluated output files."""

import csv
from collections.abc import Iterable
from dataclasses import asdict, fields
from hashlib import sha256
from io import StringIO
from typing import Final

from swarmflow.domain import (
    EventType,
    JsonValue,
    RunConfig,
    WaveTrace,
    WorkloadManifest,
    ZoneMap,
    canonical_json_bytes,
)
from swarmflow.invariants import OrderSummary
from swarmflow.metrics import evaluate_wave

EVIDENCE_SCHEMA_VERSION: Final = 1


def _csv(column_names: tuple[str, ...], rows: Iterable[dict[str, object]]) -> bytes:
    output = StringIO(newline="")
    writer = csv.DictWriter(output, column_names, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode("utf-8")


def _config_record(config: RunConfig) -> dict[str, JsonValue]:
    return {
        "schema_version": config.schema_version,
        "run_version": config.run_version,
        "policy_id": config.policy_id,
        "policy_version": config.policy_version,
        "routing_seed": config.routing_seed,
        "parameters": config.parameters,
        "source_revision": config.source_revision,
        "runtime_versions": config.runtime_versions,
    }


def encode_run_evidence(
    zone: ZoneMap, manifest: WorkloadManifest, config: RunConfig, trace: WaveTrace
) -> dict[str, bytes]:
    """Return deterministic versioned files for one run, including failed runs."""
    evaluation = evaluate_wave(zone, manifest, trace)
    event_log = b"".join(event.to_jsonl() for event in trace.events)
    decisions = b"".join(
        event.to_jsonl()
        for event in trace.events
        if event.type in (EventType.RECOMMEND, EventType.HOLD_ALERT)
    )
    config_bytes = canonical_json_bytes(_config_record(config))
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
        "decisions.jsonl": decisions,
        "orders.csv": _csv(order_columns, order_rows),
        "metrics.csv": _csv(tuple(metric_row), (metric_row,)),
        "invariants.json": canonical_json_bytes(report) + b"\n",
        "run_metadata.json": canonical_json_bytes(metadata) + b"\n",
    }
