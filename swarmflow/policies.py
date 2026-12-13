"""Policy sessions created once per run from the public domain contracts."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from functools import cache

from swarmflow.domain import (
    Decision,
    DecisionContext,
    DecisionKind,
    DecisionReason,
    DirectedEdge,
    EdgeEstimate,
    EstimateKind,
    MoveFulfilled,
    PolicyId,
    PolicyNotice,
    PolicySession,
    PolicyTrace,
    RouteAccepted,
    RouteCandidate,
    RouteCleared,
    RunConfig,
    SamplingStats,
    SnapshotDelivered,
    TimeAdvanced,
    ZoneMap,
    traversal_time_ms,
)
from swarmflow.forecast import CommitmentLedger, QueueForecast
from swarmflow.policy_defaults import resolve_defaults
from swarmflow.routing import active_suffix, shortest_path
from swarmflow.trails import TrailMemory, sample_routes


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
        estimate = _free_flow(context, edge, arrival_ms)
        edge_estimates.append(estimate)
        arrival_ms += estimate.walk_ms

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


def _free_flow(
    context: DecisionContext, edge: DirectedEdge, arrival_ms: int
) -> EdgeEstimate:
    return EdgeEstimate(
        edge_id=edge.edge_id,
        gate_id=edge.gate_id,
        queue_eta_ms=arrival_ms,
        walk_ms=traversal_time_ms(edge.length_mm, context.speed_mm_per_s),
        wait_ms=0,
    )


def _eta_candidate(
    context: DecisionContext,
    path: tuple[DirectedEdge, ...],
    estimate: Callable[[DirectedEdge, int], EdgeEstimate],
    origin: str,
) -> RouteCandidate:
    arrival_ms = context.t_ms
    legs = []
    for edge in path:
        leg = estimate(edge, arrival_ms)
        legs.append(leg)
        arrival_ms += leg.wait_ms + leg.walk_ms
    return RouteCandidate(
        edge_ids=tuple(edge.edge_id for edge in path),
        distance_mm=sum(edge.length_mm for edge in path),
        estimate_kind=EstimateKind.LIVE_ETA,
        predicted_arrival_ms=arrival_ms,
        edge_estimates=tuple(legs),
        reason=origin,
    )


def _rank(
    candidates: list[RouteCandidate], suffix: tuple[str, ...]
) -> list[RouteCandidate]:
    def key(candidate: RouteCandidate) -> tuple[float, bool, int, tuple[str, ...]]:
        cost = (
            candidate.predicted_arrival_ms
            if candidate.historical_score is None
            else candidate.historical_score
        )
        assert cost is not None
        return (
            cost,
            candidate.edge_ids != suffix,
            candidate.distance_mm,
            candidate.edge_ids,
        )

    return sorted(candidates, key=key)


class AdaptivePolicy:
    """Share candidate construction and ranking across the four adaptive policies."""

    def __init__(
        self,
        config: RunConfig,
        zone: ZoneMap | None,
        *,
        manifest_digest: str | None = None,
    ) -> None:
        self.config = config
        self.zone = zone
        self._manifest_digest = manifest_digest
        self._defaults = resolve_defaults(config)
        self._mode = PolicyId(config.policy_id)
        self._trails = (
            TrailMemory(self._defaults)
            if self._mode in (PolicyId.ANT_TRAILS, PolicyId.SWARM)
            else None
        )
        self._commitments = (
            CommitmentLedger(self._defaults)
            if self._mode in (PolicyId.SWARM, PolicyId.SWARM_NO_TRAIL)
            else None
        )

    def forecast(self, context: DecisionContext) -> QueueForecast:
        """Read the same public queue and accepted intents for routing and audit."""
        slots = self._commitments.slots if self._commitments is not None else ()
        return QueueForecast(context, slots)

    def decide(self, context: DecisionContext) -> Decision:
        age_ms = context.observation_age_ms
        stale = age_ms is None or age_ms >= self._defaults.freshness_ms
        baseline = static_decision(
            context,
            policy_version=self.config.policy_version,
            zone=self.zone,
            fallback_reason=DecisionReason.STALE_STATIC_FALLBACK if stale else None,
        )
        if (
            stale
            or context.repeated_junction_fallback
            or baseline.kind is DecisionKind.HOLD
        ):
            return baseline

        edges = {edge.edge_id: edge for edge in context.allowed_edges}
        shortest = tuple(edges[edge_id] for edge_id in baseline.chosen_edge_ids)
        suffix = active_suffix(context)
        historical = self._mode is PolicyId.ANT_TRAILS

        if historical:
            estimate = cache(lambda edge, arrival: _free_flow(context, edge, arrival))
        else:
            estimate = cache(self.forecast(context).estimate)

        def duration(edge: DirectedEdge, arrival_ms: int) -> int:
            leg = estimate(edge, arrival_ms)
            return leg.walk_ms + leg.wait_ms

        @cache
        def trail(edge: DirectedEdge) -> float:
            if self._trails is None:
                return 1.0
            return self._trails.score(edge.edge_id, context.target_id, context.t_ms)

        paths = {shortest: "SHORTEST_DISTANCE_SEED"}
        if not historical:
            time_seed = shortest_path(
                context.allowed_edges,
                context.node_id,
                context.target_node_id,
                edge_cost=lambda edge: duration(edge, context.t_ms),
            )
            if time_seed is not None:
                paths.setdefault(time_seed, "FROZEN_TIME_SEED")
        if suffix is not None:
            paths.setdefault(suffix, "ACTIVE_ROUTE_SUFFIX")
        sampling = None
        if self._mode is not PolicyId.LIVE_QUEUE:
            seed_count = len(paths)
            completed = 0
            for path in sample_routes(
                context,
                workload_key=self._manifest_digest or context.graph_digest,
                routing_seed=self.config.routing_seed,
                defaults=self._defaults,
                duration=duration,
                score=trail,
            ):
                completed += 1
                paths.setdefault(path, "ANT_SAMPLE")
            sampling = SamplingStats(
                attempted=self._defaults.ant_attempts,
                completed=completed,
                added_paths=len(paths) - seed_count,
            )

        if historical:
            candidates = [
                RouteCandidate(
                    edge_ids=tuple(edge.edge_id for edge in path),
                    distance_mm=sum(edge.length_mm for edge in path),
                    estimate_kind=EstimateKind.HISTORICAL_SCORE,
                    historical_score=sum(
                        duration(edge, context.t_ms)
                        * self._defaults.trail_initial
                        / trail(edge)
                        for edge in path
                    ),
                    reason=origin,
                )
                for path, origin in paths.items()
            ]
        else:
            candidates = [
                _eta_candidate(context, path, estimate, origin)
                for path, origin in paths.items()
            ]

        suffix_ids = context.active_route_edge_ids if suffix is not None else ()
        ranked = _rank(candidates, suffix_ids)
        chosen = ranked[0]
        reason = baseline.reason
        if (
            len(ranked) > 1
            and chosen.edge_ids == suffix_ids
            and (chosen.predicted_arrival_ms, chosen.historical_score)
            == (ranked[1].predicted_arrival_ms, ranked[1].historical_score)
        ):
            reason = DecisionReason.KEPT_ROUTE_ON_TIE
        elif historical:
            reason = "HISTORICAL_TRAIL_SCORE"
        elif chosen.edge_ids != baseline.chosen_edge_ids:
            reason = DecisionReason.VISIBLE_QUEUE_DETOUR
            if any(
                leg.commitment_tokens
                for candidate in ranked
                for leg in candidate.edge_estimates
            ):
                observed_only = cache(QueueForecast(context).estimate)
                live = [
                    _eta_candidate(context, path, observed_only, origin)
                    for path, origin in paths.items()
                ]
                if _rank(live, suffix_ids)[0].edge_ids != chosen.edge_ids:
                    reason = DecisionReason.EXPECTED_ARRIVAL_CONFLICT

        return replace(
            baseline,
            reason=reason,
            chosen_edge_ids=chosen.edge_ids,
            estimate_kind=chosen.estimate_kind,
            sampling=sampling,
            candidates=tuple(
                replace(candidate, rank=index)
                for index, candidate in enumerate(ranked, 1)
            ),
        )

    def apply_notice(self, notice: PolicyNotice) -> tuple[PolicyTrace, ...]:
        ledger = self._commitments
        match notice:
            case SnapshotDelivered():
                return self._trails.observe(notice) if self._trails is not None else ()
            case RouteAccepted() if ledger is not None:
                return ledger.accept(notice)
            case TimeAdvanced() if ledger is not None:
                return ledger.expire(notice.t_ms)
            case MoveFulfilled() if ledger is not None:
                return ledger.fulfill(notice)
            case RouteCleared() if ledger is not None:
                return ledger.clear(notice)
        return ()


_POLICY_FACTORIES: Mapping[
    str, Callable[[RunConfig, ZoneMap | None], PolicySession]
] = {
    PolicyId.STATIC: StaticPolicy,
    PolicyId.LIVE_QUEUE: AdaptivePolicy,
    PolicyId.ANT_TRAILS: AdaptivePolicy,
    PolicyId.SWARM: AdaptivePolicy,
    PolicyId.SWARM_NO_TRAIL: AdaptivePolicy,
}
AVAILABLE_POLICY_IDS = tuple(_POLICY_FACTORIES)


def create_policy(
    config: RunConfig,
    *,
    zone: ZoneMap | None = None,
    manifest_digest: str | None = None,
) -> PolicySession:
    """Create one session, using the workload digest as the sampling key when supplied."""
    factory = _POLICY_FACTORIES.get(config.policy_id)
    if factory is None:
        raise ValueError(f"Unsupported policy ID: {config.policy_id!r}")
    if factory is AdaptivePolicy:
        return AdaptivePolicy(config, zone, manifest_digest=manifest_digest)
    return factory(config, zone)
