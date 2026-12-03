import json
from pathlib import Path

import pytest

FORK_CASES_PATH = Path(__file__).parent / "fixtures" / "fork_cases.json"
FORK = json.loads(FORK_CASES_PATH.read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", FORK["cases"], ids=lambda case: case["id"])
def test_fork_reference_expectations(case):
    """Check the worked test vectors independently of a routing implementation."""
    walk_ms = {
        route: sum(segments) * 1000 // FORK["walking_speed_mm_per_s"]
        for route, segments in FORK["route_segments_mm"].items()
    }
    queue_ms = {"direct": case.get("direct_wait_ms", 0), "bypass": 0}
    closed_routes = case.get("closed_routes", [])
    eta_ms = {
        route: None if route in closed_routes else duration + queue_ms[route]
        for route, duration in walk_ms.items()
    }
    assert eta_ms == case["expected_eta_ms"]

    active_route = case.get("active_route")
    permitted_routes = [route for route, eta in eta_ms.items() if eta is not None]
    chosen_route = min(
        permitted_routes,
        key=lambda route: (eta_ms[route], route != active_route, walk_ms[route]),
        default=None,
    )
    assert chosen_route == case["expected_route"]
