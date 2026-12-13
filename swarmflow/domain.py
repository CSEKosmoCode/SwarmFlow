"""Shared data contracts for the simulator, policies, and evidence consumers."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType
from typing import Final, Protocol

SCHEMA_VERSION: Final = 1
RUN_VERSION: Final = 1

type JsonValue = (
    str
    | int
    | float
    | bool
    | None
    | list[JsonValue]
    | tuple[JsonValue, ...]
    | Mapping[str, JsonValue]
)


class ScenarioId(StrEnum):
    NORMAL = "normal"
    PEAK = "peak"
    CLOSURE = "closure"
    SPARSE = "sparse"
    FORK_DEMO = "fork_demo"


class PolicyId(StrEnum):
    STATIC = "static"
    LIVE_QUEUE = "live_queue"
    ANT_TRAILS = "ant_trails"
    SWARM = "swarm"
    SWARM_NO_TRAIL = "swarm_no_trail"


class EventType(StrEnum):
    ORDER_RELEASE = "ORDER_RELEASE"
    ORDER_DISPATCH = "ORDER_DISPATCH"
    SERVICE_START = "SERVICE_START"
    SERVICE_COMPLETE = "SERVICE_COMPLETE"
    ORDER_RETURN = "ORDER_RETURN"
    DECISION_REQUEST = "DECISION_REQUEST"
    CANDIDATE_EVALUATED = "CANDIDATE_EVALUATED"
    RECOMMEND = "RECOMMEND"
    DECISION_RESPONSE = "DECISION_RESPONSE"
    HOLD_ALERT = "HOLD_ALERT"
    GATE_REQUEST = "GATE_REQUEST"
    GATE_QUEUE = "GATE_QUEUE"
    GATE_ADMIT = "GATE_ADMIT"
    GATE_EXIT = "GATE_EXIT"
    GATE_CANCEL = "GATE_CANCEL"
    CLOSURE = "CLOSURE"
    REOPEN = "REOPEN"
    SNAPSHOT_DELIVERED = "SNAPSHOT_DELIVERED"
    SNAPSHOT_SUPPRESSED = "SNAPSHOT_SUPPRESSED"
    PASSAGE_DELIVERED = "PASSAGE_DELIVERED"
    RESERVATION_ADD = "RESERVATION_ADD"
    RESERVATION_REPLACE = "RESERVATION_REPLACE"
    RESERVATION_EXPIRE = "RESERVATION_EXPIRE"
    RESERVATION_REMOVE = "RESERVATION_REMOVE"
    TRAIL_UPDATE = "TRAIL_UPDATE"
    STALE_FALLBACK = "STALE_FALLBACK"
    REPEATED_JUNCTION_FALLBACK = "REPEATED_JUNCTION_FALLBACK"
    RUN_TERMINATED = "RUN_TERMINATED"


class RunStatus(StrEnum):
    COMPLETED = "completed"
    INCOMPLETE = "incomplete"
    FAILED = "failed"


class TopologyAction(StrEnum):
    CLOSE = "close"
    REOPEN = "reopen"


class ResponseAction(StrEnum):
    ACCEPT = "accept"
    DECLINE = "decline"
    TIMEOUT = "timeout"
    RETRY = "retry"


class DecisionKind(StrEnum):
    ROUTE = "route"
    HOLD = "hold"


class EstimateKind(StrEnum):
    FREE_FLOW = "free_flow"
    LIVE_ETA = "live_eta"
    HISTORICAL_SCORE = "historical_score"


class DecisionReason(StrEnum):
    DIRECT_FASTEST = "DIRECT_FASTEST"
    VISIBLE_QUEUE_DETOUR = "VISIBLE_QUEUE_DETOUR"
    EXPECTED_ARRIVAL_CONFLICT = "EXPECTED_ARRIVAL_CONFLICT"
    CLOSURE_DETOUR = "CLOSURE_DETOUR"
    KEPT_ROUTE_ON_TIE = "KEPT_ROUTE_ON_TIE"
    STALE_STATIC_FALLBACK = "STALE_STATIC_FALLBACK"
    NO_PERMITTED_PATH = "NO_PERMITTED_PATH"


class RouteClearReason(StrEnum):
    DECLINED = "declined"
    TIMEOUT = "timeout"
    HOLD = "hold"
    TARGET_REACHED = "target_reached"
    INVALIDATED = "invalidated"
    WITHDRAWN = "withdrawn"


def traversal_time_ms(length_mm: int, speed_mm_per_s: int) -> int:
    """Round a positive edge traversal up to the next whole millisecond."""
    if type(length_mm) is not int or length_mm <= 0:
        raise ValueError("length_mm must be a positive integer")
    if type(speed_mm_per_s) is not int or speed_mm_per_s <= 0:
        raise ValueError("speed_mm_per_s must be a positive integer")
    return (length_mm * 1_000 + speed_mm_per_s - 1) // speed_mm_per_s


def _freeze_sequences(record: object, *names: str) -> None:
    # Copy caller-owned lists as well as accepting already immutable tuples.
    for name in names:
        items = getattr(record, name)
        if not isinstance(items, (list, tuple)):
            raise TypeError(f"{name} must be an ordered list or tuple")
        object.__setattr__(record, name, tuple(items))


def _require_nonnegative_int(name: str, value: int) -> None:
    if type(value) is not int or value < 0:
        raise ValueError(f"{name} must be a nonnegative integer")


def _freeze_json_value(value: JsonValue) -> JsonValue:
    # The leaves of snapshots and candidate records are already immutable.
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    if isinstance(value, (list, tuple)):
        return tuple(_freeze_json_value(item) for item in value) if value else ()
    if isinstance(value, Mapping):
        return _freeze_json_mapping(value)
    raise TypeError(f"Unsupported JSON value: {type(value).__name__}")


def _freeze_json_mapping(payload: Mapping[str, JsonValue]) -> Mapping[str, JsonValue]:
    if not isinstance(payload, (dict, Mapping)):
        raise TypeError("Expected a JSON object with string keys")
    frozen = {}
    for key, value in payload.items():
        if not isinstance(key, str):
            raise TypeError("Expected a JSON object with string keys")
        frozen[key] = _freeze_json_value(value)
    return MappingProxyType(frozen)


def _encode_mapping(value: object) -> dict[str, JsonValue]:
    if isinstance(value, (MappingProxyType, Mapping)):
        return dict(value)
    raise TypeError(f"Unsupported JSON value: {type(value).__name__}")


def canonical_json_bytes(value: JsonValue) -> bytes:
    """Encode one JSON value with stable key order, compact spacing, and UTF-8."""
    return json.dumps(
        value,
        default=_encode_mapping,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


@dataclass(frozen=True, slots=True, kw_only=True)
class Node:
    node_id: str
    x_mm: int
    y_mm: int


@dataclass(frozen=True, slots=True, kw_only=True)
class DirectedEdge:
    edge_id: str
    from_node_id: str
    to_node_id: str
    length_mm: int
    gate_id: str


@dataclass(frozen=True, slots=True, kw_only=True)
class GateSpec:
    gate_id: str
    capacity: int


@dataclass(frozen=True, slots=True, kw_only=True)
class PickPoint:
    pick_point_id: str
    node_id: str


@dataclass(frozen=True, slots=True, kw_only=True)
class ZoneMap:
    map_id: str
    graph_digest: str
    nodes: tuple[Node, ...]
    edges: tuple[DirectedEdge, ...]
    gates: tuple[GateSpec, ...]
    pick_points: tuple[PickPoint, ...]
    packing_node_id: str
    schema_version: int = SCHEMA_VERSION

    def __post_init__(self) -> None:
        _freeze_sequences(self, "nodes", "edges", "gates", "pick_points")


@dataclass(frozen=True, slots=True, kw_only=True)
class PickerSpec:
    picker_id: str
    speed_mm_per_s: int


@dataclass(frozen=True, slots=True, kw_only=True)
class OrderLine:
    pick_point_id: str
    service_ms: int


@dataclass(frozen=True, slots=True, kw_only=True)
class OrderSpec:
    order_id: str
    picker_id: str
    release_at_ms: int
    lines: tuple[OrderLine, ...]

    def __post_init__(self) -> None:
        _freeze_sequences(self, "lines")


@dataclass(frozen=True, slots=True, kw_only=True)
class TopologyChange:
    t_ms: int
    action: TopologyAction
    edge_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        _freeze_sequences(self, "edge_ids")


@dataclass(frozen=True, slots=True, kw_only=True)
class ScriptedResponse:
    t_ms: int
    picker_id: str
    action: ResponseAction
    decision_ordinal: int | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class InitialTraversal:
    """A scripted occupant already in a gate when the wave starts."""

    edge_id: str
    move_token: str
    remaining_ms: int


@dataclass(frozen=True, slots=True, kw_only=True)
class ObservationSchedule:
    interval_ms: int
    suppress_every_nth: int | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class WorkloadManifest:
    scenario_id: str
    workload_seed: int
    map_digest: str
    manifest_digest: str
    pickers: tuple[PickerSpec, ...]
    orders: tuple[OrderSpec, ...]
    observation_schedule: ObservationSchedule
    watchdog_ms: int
    topology_changes: tuple[TopologyChange, ...] = ()
    scripted_responses: tuple[ScriptedResponse, ...] = ()
    initial_traversals: tuple[InitialTraversal, ...] = ()
    schema_version: int = SCHEMA_VERSION
    case_id: str | None = None
    hot_pick_point_ids: tuple[str, ...] = ()
    provenance: str = "synthetic"

    def __post_init__(self) -> None:
        _freeze_sequences(
            self,
            "pickers",
            "orders",
            "topology_changes",
            "scripted_responses",
            "initial_traversals",
            "hot_pick_point_ids",
        )

    @property
    def hot_pick_proportion(self) -> float | None:
        if not self.hot_pick_point_ids:
            return None
        lines = tuple(line for order in self.orders for line in order.lines)
        if not lines:
            return None
        hot_points = set(self.hot_pick_point_ids)
        return sum(line.pick_point_id in hot_points for line in lines) / len(lines)


@dataclass(frozen=True, slots=True, kw_only=True)
class RunConfig:
    policy_id: str
    routing_seed: int
    parameters: Mapping[str, JsonValue] = field(default_factory=dict)
    source_revision: str | None = None
    runtime_versions: Mapping[str, str] = field(default_factory=dict)
    policy_version: int = 1
    run_version: int = RUN_VERSION
    schema_version: int = SCHEMA_VERSION

    def __post_init__(self) -> None:
        object.__setattr__(self, "parameters", _freeze_json_mapping(self.parameters))
        object.__setattr__(
            self, "runtime_versions", MappingProxyType(dict(self.runtime_versions))
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class ObservedSlot:
    move_token: str
    estimated_finish_ms: int


@dataclass(frozen=True, slots=True, kw_only=True)
class ObservedWaiter:
    move_token: str
    edge_id: str
    nominal_traversal_ms: int


@dataclass(frozen=True, slots=True, kw_only=True)
class GateObservation:
    gate_id: str
    active_slots: tuple[ObservedSlot, ...] = ()
    waiters: tuple[ObservedWaiter, ...] = ()  # In observed FIFO order.

    def __post_init__(self) -> None:
        _freeze_sequences(self, "active_slots", "waiters")


@dataclass(frozen=True, slots=True, kw_only=True)
class ObservationSnapshot:
    snapshot_id: str
    observed_at_ms: int
    delivered_at_ms: int
    gates: tuple[GateObservation, ...]

    def __post_init__(self) -> None:
        _require_nonnegative_int("observed_at_ms", self.observed_at_ms)
        _require_nonnegative_int("delivered_at_ms", self.delivered_at_ms)
        if self.observed_at_ms > self.delivered_at_ms:
            raise ValueError("A snapshot must be observed before or at delivery")
        _freeze_sequences(self, "gates")


@dataclass(frozen=True, slots=True, kw_only=True)
class PassageOutcome:
    completion_id: str
    move_token: str
    edge_id: str
    gate_id: str
    target_id: str
    queue_arrival_ms: int
    entry_ms: int
    exit_ms: int
    observed_at_ms: int
    delivered_at_ms: int


@dataclass(frozen=True, slots=True, kw_only=True)
class DecisionContext:
    run_id: str
    request_id: str
    t_ms: int
    picker_id: str
    decision_ordinal: int
    order_id: str
    line_index: int | None  # Zero-based, or None when returning to packing.
    node_id: str
    target_id: str
    target_node_id: str
    speed_mm_per_s: int
    map_id: str
    graph_digest: str
    topology_revision: int
    allowed_edges: tuple[DirectedEdge, ...]
    gates: tuple[GateSpec, ...]
    active_route_edge_ids: tuple[str, ...] = ()
    repeated_junction_fallback: bool = False
    snapshot: ObservationSnapshot | None = None

    def __post_init__(self) -> None:
        _require_nonnegative_int("t_ms", self.t_ms)
        if self.snapshot is not None and self.snapshot.delivered_at_ms > self.t_ms:
            raise ValueError("Decision context cannot contain undelivered telemetry")
        _freeze_sequences(self, "allowed_edges", "gates", "active_route_edge_ids")

    @property
    def observation_age_ms(self) -> int | None:
        if self.snapshot is None:
            return None
        return self.t_ms - self.snapshot.observed_at_ms


@dataclass(frozen=True, slots=True, kw_only=True)
class EdgeEstimate:
    edge_id: str
    gate_id: str
    queue_eta_ms: int
    walk_ms: int
    wait_ms: int
    commitment_tokens: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _freeze_sequences(self, "commitment_tokens")


@dataclass(frozen=True, slots=True, kw_only=True)
class RouteCandidate:
    edge_ids: tuple[str, ...]
    distance_mm: int
    estimate_kind: EstimateKind
    predicted_arrival_ms: int | None = None
    historical_score: float | None = None
    edge_estimates: tuple[EdgeEstimate, ...] = ()
    rank: int | None = None
    reason: str | None = None

    def __post_init__(self) -> None:
        _freeze_sequences(self, "edge_ids", "edge_estimates")


@dataclass(frozen=True, slots=True, kw_only=True)
class SamplingStats:
    """Count virtual walks before deduplication and new paths after it."""

    attempted: int
    completed: int
    added_paths: int


@dataclass(frozen=True, slots=True, kw_only=True)
class Decision:
    decision_id: str
    request_id: str
    order_id: str
    line_index: int | None
    kind: DecisionKind
    reason: str
    chosen_edge_ids: tuple[str, ...] = ()
    estimate_kind: EstimateKind | None = None
    observation_age_ms: int | None = None
    candidates: tuple[RouteCandidate, ...] = ()
    policy_version: int = 1
    sampling: SamplingStats | None = None

    def __post_init__(self) -> None:
        kind = DecisionKind(self.kind)
        _freeze_sequences(self, "chosen_edge_ids", "candidates")
        if kind is DecisionKind.ROUTE and not self.chosen_edge_ids:
            raise ValueError("A route decision requires at least one edge")
        if kind is DecisionKind.HOLD and self.chosen_edge_ids:
            raise ValueError("A hold decision cannot contain edges")
        object.__setattr__(self, "kind", kind)

    @property
    def first_edge_id(self) -> str | None:
        return self.chosen_edge_ids[0] if self.chosen_edge_ids else None


@dataclass(frozen=True, slots=True, kw_only=True)
class ForecastSlot:
    route_version: int
    move_token: str
    picker_id: str
    target_id: str
    edge_id: str
    gate_id: str
    eta_ms: int
    duration_ms: int
    expires_at_ms: int
    acceptance_seq: int


@dataclass(frozen=True, slots=True, kw_only=True)
class TimeAdvanced:
    t_ms: int


@dataclass(frozen=True, slots=True, kw_only=True)
class SnapshotDelivered:
    snapshot: ObservationSnapshot
    passages: tuple[PassageOutcome, ...] = ()

    def __post_init__(self) -> None:
        _freeze_sequences(self, "passages")
        if any(
            passage.delivered_at_ms != self.snapshot.delivered_at_ms
            for passage in self.passages
        ):
            raise ValueError("A passage must belong to the current snapshot delivery")


@dataclass(frozen=True, slots=True, kw_only=True)
class RouteAccepted:
    """Soft intent sent to the policy before the simulator requests gate entry."""

    t_ms: int
    context: DecisionContext
    decision: Decision
    route_version: int
    acceptance_seq: int
    move_tokens: tuple[str, ...]

    def __post_init__(self) -> None:
        _freeze_sequences(self, "move_tokens")
        _require_nonnegative_int("t_ms", self.t_ms)
        if self.t_ms < self.context.t_ms:
            raise ValueError("A route cannot be accepted before its decision request")
        if self.decision.kind is not DecisionKind.ROUTE:
            raise ValueError("Only a route decision can be accepted")
        if (
            self.decision.request_id != self.context.request_id
            or self.decision.order_id != self.context.order_id
            or self.decision.line_index != self.context.line_index
        ):
            raise ValueError(
                "Accepted decision must match the context request and order line"
            )
        if len(self.move_tokens) != len(self.decision.chosen_edge_ids):
            raise ValueError("An accepted route requires one move token per edge")
        if len(set(self.move_tokens)) != len(self.move_tokens):
            raise ValueError("Move tokens must be unique within a route")


@dataclass(frozen=True, slots=True, kw_only=True)
class MoveFulfilled:
    t_ms: int
    picker_id: str
    route_version: int
    move_token: str


@dataclass(frozen=True, slots=True, kw_only=True)
class RouteCleared:
    t_ms: int
    picker_id: str
    route_version: int
    reason: RouteClearReason


type PolicyNotice = (
    TimeAdvanced | SnapshotDelivered | RouteAccepted | MoveFulfilled | RouteCleared
)


@dataclass(frozen=True, slots=True, kw_only=True)
class PolicyTrace:
    """Policy evidence awaiting a simulator-assigned event sequence."""

    type: EventType
    payload: Mapping[str, JsonValue]

    def __post_init__(self) -> None:
        object.__setattr__(self, "type", EventType(self.type))
        object.__setattr__(self, "payload", _freeze_json_mapping(self.payload))


class PolicySession(Protocol):
    def decide(self, context: DecisionContext) -> Decision: ...

    def apply_notice(self, notice: PolicyNotice) -> tuple[PolicyTrace, ...]: ...


@dataclass(frozen=True, slots=True, kw_only=True)
class Event:
    run_id: str
    seq: int
    t_ms: int
    type: EventType
    payload: Mapping[str, JsonValue]
    schema_version: int = SCHEMA_VERSION

    def __post_init__(self) -> None:
        if (
            type(self.schema_version) is not int
            or self.schema_version != SCHEMA_VERSION
        ):
            raise ValueError(
                f"Unsupported event schema version: {self.schema_version!r}"
            )
        if not isinstance(self.run_id, str) or not self.run_id:
            raise ValueError("run_id must be a nonempty string")
        _require_nonnegative_int("seq", self.seq)
        _require_nonnegative_int("t_ms", self.t_ms)
        object.__setattr__(self, "type", EventType(self.type))
        object.__setattr__(self, "payload", _freeze_json_mapping(self.payload))

    def to_jsonl(self) -> bytes:
        """Encode the event envelope as one newline-terminated UTF-8 record."""
        return (
            canonical_json_bytes(
                {
                    "schema_version": self.schema_version,
                    "run_id": self.run_id,
                    "seq": self.seq,
                    "t_ms": self.t_ms,
                    "type": self.type,
                    "payload": self.payload,
                }
            )
            + b"\n"
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class WaveTrace:
    run_id: str
    status: RunStatus
    events: tuple[Event, ...]

    def __post_init__(self) -> None:
        _freeze_sequences(self, "events")
