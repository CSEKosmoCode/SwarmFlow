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
        "Chosen": "Yes" if path and path == chosen else "—",
        "Forecast arrival (s)": _seconds(candidate.get("predicted_arrival_ms")),
        "Estimated wait (s)": _edge_total(edges, "wait_ms"),
        "Estimated walk (s)": _edge_total(edges, "walk_ms"),
        "Route": " → ".join(path) or "Unavailable",
        "Rank": str(rank) if type(rank) is int else "—",
        "Estimate": ESTIMATE_LABELS.get(kind, _label(kind))
        if isinstance(kind, str)
        else "Unavailable",
        "Used intent tokens": ", ".join(tokens) or "—",
        "Historical score (unitless)": f"{score:g}"
        if type(score) in (float, int)
        else "Unavailable",
        "Reason": _label(candidate.get("reason")),
    }


def _observed_arrival(
    zone: ZoneMap,
    decision: ReplayDecision,
    accepted: Event | None,
    events: Sequence[Event],
) -> int | None:
    if accepted is None:
        return None
    tokens = _strings(accepted.payload.get("move_tokens"))
    target_edges = {
        edge.edge_id
        for edge in zone.edges
        if edge.to_node_id == decision.target_node_id
    }
    for event in events:
        if event.seq <= accepted.seq or event.type != EventType.GATE_EXIT:
            continue
        move = event.payload
        if move.get("edge_id") not in target_edges:
            continue
        if (
            move.get("move_token") in tokens
            or move.get("decision_id") == decision.decision_id
        ):
            return event.t_ms
        # Each junction creates new tokens. Follow the same assigned stop through
        # replans, including the return to packing where line_index is null.
        fields = ("picker_id", "order_id", "line_index", "target_id")
        if all(
            field in accepted.payload
            and field in move
            and move[field] == accepted.payload[field]
            for field in fields
        ):
            return event.t_ms
    return None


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
    if decision.response in (ResponseAction.DECLINE, ResponseAction.TIMEOUT):
        st.warning(
            "Recommendation declined"
            if decision.response == ResponseAction.DECLINE
            else "Response timed out"
        )
    elif evidence.get("reason") == DecisionReason.NO_PERMITTED_PATH:
        st.warning("Route unavailable · waiting for a permitted path")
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

    # A later decline also emits a hold. Keep the original forecast visible.
    recommendation = next(
        (event.payload for event in linked if event.type == EventType.RECOMMEND),
        evidence,
    )
    sampling = recommendation.get("sampling")
    if isinstance(sampling, Mapping):
        st.caption(
            f"Virtual ants · {sampling['completed']}/{sampling['attempted']} walks reached the target"
            f" · {sampling['added_paths']} new routes"
        )
    candidates = _records(recommendation.get("candidates"))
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
        chosen = next(
            (c for c in candidates if _strings(c.get("edge_ids")) == decision.edge_ids),
            {},
        )
        shortest = next(
            (c for c in candidates if c.get("reason") == "SHORTEST_DISTANCE_SEED"),
            {},
        )
        eta = chosen.get("predicted_arrival_ms")
        direct_eta = shortest.get("predicted_arrival_ms")
        if type(eta) is int and type(direct_eta) is int and eta < direct_eta:
            st.info(
                f"Forecast arrival is {(direct_eta - eta) / 1000:g} s earlier than on the shortest walk."
            )
        st.dataframe(
            [_candidate_row(candidate, decision.edge_ids) for candidate in candidates],
            hide_index=True,
            width="stretch",
        )
    else:
        st.caption("No candidate estimates recorded at this event.")

    accepted = next(
        (
            event
            for event in linked
            if event.type == EventType.DECISION_RESPONSE
            and event.payload.get("action") == ResponseAction.ACCEPT
        ),
        None,
    )
    tokens = _strings(accepted.payload.get("move_tokens")) if accepted else ()

    def matches_move(event: Event) -> bool:
        token = event.payload.get("move_token")
        return event.payload.get("decision_id") == decision.decision_id or (
            isinstance(token, str) and token in tokens
        )

    arrival = _observed_arrival(zone, decision, accepted, events)
    wait = next(
        (
            event.payload.get("queue_wait_ms")
            for event in linked
            if event.type in (EventType.GATE_ADMIT, EventType.GATE_CANCEL)
        ),
        None,
    )
    st.caption(f"Measured first-gate wait (s) · {_seconds(wait)}")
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
