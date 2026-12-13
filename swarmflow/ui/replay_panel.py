"""Streamlit controls for inspecting one recorded run."""

from collections.abc import Sequence

import streamlit as st

from swarmflow.domain import Event, EventType, ResponseAction, ZoneMap
from swarmflow.replay import project_frame
from swarmflow.ui.decision_panel import render_decision
from swarmflow.ui.warehouse_map import build_warehouse_map, describe_picker

RESPONSE_LABELS = {
    ResponseAction.ACCEPT: "Accepted",
    ResponseAction.DECLINE: "Declined",
    ResponseAction.TIMEOUT: "Timed out",
    ResponseAction.RETRY: "Retry requested",
}


def render_replay(
    zone: ZoneMap,
    events: Sequence[Event],
    *,
    key: str = "replay",
    initial_index: int = 0,
) -> None:
    """Show an independent playback cursor over an ordered canonical trace."""
    st.subheader("Warehouse replay", anchor=False)
    cursor_key = f"{key}_cursor"
    position_key = f"{key}_position"
    picker_key = f"{key}_picker"
    decision_key = f"{key}_decision"

    def set_position(index: int | None = None) -> None:
        if index is not None:
            st.session_state[cursor_key] = index
        st.session_state[position_key] = st.session_state[cursor_key]

    def event_label(index: int) -> str:
        if index == 0:
            return "Before first event"
        event = events[index - 1]
        kind = event.type.value.replace("_", " ").capitalize()
        return f"#{event.seq} | {event.t_ms:,} ms | {kind}"

    def jump_to_decision(index: int) -> None:
        set_position(index)
        st.session_state[picker_key] = events[index - 1].payload.get("picker_id")
        st.session_state[decision_key] = None

    index = st.selectbox(
        "Playback event",
        range(len(events) + 1),
        index=min(st.session_state.get(position_key, initial_index), len(events)),
        format_func=event_label,
        key=cursor_key,
        on_change=set_position,
    )
    controls = st.container(horizontal=True)
    controls.button(
        "Previous event",
        disabled=index == 0,
        on_click=set_position,
        args=(index - 1,),
        key=f"{key}_previous",
    )
    controls.button(
        "Next event",
        disabled=index == len(events),
        on_click=set_position,
        args=(index + 1,),
        key=f"{key}_next",
    )
    next_index = next(
        (
            i + 1
            for i in range(index, len(events))
            if events[i].type in (EventType.RECOMMEND, EventType.HOLD_ALERT)
        ),
        None,
    )
    controls.button(
        "Next decision",
        disabled=next_index is None,
        on_click=jump_to_decision,
        args=(next_index,),
        key=f"{key}_next_decision",
    )
    event = events[index - 1] if index else None
    frame = project_frame(zone, events, event.seq if event else None)
    if not events:
        st.info("This trace has no events.")
    if frame.closed_edge_ids:
        st.warning(
            "Closed directed edges | " + ", ".join(sorted(frame.closed_edge_ids))
        )
    else:
        st.caption("All directed edges open")

    chart_key = f"{key}_map"
    pickers = {picker.picker_id: picker for picker in frame.pickers}
    picker_id = None
    decision = None

    if pickers:
        if (
            picker_key in st.session_state
            and st.session_state[picker_key] not in pickers
        ):
            del st.session_state[picker_key]
        picker_id = st.selectbox("Picker", tuple(pickers), key=picker_key)
        decisions = {
            decision.decision_id: decision
            for decision in reversed(frame.decisions)
            if decision.picker_id == picker_id
        }
        if decisions:
            if st.session_state.get(decision_key) not in (None, *decisions):
                del st.session_state[decision_key]
            decision_id = st.selectbox(
                "Decision",
                (None, *decisions),
                format_func=lambda decision_id: decision_id or "Latest for picker",
                placeholder="Latest for picker",
                key=decision_key,
            )
            decision = decisions[decision_id or next(iter(decisions))]

    def select_picker() -> None:
        points = st.session_state[chart_key]["selection"]["points"]
        for point in reversed(points):
            picker = point.get("customdata")
            if isinstance(picker, str) and picker in pickers:
                st.session_state[picker_key] = picker
                break

    st.plotly_chart(
        build_warehouse_map(zone, frame, picker_id, decision),
        key=chart_key,
        on_select=select_picker,
        selection_mode="points",
        config={"displayModeBar": False},
        alt="Warehouse map with directed edges, closures, pickers and the selected decision path.",
    )
    if picker_id is not None:
        st.write(f"{picker_id} | {describe_picker(pickers[picker_id], zone)}")
    if decision is not None:
        response = (
            f" | {RESPONSE_LABELS[decision.response]}" if decision.response else ""
        )
        st.subheader(f"{decision.decision_id}{response}", anchor=False)
        st.caption("Route | " + (" > ".join(decision.edge_ids) or "No route recorded"))
        st.caption(f"Target | {decision.target_node_id or 'Unavailable'}")
        render_decision(zone, decision, events[:index])
