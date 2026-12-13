"""Pre-register the workload and policy inputs before the first simulation."""

from dataclasses import dataclass
from enum import StrEnum
from hashlib import sha256
from pathlib import Path

from swarmflow.domain import (
    JsonValue,
    PolicyId,
    RunConfig,
    ScenarioId,
    WorkloadManifest,
    ZoneMap,
)
from swarmflow.evidence import config_record
from swarmflow.fixtures import generate_workload, load_scenario
from swarmflow.policies import AVAILABLE_POLICY_IDS
from swarmflow.service import resolve_config


class Suite(StrEnum):
    DEVELOPMENT = "development_v1"
    HELD_OUT = "heldout_v1"


SEEDS = {Suite.DEVELOPMENT: range(101, 107), Suite.HELD_OUT: range(1001, 1021)}
SCENARIOS = (ScenarioId.NORMAL, ScenarioId.PEAK, ScenarioId.CLOSURE, ScenarioId.SPARSE)
POLICIES = (
    PolicyId.STATIC,
    PolicyId.LIVE_QUEUE,
    PolicyId.ANT_TRAILS,
    PolicyId.SWARM,
    PolicyId.SWARM_NO_TRAIL,
)


@dataclass(frozen=True, slots=True)
class Workload:
    zone: ZoneMap
    manifest: WorkloadManifest
    configs: tuple[dict[str, JsonValue], ...]

    def record(self) -> dict[str, JsonValue]:
        return {
            "scenario_id": self.manifest.scenario_id,
            "workload_seed": self.manifest.workload_seed,
            "map_digest": self.zone.graph_digest,
            "manifest_digest": self.manifest.manifest_digest,
            "hot_pick_proportion": self.manifest.hot_pick_proportion,
            "configs": self.configs,
        }


def prepare_suite(
    suite: Suite, revision: str | None, *, commitment_horizon_ms: int | None = None
) -> list[Workload]:
    if not set(POLICIES).issubset(AVAILABLE_POLICY_IDS):
        raise ValueError("The benchmark requires all five routing policies.")
    if commitment_horizon_ms is not None and suite != Suite.DEVELOPMENT:
        raise ValueError("Only development runs can override the commitment horizon.")

    workloads = []
    for scenario_id in SCENARIOS:
        zone, scenario = load_scenario(scenario_id)
        for seed in SEEDS[suite]:
            manifest = generate_workload(zone, scenario, seed)
            if (manifest.scenario_id, manifest.workload_seed, manifest.map_digest) != (
                scenario_id,
                seed,
                zone.graph_digest,
            ):
                raise ValueError(f"Unexpected workload for {scenario_id}/{seed}.")
            configs = []
            for policy in POLICIES:
                parameters = {}
                if commitment_horizon_ms is not None and policy in (
                    PolicyId.SWARM,
                    PolicyId.SWARM_NO_TRAIL,
                ):
                    parameters["commitment_horizon_ms"] = commitment_horizon_ms
                config = RunConfig(
                    policy_id=policy,
                    routing_seed=seed,
                    source_revision=revision,
                    parameters=parameters,
                )
                configs.append(config_record(resolve_config(config)))
            workloads.append(Workload(zone, manifest, tuple(configs)))
    if len({case.manifest.manifest_digest for case in workloads}) != len(workloads):
        raise ValueError("Each scenario and seed needs a distinct workload digest.")
    return workloads


def suite_record(suite: Suite, workloads: list[Workload]) -> dict[str, JsonValue]:
    root = Path(__file__).resolve().parents[1]
    return {
        "schema_version": 1,
        "suite": suite,
        "provenance": "synthetic",
        "source_revision": workloads[0].configs[0]["source_revision"],
        "runtime_versions": workloads[0].configs[0]["runtime_versions"],
        "lock_sha256": {
            name: sha256((root / name).read_bytes()).hexdigest()
            for name in ("requirements.txt", "requirements-dev.txt")
        },
        "policies": POLICIES,
        "planned_runs": sum(len(case.configs) for case in workloads),
        "workloads": [case.record() for case in workloads],
    }
