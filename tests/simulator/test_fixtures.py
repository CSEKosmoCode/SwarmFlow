import json
from collections import Counter
from dataclasses import FrozenInstanceError, asdict, replace
from hashlib import sha256
from random import getstate

import pytest

from swarmflow.domain import (
    DecisionContext,
    DecisionReason,
    ResponseAction,
    RunConfig,
    ScenarioId,
    TopologyAction,
    canonical_json_bytes,
)
from swarmflow.fixtures import (
    FIXTURES_DIR,
    FixtureError,
    generate_workload,
    load_scenario,
    load_zone_map,
)
from swarmflow.policies import create_policy


def test_warehouse_geometry_directions_and_physical_gates():
    zone = load_zone_map(FIXTURES_DIR / "warehouse_v1.json")
    nodes = {node.node_id: node for node in zone.nodes}
    assert {(node.x_mm, node.y_mm) for node in nodes.values()} == {
        (x_mm, y_mm)
        for x_mm in range(0, 30_001, 6_000)
        for y_mm in (0, 12_000, 36_000, 48_000)
    } | {(12_000, -6_000)}
    assert zone.packing_node_id == "PACK"
    assert (len(zone.edges), len(zone.gates), len(zone.pick_points)) == (77, 60, 12)
    assert all(gate.capacity == 1 for gate in zone.gates)

    for edge in zone.edges:
        source = nodes[edge.from_node_id]
        target = nodes[edge.to_node_id]
        assert edge.length_mm == abs(source.x_mm - target.x_mm) + abs(
            source.y_mm - target.y_mm
        )

    edges = {edge.edge_id: edge for edge in zone.edges}
    assert (
        edges["a3-y12-to-y36"].gate_id
        == edges["a3-y36-to-y12"].gate_id
        == "gate_a3_middle"
    )
    assert "a5-y12-to-y36" in edges and "a5-y36-to-y12" not in edges
    assert edges["a2-to-a3-y36"].gate_id != edges["a3-to-a2-y36"].gate_id
    assert edges["pack-to-a3-y00"].gate_id != edges["a3-y00-to-pack"].gate_id
    assert {point.node_id for point in zone.pick_points} == {
        f"A{aisle}-Y{row}" for aisle in range(1, 7) for row in (12, 36)
    }


@pytest.mark.parametrize(
    "scenario_id",
    [scenario for scenario in ScenarioId if scenario != ScenarioId.FORK_DEMO],
)
def test_full_wave_has_fixed_orders_and_reproducible_digests(scenario_id):
    zone, scenario = load_scenario(scenario_id)
    rng_state = getstate()
    manifest = generate_workload(zone, scenario, 101)
    reloaded_zone, reloaded_scenario = load_scenario(scenario_id)
    repeated = generate_workload(reloaded_zone, reloaded_scenario, 101)
    different = generate_workload(zone, scenario, 102)

    assert getstate() == rng_state
    assert zone == reloaded_zone
    assert manifest == repeated
    assert manifest.orders != different.orders
    assert manifest.manifest_digest != different.manifest_digest
    assert manifest.map_digest == zone.graph_digest
    assert manifest.provenance == "synthetic"
    payload = asdict(manifest)
    reported_digest = payload.pop("manifest_digest")
    assert sha256(canonical_json_bytes(payload)).hexdigest() == reported_digest

    assert [picker.picker_id for picker in manifest.pickers] == [
        "P01",
        "P02",
        "P03",
        "P04",
    ]
    assert all(picker.speed_mm_per_s == 1_000 for picker in manifest.pickers)
    assert Counter(order.picker_id for order in manifest.orders) == {
        picker.picker_id: 6 for picker in manifest.pickers
    }
    lines = [line for order in manifest.orders for line in order.lines]
    assert len(manifest.orders) == 24 and len(lines) == 72
    assert all(
        len({line.pick_point_id for line in order.lines}) == 3
        for order in manifest.orders
    )
    assert all(4_000 <= line.service_ms <= 10_000 for line in lines)
    assert manifest.hot_pick_point_ids == ("A2-P12", "A2-P36", "A3-P12", "A3-P36")
    hot_count = sum(line.pick_point_id in manifest.hot_pick_point_ids for line in lines)
    assert manifest.hot_pick_proportion == hot_count / 72
    assert manifest.watchdog_ms == 3_600_000
    with pytest.raises(FrozenInstanceError):
        manifest.orders[0].lines[0].service_ms = 1

    interval, stagger = (
        (75_000, 12_000) if scenario_id == ScenarioId.NORMAL else (65_000, 0)
    )
    for index, picker in enumerate(manifest.pickers):
        assert [
            order.release_at_ms
            for order in manifest.orders
            if order.picker_id == picker.picker_id
        ] == [interval * order_number + stagger * index for order_number in range(6)]


