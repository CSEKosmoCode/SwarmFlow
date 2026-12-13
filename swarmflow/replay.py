"""Read-only playback of a run's canonical event sequence."""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from enum import StrEnum

from swarmflow.domain import Event, EventType, ResponseAction, ZoneMap


class PickerStatus(StrEnum):
    AT_NODE = "At a junction"
    QUEUED = "Queued"
    TRAVERSING = "Traversing"
    SERVICING = "Picking"
    HOLDING = "On hold"


@dataclass(frozen=True, slots=True)
class ReplayPicker:
    picker_id: str
    node_id: str | None = None
    edge_id: str | None = None
    status: PickerStatus | None = None


@dataclass(frozen=True, slots=True)
class ReplayDecision:
    decision_id: str
    picker_id: str
    edge_ids: tuple[str, ...] = ()
    target_node_id: str | None = None
    response: ResponseAction | None = None
    request_id: str | None = None
    node_id: str | None = None


@dataclass(frozen=True, slots=True)
class ReplayFrame:
    event: Event | None
    closed_edge_ids: frozenset[str]
    pickers: tuple[ReplayPicker, ...]
    decisions: tuple[ReplayDecision, ...]


def _text(event: Event, field: str) -> str | None:
    value = event.payload.get(field)
    return value if isinstance(value, str) else None


def _edge_ids(event: Event, field: str) -> tuple[str, ...]:
    value = event.payload.get(field)
    return (
        tuple(item for item in value if isinstance(item, str))
        if isinstance(value, tuple)
        else ()
    )


def project_frame(
    zone: ZoneMap, events: Sequence[Event], seq: int | None
) -> ReplayFrame:
    """Fold one ordered trace through seq, inclusive. None shows the initial map."""
    edges = {edge.edge_id: edge for edge in zone.edges}
    pick_points = {point.pick_point_id: point.node_id for point in zone.pick_points}
    closed: set[str] = set()
    pickers: dict[str, ReplayPicker] = {}
    decisions: dict[str, ReplayDecision] = {}
    request_targets: dict[str, str] = {}
    current = None

    for event in events:
        if seq is None or event.seq > seq:
            break
        current = event
        kind = event.type
        if kind is EventType.CLOSURE:
            closed.update(_edge_ids(event, "edge_ids"))
        elif kind is EventType.REOPEN:
            closed.difference_update(_edge_ids(event, "edge_ids"))

        picker_id = _text(event, "picker_id")
        if picker_id is None:
            continue

        picker = pickers.get(picker_id, ReplayPicker(picker_id))
        node_id = _text(event, "node_id")
        edge = edges.get(_text(event, "edge_id") or "")
        request_id = _text(event, "request_id")
        target_id = _text(event, "target_id")
        target_node = _text(event, "target_node_id")
        if target_node is None and target_id is not None:
            target_node = pick_points.get(target_id, target_id)
        if kind is EventType.DECISION_REQUEST and request_id and target_node:
            request_targets[request_id] = target_node

        match kind:
            case EventType.ORDER_DISPATCH | EventType.ORDER_RETURN:
                picker = ReplayPicker(
                    picker_id, zone.packing_node_id, status=PickerStatus.AT_NODE
                )
            case EventType.DECISION_REQUEST | EventType.RECOMMEND if (
                node_id is not None
            ):
                picker = replace(
                    picker,
                    node_id=node_id,
                    status=picker.status or PickerStatus.AT_NODE,
                )
            case EventType.GATE_REQUEST | EventType.GATE_CANCEL if edge is not None:
                picker = ReplayPicker(
                    picker_id, edge.from_node_id, status=PickerStatus.AT_NODE
                )
            case EventType.GATE_QUEUE if edge is not None:
                picker = ReplayPicker(
                    picker_id, edge.from_node_id, edge.edge_id, PickerStatus.QUEUED
                )
            case EventType.GATE_ADMIT if edge is not None:
                picker = ReplayPicker(
                    picker_id, edge_id=edge.edge_id, status=PickerStatus.TRAVERSING
                )
            case EventType.GATE_EXIT if edge is not None:
                picker = ReplayPicker(
                    picker_id, edge.to_node_id, status=PickerStatus.AT_NODE
                )
            case EventType.SERVICE_START | EventType.SERVICE_COMPLETE:
                service_node = pick_points.get(
                    _text(event, "pick_point_id") or "", picker.node_id
                )
                status = (
                    PickerStatus.SERVICING
                    if kind is EventType.SERVICE_START
                    else PickerStatus.AT_NODE
                )
                picker = ReplayPicker(picker_id, service_node, status=status)
            case EventType.HOLD_ALERT:
                picker = replace(picker, status=PickerStatus.HOLDING)
            case EventType.DECISION_RESPONSE if (
                picker.status is PickerStatus.HOLDING
                and _text(event, "action") == ResponseAction.ACCEPT
            ):
                picker = replace(picker, status=PickerStatus.AT_NODE)
        pickers[picker_id] = picker

        decision_id = _text(event, "decision_id")
        if decision_id is None or kind not in (
            EventType.RECOMMEND,
            EventType.DECISION_RESPONSE,
            EventType.HOLD_ALERT,
        ):
            continue
        decision = decisions.get(decision_id, ReplayDecision(decision_id, picker_id))
        path = decision.edge_ids
        if "chosen_edge_ids" in event.payload:
            path = _edge_ids(event, "chosen_edge_ids")
        target_node = (
            target_node
            or request_targets.get(request_id or "")
            or decision.target_node_id
        )
        if target_node is None and path and path[-1] in edges:
            # An excerpt can start at acceptance, with the destination only in the path.
            target_node = edges[path[-1]].to_node_id
        action = _text(event, "action")
        response = (
            ResponseAction(action) if action in ResponseAction else decision.response
        )
        decisions[decision_id] = replace(
            decision,
            node_id=node_id or decision.node_id,
            edge_ids=path,
            target_node_id=target_node,
            response=response,
            request_id=request_id or decision.request_id,
        )

    return ReplayFrame(
        current,
        frozenset(closed),
        tuple(pickers[picker_id] for picker_id in sorted(pickers)),
        tuple(decisions.values()),
    )
