"""Explain a decision from the evidence available at the replay cursor."""

from collections.abc import Mapping, Sequence

import streamlit as st

from swarmflow.domain import (
    DecisionReason,
    EstimateKind,
    Event,
    EventType,
    JsonValue,
    ResponseAction,
    ZoneMap,
)
from swarmflow.replay import ReplayDecision

type Record = Mapping[str, JsonValue]

ESTIMATE_LABELS = {
    EstimateKind.FREE_FLOW: "Free-flow estimate",
    EstimateKind.LIVE_ETA: "Live ETA",
    EstimateKind.HISTORICAL_SCORE: "Historical score",
}


def _label(value: JsonValue) -> str:
    return (
        value.replace("_", " ").capitalize()
        if isinstance(value, str)
        else "Unavailable"
    )


def _records(value: JsonValue) -> tuple[Record, ...]:
    return (
        tuple(item for item in value if isinstance(item, Mapping))
        if isinstance(value, tuple)
        else ()
    )


def _strings(value: JsonValue) -> tuple[str, ...]:
    return (
        tuple(item for item in value if isinstance(item, str))
        if isinstance(value, tuple)
        else ()
    )


def _seconds(value: JsonValue) -> str:
    return f"{value / 1_000:.3f}" if type(value) is int else "Unavailable"


def _edge_total(edges: tuple[Record, ...], field: str) -> str:
    values = tuple(edge.get(field) for edge in edges)
    if values and all(type(value) is int for value in values):
        return _seconds(sum(values))
    return "Unavailable"


def _candidate_row(candidate: Record, chosen: tuple[str, ...]) -> dict[str, str]:
    path = _strings(candidate.get("edge_ids"))
    edges = _records(candidate.get("edge_estimates"))
    tokens = dict.fromkeys(
        token for edge in edges for token in _strings(edge.get("commitment_tokens"))
    )
    score = candidate.get("historical_score")
    kind = candidate.get("estimate_kind")
    rank = candidate.get("rank")
    return {
        "Route": " → ".join(path) or "Unavailable",
        "Chosen": "Yes" if path and path == chosen else "—",
        "Rank": str(rank) if type(rank) is int else "—",
        "Estimate": ESTIMATE_LABELS.get(kind, _label(kind))
        if isinstance(kind, str)
        else "Unavailable",
        "Forecast arrival (s)": _seconds(candidate.get("predicted_arrival_ms")),
        "Estimated walk (s)": _edge_total(edges, "walk_ms"),
        "Estimated wait (s)": _edge_total(edges, "wait_ms"),
        "Used intent tokens": ", ".join(tokens) or "—",
        "Historical score (unitless)": f"{score:g}"
        if type(score) in (float, int)
        else "Unavailable",
        "Reason": _label(candidate.get("reason")),
    }


def render_decision(
    zone: ZoneMap, decision: ReplayDecision, events: Sequence[Event]
) -> None:
    linked = tuple(
        event
        for event in events
        if event.payload.get("decision_id") == decision.decision_id
        or (
            decision.request_id is not None
            and event.payload.get("request_id") == decision.request_id
        )
    )
    evidence = next(
        (
            event.payload
            for event in reversed(linked)
            if event.type in (EventType.RECOMMEND, EventType.HOLD_ALERT)
        ),
        {},
    )
    st.write(f"Reason · {_label(evidence.get('reason'))}")
    age = evidence.get("observation_age_ms")
    st.caption(
        f"Observation age · {f'{age:,} ms' if type(age) is int else 'Unavailable'}"
    )
    if evidence.get("reason") == DecisionReason.STALE_STATIC_FALLBACK or any(
        event.type is EventType.STALE_FALLBACK for event in linked
    ):
        st.warning("Stale observations · static route fallback")
    if type(evidence.get("predicted_route_ms")) is int:
        st.caption(
            f"Estimated travel time · {_seconds(evidence['predicted_route_ms'])} s"
        )

    candidates = _records(evidence.get("candidates"))
    if not candidates:
        candidates = tuple(
            candidate
            for event in linked
            if event.type is EventType.CANDIDATE_EVALUATED
            and isinstance(
                candidate := event.payload.get("candidate", event.payload), Mapping
            )
        )
    if candidates:
        st.dataframe(
            [_candidate_row(candidate, decision.edge_ids) for candidate in candidates],
            hide_index=True,
            width="stretch",
        )
    else:
        st.caption("No candidate estimates recorded at this event.")

    tokens = {
        token
        for event in linked
        if event.type is EventType.DECISION_RESPONSE
        and event.payload.get("action") == ResponseAction.ACCEPT
        for token in _strings(event.payload.get("move_tokens"))
    }

    def matches_move(event: Event) -> bool:
        token = event.payload.get("move_token")
        return event.payload.get("decision_id") == decision.decision_id or (
            isinstance(token, str) and token in tokens
        )

    target_edges = {
        edge.edge_id
        for edge in zone.edges
        if edge.to_node_id == decision.target_node_id
    }
    # Only a linked physical exit can establish an observed arrival for this decision.
    arrival = next(
        (
            event.t_ms
            for event in events
            if event.type is EventType.GATE_EXIT
            and isinstance(edge_id := event.payload.get("edge_id"), str)
            and edge_id in target_edges
            and matches_move(event)
        ),
        None,
    )
    st.caption(
        f"Observed target arrival · {f'{_seconds(arrival)} s' if arrival is not None else 'Unavailable'}"
    )

    updates = tuple(
        event
        for event in events
        if event.type is EventType.TRAIL_UPDATE and matches_move(event)
    )
    if updates:
        st.markdown("**Delivered trail updates**")
        st.dataframe(
            [
                {
                    "Event": event.seq,
                    "Edge": event.payload.get("edge_id"),
                    "Reward": event.payload.get("reward"),
                    "Historical score after": event.payload.get("score_after"),
                }
                for event in updates
            ],
            hide_index=True,
            width="stretch",
        )
    else:
        st.caption("No linked trail updates recorded at this event.")