def test_peak_closure_and_sparse_share_orders_but_keep_their_exogenous_events():
    manifests = {}
    for scenario_id in (ScenarioId.PEAK, ScenarioId.CLOSURE, ScenarioId.SPARSE):
        zone, scenario = load_scenario(scenario_id)
        manifests[scenario_id] = generate_workload(zone, scenario, 101)
    peak, closure, sparse = manifests.values()

    assert peak.orders == closure.orders == sparse.orders
    assert peak.pickers == closure.pickers == sparse.pickers
    assert len({manifest.manifest_digest for manifest in manifests.values()}) == 3
    assert peak.topology_changes == sparse.topology_changes == ()
    assert [(change.t_ms, change.action) for change in closure.topology_changes] == [
        (90_000, TopologyAction.CLOSE),
        (150_000, TopologyAction.REOPEN),
    ]
    assert all(
        change.edge_ids == ("a2-to-a3-y36", "a3-to-a2-y36")
        for change in closure.topology_changes
    )
    assert peak.observation_schedule == closure.observation_schedule
    assert (
        peak.observation_schedule.interval_ms
        == sparse.observation_schedule.interval_ms
        == 1_000
    )
    assert peak.observation_schedule.suppress_every_nth is None
    assert sparse.observation_schedule.suppress_every_nth == 2


def test_peak_draws_from_the_hot_pool_and_keeps_distinct_lines():
    zone, scenario = load_scenario(ScenarioId.PEAK)
    assert scenario.workload.hot_pick_probability_percent == 60
    config = replace(scenario.workload, hot_pick_probability_percent=100)
    manifest = generate_workload(zone, replace(scenario, workload=config), 101)

    assert manifest.hot_pick_proportion == 1
    assert all(
        len({line.pick_point_id for line in order.lines}) == 3
        for order in manifest.orders
    )


@pytest.mark.parametrize(
    ("case_id", "expected_outbound", "expected_return", "reason"),
    [
        (None, ("j-t",), ("t-j",), DecisionReason.DIRECT_FASTEST),
        (
            "direct_closed",
            ("j-east", "east-north", "north-t"),
            ("t-north", "north-east", "east-j"),
            DecisionReason.CLOSURE_DETOUR,
        ),
        ("both_closed", (), (), DecisionReason.NO_PERMITTED_PATH),
    ],
)
def test_static_policy_can_use_the_checked_in_fork(
    case_id, expected_outbound, expected_return, reason
):
    zone, scenario = load_scenario(ScenarioId.FORK_DEMO, case_id=case_id)
    manifest = generate_workload(zone, scenario, 101)
    (picker,) = manifest.pickers
    (order,) = manifest.orders
    (line,) = order.lines
    assert line.pick_point_id == "T" and order.release_at_ms == 0

    closed = {
        edge_id for change in manifest.topology_changes for edge_id in change.edge_ids
    }
    context = DecisionContext(
        run_id="fixture-check",
        request_id="req-001",
        t_ms=0,
        picker_id=picker.picker_id,
        decision_ordinal=1,
        order_id=order.order_id,
        line_index=0,
        node_id=zone.packing_node_id,
        target_id=line.pick_point_id,
        target_node_id="T",
        speed_mm_per_s=picker.speed_mm_per_s,
        map_id=zone.map_id,
        graph_digest=zone.graph_digest,
        topology_revision=len(manifest.topology_changes),
        allowed_edges=tuple(edge for edge in zone.edges if edge.edge_id not in closed),
        gates=zone.gates,
    )
    policy = create_policy(RunConfig(policy_id="static", routing_seed=101), zone=zone)
    outbound = policy.decide(context)
    assert outbound.chosen_edge_ids == expected_outbound
    assert outbound.reason == reason
    returning = replace(
        context,
        request_id="req-002",
        decision_ordinal=2,
        node_id="T",
        target_id=zone.packing_node_id,
        target_node_id=zone.packing_node_id,
        line_index=None,
    )
    assert policy.decide(returning).chosen_edge_ids == expected_return


@pytest.mark.parametrize(
    ("case_id", "remaining_ms"),
    [("short_wait", 5_000), ("tie", 12_000), ("long_wait", 20_000)],
)
def test_fork_wait_cases_keep_the_scripted_gate_occupant(case_id, remaining_ms):
    zone, scenario = load_scenario(ScenarioId.FORK_DEMO, case_id=case_id)
    manifest = generate_workload(zone, scenario, 101)
    (move,) = manifest.initial_traversals

    assert manifest.case_id == case_id
    assert move.edge_id == "j-t" and move.remaining_ms == remaining_ms


