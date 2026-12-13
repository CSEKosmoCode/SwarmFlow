"""Load synthetic fixture inputs and freeze a workload before routing begins."""

import json
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
from pathlib import Path
from random import Random
from typing import Any

from swarmflow.domain import (
    SCHEMA_VERSION,
    DirectedEdge,
    GateSpec,
    InitialTraversal,
    Node,
    ObservationSchedule,
    OrderLine,
    OrderSpec,
    PickerSpec,
    PickPoint,
    ResponseAction,
    ScriptedResponse,
    TopologyAction,
    TopologyChange,
    WorkloadManifest,
    ZoneMap,
    canonical_json_bytes,
)

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"
type JsonObject = dict[str, Any]


class FixtureError(ValueError):
    """A fixture is unreadable or violates a map or workload contract."""


@dataclass(frozen=True, slots=True, kw_only=True)
class GeneratedWorkload:
    picker_count: int
    orders_per_picker: int
    lines_per_order: int
    speed_mm_per_s: int
    service_min_ms: int
    service_max_ms: int
    release_interval_ms: int
    picker_stagger_ms: int = 0
    hot_pick_probability_percent: int | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class ScriptedWorkload:
    pickers: tuple[PickerSpec, ...]
    orders: tuple[OrderSpec, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class ScenarioConfig:
    scenario_id: str
    map_digest: str
    workload: GeneratedWorkload | ScriptedWorkload
    observation_schedule: ObservationSchedule
    watchdog_ms: int
    topology_changes: tuple[TopologyChange, ...] = ()
    initial_traversals: tuple[InitialTraversal, ...] = ()
    scripted_responses: tuple[ScriptedResponse, ...] = ()
    hot_pick_point_ids: tuple[str, ...] = ()
    case_id: str | None = None


def _read_object(path: Path) -> JsonObject:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise FixtureError(f"Cannot read {path}: {error}") from error
    if not isinstance(document, dict):
        raise FixtureError(f"{path} must contain a JSON object")
    version = document.get("schema_version")
    if type(version) is not int or version != SCHEMA_VERSION:
        raise FixtureError(f"{path} has unsupported schema_version {version!r}")
    return document


def _record_digest(record: ZoneMap | WorkloadManifest, digest_field: str) -> str:
    content = asdict(record)
    del content[digest_field]
    return sha256(canonical_json_bytes(content)).hexdigest()


def _require_int(value: int, name: str, minimum: int | None = None) -> None:
    if type(value) is not int or (minimum is not None and value < minimum):
        bounds = "" if minimum is None else f" of at least {minimum}"
        raise FixtureError(f"{name} must be an integer{bounds}")


def _unique_ids(ids: Iterable[str], name: str) -> set[str]:
    seen: set[str] = set()
    for identifier in ids:
        if not isinstance(identifier, str) or not identifier.strip():
            raise FixtureError(f"{name} must be nonempty strings")
        if identifier in seen:
            raise FixtureError(f"Duplicate {name}: {identifier!r}")
        seen.add(identifier)
    return seen


def _reachable(start: str, adjacency: dict[str, list[str]]) -> set[str]:
    seen = {start}
    pending = [start]
    while pending:
        for neighbor in adjacency.get(pending.pop(), ()):
            if neighbor not in seen:
                seen.add(neighbor)
                pending.append(neighbor)
    return seen


def _validate_zone(zone: ZoneMap) -> None:
    _unique_ids((zone.map_id,), "map ID")
    node_ids = _unique_ids((node.node_id for node in zone.nodes), "node ID")
    gate_ids = _unique_ids((gate.gate_id for gate in zone.gates), "gate ID")
    _unique_ids((edge.edge_id for edge in zone.edges), "edge ID")
    _unique_ids((point.pick_point_id for point in zone.pick_points), "pick point ID")
    if (
        not isinstance(zone.packing_node_id, str)
        or zone.packing_node_id not in node_ids
    ):
        raise FixtureError("packing_node_id must refer to a map node")
    if not zone.pick_points:
        raise FixtureError("The map must contain at least one pick point")

    for node in zone.nodes:
        _require_int(node.x_mm, f"Node {node.node_id} x_mm")
        _require_int(node.y_mm, f"Node {node.node_id} y_mm")
    for gate in zone.gates:
        _require_int(gate.capacity, f"Gate {gate.gate_id} capacity", 1)

    forward: dict[str, list[str]] = defaultdict(list)
    reverse: dict[str, list[str]] = defaultdict(list)
    gate_edges: dict[str, list[DirectedEdge]] = defaultdict(list)
    for edge in zone.edges:
        source, target, gate_id = edge.from_node_id, edge.to_node_id, edge.gate_id
        _require_int(edge.length_mm, f"Edge {edge.edge_id} length_mm", 1)
        if source not in node_ids or target not in node_ids:
            raise FixtureError(f"Edge {edge.edge_id} refers to an unknown endpoint")
        if source == target:
            raise FixtureError(f"Edge {edge.edge_id} must connect distinct nodes")
        if gate_id not in gate_ids:
            raise FixtureError(
                f"Edge {edge.edge_id} refers to unknown gate {gate_id!r}"
            )
        forward[source].append(target)
        reverse[target].append(source)
        gate_edges[gate_id].append(edge)

    for gate in zone.gates:
        members = gate_edges[gate.gate_id]
        if len(members) == 1:
            continue
        if len(members) == 2:
            first, second = members
            if (
                first.from_node_id == second.to_node_id
                and first.to_node_id == second.from_node_id
                and first.length_mm == second.length_mm
            ):
                continue
        raise FixtureError(
            f"Gate {gate.gate_id} needs one edge or two equal-length opposing edges"
        )

    from_packing = _reachable(zone.packing_node_id, forward)
    to_packing = _reachable(zone.packing_node_id, reverse)
    for point in zone.pick_points:
        if point.node_id not in node_ids:
            raise FixtureError(
                f"Pick point {point.pick_point_id} refers to an unknown node"
            )
        if point.node_id not in from_packing or point.node_id not in to_packing:
            raise FixtureError(
                f"Pick point {point.pick_point_id} needs a route from and to packing"
            )


def _parse_zone(document: JsonObject, path: Path) -> ZoneMap:
    try:
        zone = ZoneMap(
            map_id=document["map_id"],
            graph_digest="",
            nodes=tuple(Node(**node) for node in document["nodes"]),
            edges=tuple(DirectedEdge(**edge) for edge in document["edges"]),
            gates=tuple(GateSpec(**gate) for gate in document["gates"]),
            pick_points=tuple(PickPoint(**point) for point in document["pick_points"]),
            packing_node_id=document["packing_node_id"],
        )
        _validate_zone(zone)
    except (KeyError, TypeError, ValueError) as error:
        raise FixtureError(f"Invalid map {path}: {error}") from error

    # Topology records are keyed by IDs, so file order does not change the map digest.
    zone = replace(
        zone,
        nodes=tuple(sorted(zone.nodes, key=lambda node: node.node_id)),
        edges=tuple(sorted(zone.edges, key=lambda edge: edge.edge_id)),
        gates=tuple(sorted(zone.gates, key=lambda gate: gate.gate_id)),
        pick_points=tuple(
            sorted(zone.pick_points, key=lambda point: point.pick_point_id)
        ),
    )
    digest = _record_digest(zone, "graph_digest")
    if "graph_digest" in document and document["graph_digest"] != digest:
        raise FixtureError(f"{path} has a graph_digest that does not match its map")
    return replace(zone, graph_digest=digest)


def load_zone_map(path: str | Path) -> ZoneMap:
    """Load and validate a fixture map or an exported zone map."""
    path = Path(path)
    return _parse_zone(_read_object(path), path)


def _scripted_workload(document: JsonObject) -> ScriptedWorkload:
    return ScriptedWorkload(
        pickers=tuple(PickerSpec(**picker) for picker in document["pickers"]),
        orders=tuple(
            OrderSpec(
                order_id=order["order_id"],
                picker_id=order["picker_id"],
                release_at_ms=order["release_at_ms"],
                lines=tuple(OrderLine(**line) for line in order["lines"]),
            )
            for order in document["orders"]
        ),
    )


def _scenario_config(
    catalog: JsonObject,
    entry: JsonObject,
    map_document: JsonObject,
    zone: ZoneMap,
    scenario_id: str,
    case_id: str | None,
) -> ScenarioConfig:
    defaults = catalog["defaults"]
    settings = defaults | entry
    generation = entry.get("generation")
    hot_ids: tuple[str, ...] = ()
    if generation is None:
        scripted = map_document["workload"]
        case_id = scripted["default_case_id"] if case_id is None else case_id
        if case_id not in scripted["cases"]:
            raise FixtureError(f"Unknown {scenario_id!r} case {case_id!r}")
        settings = settings | scripted["cases"][case_id]
        workload = _scripted_workload(scripted)
    else:
        if case_id is not None:
            raise FixtureError(f"Scenario {scenario_id!r} does not have scripted cases")
        parameters = catalog["generation_defaults"] | generation
        hot_ids = tuple(
            sorted(_unique_ids(parameters.pop("hot_pick_point_ids", ()), "hot pick ID"))
        )
        workload = GeneratedWorkload(**parameters)

    schedule = defaults["observation_schedule"] | settings["observation_schedule"]
    return ScenarioConfig(
        scenario_id=scenario_id,
        map_digest=zone.graph_digest,
        workload=workload,
        observation_schedule=ObservationSchedule(**schedule),
        watchdog_ms=settings["watchdog_ms"],
        hot_pick_point_ids=hot_ids,
        case_id=case_id,
        topology_changes=tuple(
            TopologyChange(**(change | {"action": TopologyAction(change["action"])}))
            for change in settings.get("topology_changes", ())
        ),
        initial_traversals=tuple(
            InitialTraversal(**item) for item in settings.get("initial_traversals", ())
        ),
        scripted_responses=tuple(
            ScriptedResponse(**(item | {"action": ResponseAction(item["action"])}))
            for item in settings.get("scripted_responses", ())
        ),
    )


def load_scenario(
    scenario_id: str,
    *,
    case_id: str | None = None,
    fixtures_dir: str | Path = FIXTURES_DIR,
) -> tuple[ZoneMap, ScenarioConfig]:
    """Resolve a scenario ID and optional fork case into a map and workload inputs."""
    directory = Path(fixtures_dir)
    catalog = _read_object(directory / "scenarios.json")
    try:
        entries = catalog["scenarios"]
        if not isinstance(entries, dict):
            raise FixtureError("scenarios must be a JSON object indexed by scenario ID")
        entry = entries.get(scenario_id)
        if entry is None:
            raise FixtureError(f"Unknown scenario ID {scenario_id!r}")
        if not isinstance(entry, dict):
            raise FixtureError(f"Scenario {scenario_id!r} must be a JSON object")
        filename = entry.get("map_file", catalog["defaults"]["map_file"])
        if (
            not isinstance(filename, str)
            or Path(filename).name != filename
            or not filename.endswith(".json")
        ):
            raise FixtureError(
                "map_file must name a JSON file in the fixture directory"
            )
        path = directory / filename
        map_document = _read_object(path)
        zone = _parse_zone(map_document, path)
        config = _scenario_config(
            catalog, entry, map_document, zone, scenario_id, case_id
        )
    except FixtureError:
        raise
    except (KeyError, TypeError, ValueError) as error:
        raise FixtureError(f"Invalid scenario {scenario_id!r}: {error}") from error
    return zone, config


def _choose_targets(
    rng: Random,
    all_points: tuple[str, ...],
    hot_points: tuple[str, ...],
    count: int,
    hot_probability: int | None,
) -> list[str]:
    if hot_probability is None:
        return rng.sample(all_points, count)

    hot = list(hot_points)
    cold = [point for point in all_points if point not in hot_points]
    targets: list[str] = []
    for _ in range(count):
        choose_hot = rng.randrange(100) < hot_probability
        # A depleted group leaves the other group as the remaining candidates.
        pool = (hot or cold) if choose_hot else (cold or hot)
        targets.append(pool.pop(rng.randrange(len(pool))))
    return targets


def _generate_orders(
    zone: ZoneMap,
    specification: GeneratedWorkload,
    hot_points: tuple[str, ...],
    seed: int,
) -> ScriptedWorkload:
    _require_int(specification.picker_count, "picker_count", 1)
    _require_int(specification.orders_per_picker, "orders_per_picker", 1)
    _require_int(specification.lines_per_order, "lines_per_order", 1)
    _require_int(specification.speed_mm_per_s, "speed_mm_per_s", 1)
    _require_int(specification.service_min_ms, "service_min_ms", 1)
    _require_int(specification.service_max_ms, "service_max_ms", 1)
    _require_int(specification.release_interval_ms, "release_interval_ms", 0)
    _require_int(specification.picker_stagger_ms, "picker_stagger_ms", 0)
    probability = specification.hot_pick_probability_percent
    if probability is not None:
        _require_int(probability, "hot_pick_probability_percent", 0)
        if probability > 100:
            raise FixtureError("hot_pick_probability_percent cannot exceed 100")
        if probability and not hot_points:
            raise FixtureError(
                "A positive hotspot probability needs at least one hot pick point"
            )
    all_points = tuple(point.pick_point_id for point in zone.pick_points)
    if specification.lines_per_order > len(all_points):
        raise FixtureError("lines_per_order exceeds the available pick points")
    if specification.service_min_ms > specification.service_max_ms:
        raise FixtureError("service_min_ms cannot exceed service_max_ms")

    rng = Random(seed)
    pickers = tuple(
        PickerSpec(
            picker_id=f"P{index:02d}", speed_mm_per_s=specification.speed_mm_per_s
        )
        for index in range(1, specification.picker_count + 1)
    )
    orders = []
    for order_index in range(specification.orders_per_picker):
        for picker_index, picker in enumerate(pickers):
            targets = _choose_targets(
                rng, all_points, hot_points, specification.lines_per_order, probability
            )
            orders.append(
                OrderSpec(
                    order_id=f"o-{len(orders) + 1:03d}",
                    picker_id=picker.picker_id,
                    release_at_ms=(
                        order_index * specification.release_interval_ms
                        + picker_index * specification.picker_stagger_ms
                    ),
                    lines=tuple(
                        OrderLine(
                            pick_point_id=target,
                            service_ms=rng.randint(
                                specification.service_min_ms,
                                specification.service_max_ms,
                            ),
                        )
                        for target in targets
                    ),
                )
            )
    return ScriptedWorkload(pickers=pickers, orders=tuple(orders))


def validate_workload(zone: ZoneMap, manifest: WorkloadManifest) -> None:
    """Apply the same semantic checks to generated and replayed inputs."""
    if manifest.map_digest != zone.graph_digest:
        raise FixtureError("The workload manifest belongs to a different zone map.")
    _require_int(manifest.workload_seed, "workload_seed", 0)
    _require_int(manifest.watchdog_ms, "watchdog_ms", 1)
    schedule = manifest.observation_schedule
    _require_int(schedule.interval_ms, "observation interval_ms", 1)
    if schedule.suppress_every_nth is not None:
        _require_int(schedule.suppress_every_nth, "suppress_every_nth", 1)

    points = {point.pick_point_id for point in zone.pick_points}
    if not _unique_ids(manifest.hot_pick_point_ids, "hot pick ID") <= points:
        raise FixtureError("The hotspot refers to an unknown pick point")
    picker_ids = _unique_ids(
        (picker.picker_id for picker in manifest.pickers), "picker ID"
    )
    _unique_ids((order.order_id for order in manifest.orders), "order ID")
    if not manifest.pickers or not manifest.orders:
        raise FixtureError("A workload needs at least one picker and one order")
    for picker in manifest.pickers:
        _require_int(
            picker.speed_mm_per_s, f"Picker {picker.picker_id} speed_mm_per_s", 1
        )
    for order in manifest.orders:
        _require_int(order.release_at_ms, f"Order {order.order_id} release_at_ms", 0)
        if order.release_at_ms >= manifest.watchdog_ms:
            raise FixtureError(
                f"Order {order.order_id} releases outside the run horizon"
            )
        if order.picker_id not in picker_ids:
            raise FixtureError(f"Order {order.order_id} refers to an unknown picker")
        line_ids = _unique_ids(
            (line.pick_point_id for line in order.lines), "order pick point ID"
        )
        if not line_ids or not line_ids <= points:
            raise FixtureError(f"Order {order.order_id} needs valid pick points")
        for line in order.lines:
            _require_int(line.service_ms, f"Order {order.order_id} service_ms", 1)

    edges = {edge.edge_id: edge for edge in zone.edges}
    for change in manifest.topology_changes:
        _require_int(change.t_ms, "Topology change t_ms", 0)
        edge_ids = _unique_ids(change.edge_ids, "topology change edge ID")
        if not edge_ids or not edge_ids <= edges.keys():
            raise FixtureError("Topology change needs valid edge IDs")
        if change.t_ms >= manifest.watchdog_ms:
            raise FixtureError("Topology change is outside the run horizon")
    for response in manifest.scripted_responses:
        _require_int(response.t_ms, "Scripted response t_ms", 0)
        if (
            response.picker_id not in picker_ids
            or response.t_ms >= manifest.watchdog_ms
        ):
            raise FixtureError(
                "Scripted response needs a known picker and time within the run horizon"
            )
        if response.decision_ordinal is not None:
            _require_int(
                response.decision_ordinal, "Scripted response decision_ordinal", 1
            )

    _unique_ids(
        (move.move_token for move in manifest.initial_traversals), "initial move token"
    )
    gate_counts: Counter[str] = Counter()
    for move in manifest.initial_traversals:
        _require_int(move.remaining_ms, f"Move {move.move_token} remaining_ms", 1)
        if move.edge_id not in edges:
            raise FixtureError(f"Move {move.move_token} refers to an unknown edge")
        gate_counts[edges[move.edge_id].gate_id] += 1
    for gate in zone.gates:
        if gate_counts[gate.gate_id] > gate.capacity:
            raise FixtureError(
                f"Initial moves exceed the capacity of gate {gate.gate_id}"
            )


def generate_workload(
    zone: ZoneMap, scenario: ScenarioConfig, seed: int
) -> WorkloadManifest:
    """Generate all exogenous inputs using a seeded RNG local to this workload."""
    _require_int(seed, "workload_seed", 0)
    if zone.graph_digest != scenario.map_digest or zone.graph_digest != _record_digest(
        zone, "graph_digest"
    ):
        raise FixtureError(
            "Scenario and supplied map must have the same valid graph digest"
        )

    hot_points = _unique_ids(scenario.hot_pick_point_ids, "hot pick ID")
    if not hot_points <= {point.pick_point_id for point in zone.pick_points}:
        raise FixtureError("The hotspot refers to an unknown pick point")
    hot_ids = tuple(sorted(hot_points))
    workload = scenario.workload
    if isinstance(workload, GeneratedWorkload):
        workload = _generate_orders(zone, workload, hot_ids, seed)

    manifest = WorkloadManifest(
        scenario_id=scenario.scenario_id,
        workload_seed=seed,
        map_digest=zone.graph_digest,
        manifest_digest="",
        pickers=workload.pickers,
        orders=workload.orders,
        observation_schedule=scenario.observation_schedule,
        watchdog_ms=scenario.watchdog_ms,
        topology_changes=scenario.topology_changes,
        initial_traversals=scenario.initial_traversals,
        scripted_responses=scenario.scripted_responses,
        case_id=scenario.case_id,
        hot_pick_point_ids=hot_ids,
    )
    validate_workload(zone, manifest)
    manifest = replace(
        manifest,
        pickers=tuple(sorted(manifest.pickers, key=lambda picker: picker.picker_id)),
        orders=tuple(
            sorted(
                manifest.orders, key=lambda order: (order.release_at_ms, order.order_id)
            )
        ),
        topology_changes=tuple(
            replace(change, edge_ids=tuple(sorted(change.edge_ids)))
            for change in sorted(
                manifest.topology_changes, key=lambda change: change.t_ms
            )
        ),
        scripted_responses=tuple(
            sorted(manifest.scripted_responses, key=lambda response: response.t_ms)
        ),
    )
    return replace(
        manifest, manifest_digest=_record_digest(manifest, "manifest_digest")
    )
