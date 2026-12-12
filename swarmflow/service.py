"""Shared application entry points for one wave or a paired policy comparison."""

from collections.abc import Callable
from dataclasses import dataclass

from swarmflow import simulator as simulator_module
from swarmflow.domain import (
    RUN_VERSION,
    SCHEMA_VERSION,
    PolicySession,
    RunConfig,
    WaveTrace,
    WorkloadManifest,
    ZoneMap,
)
from swarmflow.metrics import WaveEvaluation, evaluate_wave
from swarmflow.policies import AVAILABLE_POLICY_IDS, create_policy

type WaveSimulator = Callable[
    [ZoneMap, WorkloadManifest, RunConfig, PolicySession], WaveTrace
]


class SimulatorUnavailable(RuntimeError):
    """The full-wave simulator entry point has yet to land."""


@dataclass(frozen=True, slots=True)
class RunResult:
    zone: ZoneMap
    manifest: WorkloadManifest
    config: RunConfig
    trace: WaveTrace
    evaluation: WaveEvaluation


@dataclass(frozen=True, slots=True)
class PairedResult:
    manifest: WorkloadManifest
    runs: tuple[RunResult, ...]


def _resolve_simulator() -> WaveSimulator:
    entry_point = getattr(simulator_module, "simulate_wave", None)
    if not callable(entry_point):
        raise SimulatorUnavailable(
            "Full simulation requires the A04 order loop (swarmflow.simulator.simulate_wave)."
        )
    return entry_point


def _validate_inputs(
    zone: ZoneMap, manifest: WorkloadManifest, config: RunConfig
) -> None:
    if zone.graph_digest != manifest.map_digest:
        raise ValueError("The workload manifest belongs to a different zone map.")
    if (
        zone.schema_version != SCHEMA_VERSION
        or manifest.schema_version != SCHEMA_VERSION
        or config.schema_version != SCHEMA_VERSION
        or config.run_version != RUN_VERSION
    ):
        raise ValueError("Unsupported map, workload, or run configuration version.")
    if config.policy_id not in AVAILABLE_POLICY_IDS:
        raise ValueError(f"Unsupported policy {config.policy_id!r}.")
    if type(config.routing_seed) is not int or config.routing_seed < 0:
        raise ValueError("The routing seed must be a nonnegative integer.")


def _run_wave(
    zone: ZoneMap,
    manifest: WorkloadManifest,
    config: RunConfig,
    engine: WaveSimulator,
) -> RunResult:
    policy = create_policy(config, zone=zone)
    trace = engine(zone, manifest, config, policy)
    return RunResult(
        zone, manifest, config, trace, evaluate_wave(zone, manifest, trace)
    )


def run_wave(zone: ZoneMap, manifest: WorkloadManifest, config: RunConfig) -> RunResult:
    """Run an isolated policy session and evaluate its emitted events."""
    _validate_inputs(zone, manifest, config)
    return _run_wave(zone, manifest, config, _resolve_simulator())


def compare_wave(
    zone: ZoneMap,
    manifest: WorkloadManifest,
    configs: tuple[RunConfig, ...],
) -> PairedResult:
    """Use the same immutable workload for every selected policy."""
    if not configs:
        raise ValueError("Choose at least one policy to compare.")
    if len({config.policy_id for config in configs}) != len(configs):
        raise ValueError("Comparison policies must be distinct.")
    for config in configs:
        _validate_inputs(zone, manifest, config)
    engine = _resolve_simulator()
    return PairedResult(
        manifest,
        tuple(_run_wave(zone, manifest, config, engine) for config in configs),
    )
