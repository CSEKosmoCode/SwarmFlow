"""Policy sessions created once per run from the public domain contracts."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from swarmflow.domain import (
    Decision,
    DecisionContext,
    DecisionKind,
    DecisionReason,
    EdgeEstimate,
    EstimateKind,
    PolicyId,
    PolicyNotice,
    PolicySession,
    PolicyTrace,
    RouteCandidate,
    RunConfig,
    ZoneMap,
    traversal_time_ms,
)
from swarmflow.routing import shortest_path


def static_decision(
    context: DecisionContext,
    *,
    policy_version: int,
    zone: ZoneMap | None = None,
    fallback_reason: DecisionReason | None = None,
) -> Decision:
    """Build the free-flow decision used by the baseline and adaptive fallbacks."""
    if context.node_id == context.target_node_id:
        raise ValueError("A picker already at its target needs no route decision")

    route = shortest_path(
        context.allowed_edges, context.node_id, context.target_node_id
    )
    decision_id = f"decision:{context.request_id}"
    if route is None:
        return Decision(
            decision_id=decision_id,
            request_id=context.request_id,
            order_id=context.order_id,
            line_index=context.line_index,
            kind=DecisionKind.HOLD,
            reason=DecisionReason.NO_PERMITTED_PATH,
            observation_age_ms=context.observation_age_ms,
            policy_version=policy_version,
        )

    reason = fallback_reason or DecisionReason.DIRECT_FASTEST
    if fallback_reason is None and zone is not None and context.topology_revision > 0:
        original_route = shortest_path(
            zone.edges, context.node_id, context.target_node_id
        )
        if original_route is not None and original_route != route:
            reason = DecisionReason.CLOSURE_DETOUR

    arrival_ms = context.t_ms
    edge_estimates = []
    for edge in route:
        walk_ms = traversal_time_ms(edge.length_mm, context.speed_mm_per_s)
        edge_estimates.append(
            EdgeEstimate(
                edge_id=edge.edge_id,
                gate_id=edge.gate_id,
                queue_eta_ms=arrival_ms,
                walk_ms=walk_ms,
                wait_ms=0,
            )
        )
        arrival_ms += walk_ms

    candidate = RouteCandidate(
        edge_ids=tuple(edge.edge_id for edge in route),
        distance_mm=sum(edge.length_mm for edge in route),
        estimate_kind=EstimateKind.FREE_FLOW,
        predicted_arrival_ms=arrival_ms,
        edge_estimates=tuple(edge_estimates),
        rank=1,
        reason=reason,
    )
    return Decision(
        decision_id=decision_id,
        request_id=context.request_id,
        order_id=context.order_id,
        line_index=context.line_index,
        kind=DecisionKind.ROUTE,
        reason=reason,
        chosen_edge_ids=candidate.edge_ids,
        estimate_kind=candidate.estimate_kind,
        observation_age_ms=context.observation_age_ms,
        candidates=(candidate,),
        policy_version=policy_version,
    )


@dataclass(frozen=True, slots=True)
class StaticPolicy:
    config: RunConfig
    zone: ZoneMap | None = None

    def decide(self, context: DecisionContext) -> Decision:
        return static_decision(
            context, policy_version=self.config.policy_version, zone=self.zone
        )

    def apply_notice(self, notice: PolicyNotice) -> tuple[PolicyTrace, ...]:
        # Static guidance does not retain telemetry or publish soft commitments.
        return ()


_POLICY_FACTORIES: Mapping[
    str, Callable[[RunConfig, ZoneMap | None], PolicySession]
] = {PolicyId.STATIC: StaticPolicy}
AVAILABLE_POLICY_IDS = tuple(_POLICY_FACTORIES)


def create_policy(config: RunConfig, *, zone: ZoneMap | None = None) -> PolicySession:
    """Create an isolated session. A matching public zone enables closure reasons."""
    factory = _POLICY_FACTORIES.get(config.policy_id)
    if factory is None:
        raise ValueError(f"Unsupported policy ID: {config.policy_id!r}")
    return factory(config, zone)
