import json
from dataclasses import replace
from pathlib import Path

import pytest

from swarmflow.domain import Event, RunStatus, TopologyAction, TopologyChange, WaveTrace
from swarmflow.fixtures import generate_workload, load_scenario


@pytest.fixture
def hand_check_scenario():
    """Authored trace with a closed direct gate, a cancelled wait and a bypass."""
    path = Path(__file__).parent / "fixtures" / "d02-hand-check.jsonl"
    events = tuple(Event(**json.loads(line)) for line in path.read_bytes().splitlines())
    trace = WaveTrace(
        run_id=events[0].run_id, status=RunStatus.COMPLETED, events=events
    )
    zone, scenario = load_scenario("fork_demo", case_id="in_flight")
    changes = (
        TopologyChange(
            t_ms=10_000,
            action=TopologyAction.CLOSE,
            edge_ids=("east-j", "j-east", "j-t", "t-j"),
        ),
        TopologyChange(
            t_ms=13_000, action=TopologyAction.REOPEN, edge_ids=("east-j", "j-east")
        ),
        TopologyChange(
            t_ms=30_000, action=TopologyAction.REOPEN, edge_ids=("j-t", "t-j")
        ),
    )
    return zone, replace(scenario, topology_changes=changes), trace


@pytest.fixture
def hand_check(hand_check_scenario):
    zone, scenario, trace = hand_check_scenario
    return zone, generate_workload(zone, scenario, seed=101), trace