def test_fork_exception_cases_preserve_when_control_and_responses_happen():
    def case(case_id):
        zone, scenario = load_scenario(ScenarioId.FORK_DEMO, case_id=case_id)
        return generate_workload(zone, scenario, 101)

    disconnected = case("disconnected")
    closed, reopened = disconnected.topology_changes
    assert closed.t_ms == 0 and closed.action is TopologyAction.CLOSE
    assert set(closed.edge_ids) == {"j-t", "t-j", "j-east", "east-j"}
    assert reopened.t_ms == 30_000 and reopened.action is TopologyAction.REOPEN
    assert reopened.edge_ids == ("j-t", "t-j")

    in_flight = case("in_flight")
    (move,) = in_flight.initial_traversals
    closing, reopening = in_flight.topology_changes
    assert move.edge_id in closing.edge_ids
    assert closing.t_ms < move.remaining_ms < reopening.t_ms
    assert [
        (notice.t_ms, notice.action)
        for notice in case("decline_retry").scripted_responses
    ] == [
        (0, ResponseAction.DECLINE),
        (6_000, ResponseAction.RETRY),
    ]
    assert [
        (notice.t_ms, notice.action)
        for notice in case("timeout_retry").scripted_responses
    ] == [
        (5_000, ResponseAction.TIMEOUT),
        (6_000, ResponseAction.RETRY),
    ]


def test_exported_map_content_is_verified_and_file_order_is_canonical(tmp_path):
    zone = load_zone_map(FIXTURES_DIR / "warehouse_v1.json")
    document = asdict(zone)
    document["nodes"] = list(reversed(document["nodes"]))
    document["edges"] = list(reversed(document["edges"]))
    path = tmp_path / "zone_map.json"
    path.write_text(json.dumps(document, indent=4), encoding="utf-8")
    assert load_zone_map(path) == zone

    document["nodes"][0]["x_mm"] += 1
    path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(FixtureError, match="graph_digest that does not match"):
        load_zone_map(path)


@pytest.mark.parametrize(
    ("section", "bad_fields", "error"),
    [
        ("edges", {"edge_id": "t-j"}, "Duplicate edge ID"),
        ("edges", {"from_node_id": "missing"}, "unknown endpoint"),
        ("edges", {"gate_id": "missing"}, "unknown gate"),
        ("edges", {"length_mm": 0}, "length_mm must be an integer"),
        ("edges", {"length_mm": 24_001}, "equal-length opposing edges"),
        ("gates", {"capacity": True}, "capacity must be an integer"),
        ("pick_points", {"node_id": "missing"}, "unknown node"),
    ],
)
def test_map_loader_rejects_invalid_references_and_resources(
    tmp_path, section, bad_fields, error
):
    path = tmp_path / "invalid-map.json"
    document = json.loads((FIXTURES_DIR / "fork_demo.json").read_text(encoding="utf-8"))
    document[section][0].update(bad_fields)
    path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(FixtureError, match=error):
        load_zone_map(path)


def test_map_loader_rejects_a_pick_without_a_return_route(tmp_path):
    path = tmp_path / "invalid-map.json"
    document = json.loads((FIXTURES_DIR / "fork_demo.json").read_text(encoding="utf-8"))
    document["edges"] = [
        edge for edge in document["edges"] if edge["to_node_id"] != "J"
    ]
    path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(FixtureError, match="needs a route from and to packing"):
        load_zone_map(path)


def test_loader_rejects_unknown_ids_and_generator_rejects_mismatched_input():
    with pytest.raises(FixtureError, match="Unknown scenario ID"):
        load_scenario("missing")
    with pytest.raises(FixtureError, match="Unknown 'fork_demo' case"):
        load_scenario("fork_demo", case_id="missing")

    zone, scenario = load_scenario(ScenarioId.PEAK)
    fork_zone, _ = load_scenario(ScenarioId.FORK_DEMO)
    with pytest.raises(FixtureError, match="same valid graph digest"):
        generate_workload(fork_zone, scenario, 101)
    with pytest.raises(FixtureError, match="same valid graph digest"):
        generate_workload(replace(zone, edges=zone.edges[1:]), scenario, 101)
    with pytest.raises(FixtureError, match="workload_seed must be an integer"):
        generate_workload(zone, scenario, True)


def test_manifest_rejects_invalid_script_references_and_shared_gate_overbooking():
    zone, scenario = load_scenario(ScenarioId.FORK_DEMO, case_id="in_flight")
    (move,) = scenario.initial_traversals
    reverse_move = replace(move, edge_id="t-j", move_token="m-reverse")
    with pytest.raises(FixtureError, match="exceed the capacity of gate gate-direct"):
        generate_workload(
            zone, replace(scenario, initial_traversals=(move, reverse_move)), 101
        )

    closing, _ = scenario.topology_changes
    invalid = replace(
        scenario, topology_changes=(replace(closing, edge_ids=("missing",)),)
    )
    with pytest.raises(FixtureError, match="Topology change needs valid edge IDs"):
        generate_workload(zone, invalid, 101)
