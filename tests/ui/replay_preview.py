"""Development entry point for Member A's synthetic contract timeline."""

import json
from pathlib import Path

import streamlit as st

from swarmflow.domain import Event
from swarmflow.fixtures import load_scenario
from swarmflow.ui.replay_panel import render_replay

TRACE_PATH = (
    Path(__file__).resolve().parents[1] / "simulator" / "fixtures" / "a01-events.jsonl"
)


def main() -> None:
    zone, _ = load_scenario("fork_demo")
    events = tuple(
        Event(**json.loads(line))
        for line in TRACE_PATH.read_text(encoding="utf-8").splitlines()
    )
    st.title("Routing fork preview", anchor=False)
    st.caption("Synthetic test timeline from Member A's event contract.")
    render_replay(zone, events)


if __name__ == "__main__":
    main()
