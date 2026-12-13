"""Streamlit controls for inspecting one recorded run."""

from collections.abc import Sequence

import streamlit as st

from swarmflow.domain import DecisionReason, Event, EventType, ResponseAction, ZoneMap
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

    timeline, picker_column, decision_column = st.columns([2, 1, 1])
    index = timeline.selectbox(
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
    # Navigate by recorded events. The map and inspector still see only the
    # prefix through the chosen event, even when a later shortcut is available.
    next_index = None
    upcoming = {}
    for i in range(index, len(events)):
        item = events[i]
        if item.type in (EventType.RECOMMEND, EventType.HOLD_ALERT):
            if next_index is None:
                next_index = i + 1
            # The stale notice precedes the recommendation containing its route.
            if item.payload.get("reason") == DecisionReason.STALE_STATIC_FALLBACK:
                upcoming.setdefault(EventType.STALE_FALLBACK, i + 1)
        if item.type in (EventType.CLOSURE, EventType.REOPEN, EventType.HOLD_ALERT):
            upcoming.setdefault(item.type, i + 1)
    controls.button(
        "Next decision",
        disabled=next_index is None,
        on_click=jump_to_decision,
        args=(next_index,),
        key=f"{key}_next_decision",
    )
    for kind, label in (
        (EventType.CLOSURE, "Next closure"),
        (EventType.REOPEN, "Next reopening"),
        (EventType.STALE_FALLBACK, "Next stale reading"),
        (EventType.HOLD_ALERT, "Next hold"),
    ):
        destination = upcoming.get(kind)
        if destination is not None:
            controls.button(
                label,
                on_click=jump_to_decision
                if kind in (EventType.STALE_FALLBACK, EventType.HOLD_ALERT)
                else set_position,
                args=(destination,),
                key=f"{key}_{kind.value}",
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
        picker_id = picker_column.selectbox("Picker", tuple(pickers), key=picker_key)
        decisions = {
            decision.decision_id: decision
            for decision in reversed(frame.decisions)
            if decision.picker_id == picker_id
        }
        if decisions:
            if st.session_state.get(decision_key) not in (None, *decisions):
                del st.session_state[decision_key]
            decision_id = decision_column.selectbox(
                "Decision",
                (None, *decisions),
                format_func=lambda decision_id: decision_id or "Latest for picker",
                placeholder="Latest for picker",
                key=decision_key,
            )
            decision = decisions[decision_id or next(iter(decisions))]

    def select_map_point() -> None:
        points = st.session_state[chart_key]["selection"]["points"]
        for point in reversed(points):
            selected = point.get("customdata")
            if isinstance(selected, str) and selected in pickers:
                st.session_state[picker_key] = selected
                st.session_state[decision_key] = None
                return
            if isinstance(selected, dict):
                for item in frame.decisions:
                    if item.decision_id == selected.get("decision_id"):
                        st.session_state[picker_key] = item.picker_id
                        st.session_state[decision_key] = item.decision_id
                        return

    map_column, inspector = st.columns([1, 1.15])
    map_column.plotly_chart(
        build_warehouse_map(zone, frame, picker_id, decision),
        key=chart_key,
        on_select=select_map_point,
        selection_mode="points",
        config={"displayModeBar": False},
        alt="Warehouse map with directed edges, closures, pickers and the selected decision path.",
    )
    if picker_id is not None:
        map_column.write(f"{picker_id} | {describe_picker(pickers[picker_id], zone)}")
    if frame.decisions:
        map_column.caption(
            "Click a junction to inspect its latest decision up to this event."
        )
    if decision is not None:
        response = (
            f" | {RESPONSE_LABELS[decision.response]}" if decision.response else ""
        )
        with inspector:
            st.subheader(f"{decision.decision_id}{response}", anchor=False)
            st.caption(
                "Route | " + (" > ".join(decision.edge_ids) or "No route recorded")
            )
            st.caption(f"Target | {decision.target_node_id or 'Unavailable'}")
            render_decision(zone, decision, events[:index])
