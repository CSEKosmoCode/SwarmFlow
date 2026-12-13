from dataclasses import replace

import pytest

from swarmflow.domain import (
    EstimateKind,
    EventType,
    ObservationSnapshot,
    PassageOutcome,
    PolicyId,
    RunConfig,
    SamplingStats,
    SnapshotDelivered,
    TimeAdvanced,
    traversal_time_ms,
)
from swarmflow.policies import create_policy
from swarmflow.policy_defaults import DEFAULTS
from swarmflow.trails import TrailMemory, sample_routes


def _delivery(passages, t_ms=44_000):
    return SnapshotDelivered(
        snapshot=ObservationSnapshot(
            snapshot_id=f"snap-{t_ms}",
            observed_at_ms=t_ms,
            delivered_at_ms=t_ms,
            gates=(),
        ),
        passages=tuple(
            replace(passage, observed_at_ms=t_ms, delivered_at_ms=t_ms)
            for passage in passages
        ),
    )


def _passage(
    completion_id,
    *,
    edge_id="j-t",
    queue_ms=0,
    walk_ms=24_000,
    gate_id="gate-direct",
    target_id="T",
):
    elapsed = queue_ms + walk_ms
    return PassageOutcome(
        completion_id=completion_id,
        move_token=f"move-{completion_id}",
        edge_id=edge_id,
        gate_id=gate_id,
        target_id=target_id,
        queue_arrival_ms=0,
        entry_ms=queue_ms,
        exit_ms=elapsed,
        observed_at_ms=elapsed,
        delivered_at_ms=elapsed,
    )


def test_delivered_trail_scores_decay_and_deduplicate_by_completion():
    trails = TrailMemory(DEFAULTS)
    queued = _passage("queued", queue_ms=20_000)
    direct = _passage("free", edge_id="t-j", target_id="PACK")
    cancelled = replace(_passage("cancelled"), exit_ms=0)
    delivery = _delivery((queued, direct, direct, cancelled))
    fresh_initial = trails.score("j-t", "T", 44_000)
    fast_update, slow_update = trails.observe(delivery)

    assert fast_update.type is slow_update.type is EventType.TRAIL_UPDATE
    assert fast_update.payload["completion_id"] == "free"
    assert fast_update.payload["reward"] == 1
    assert slow_update.payload["reward"] == pytest.approx(24 / 44)
    assert slow_update.payload["observed_ms"] == 44_000
    assert slow_update.payload["score_before"] == fresh_initial
    assert trails.score("j-t", "PACK", 44_000) == fresh_initial
    assert trails.score("t-j", "T", 44_000) == fresh_initial
    reinforced = slow_update.payload["score_after"]
    assert trails.score("j-t", "T", 104_000) == pytest.approx(
        0.2 + (reinforced - 0.2) / 2
    )
    assert trails.score("j-t", "T", 1_000_000) > 0.2
    assert trails.observe(delivery) == ()
    assert trails.score("j-t", "T", 44_000) == reinforced


def test_ant_attempts_are_bounded_and_identical_keys_reproduce_draws(make_fork_context):
    context = make_fork_context()

    def sample(context, score, *, defaults=DEFAULTS):
        return tuple(
            tuple(edge.edge_id for edge in path)
            for path in sample_routes(
                context,
                workload_key="controlled-fork",
                routing_seed=101,
                defaults=defaults,
                duration=lambda edge, _: traversal_time_ms(
                    edge.length_mm, context.speed_mm_per_s
                ),
                score=score,
            )
        )

    def constant(edge):
        return 1.0

    before = sample(context, constant)
    reversed_context = replace(context, allowed_edges=context.allowed_edges[::-1])
    assert before == sample(reversed_context, constant)
    assert len(before) == 24
    assert set(before) == {("j-t",), ("j-east", "east-north", "north-t")}

    def weighted(edge):
        return 4.0 if edge.edge_id in ("j-east", "east-north", "north-t") else 0.2

    after = sample(context, weighted)
    assert after.count(("j-east", "east-north", "north-t")) > before.count(
        ("j-east", "east-north", "north-t")
    )
    assert sample(reversed_context, weighted) == after
    assert all(
        path == ("j-t",)
        for path in sample(
            context, weighted, defaults=replace(DEFAULTS, ant_max_hops=1)
        )
    )


def test_sampling_counts_attempts_before_path_deduplication(make_fork_context):
    config = RunConfig(policy_id=PolicyId.SWARM, routing_seed=101)
    clear = create_policy(config).decide(make_fork_context())
    assert clear.sampling == SamplingStats(attempted=24, completed=24, added_paths=1)
    limited = create_policy(replace(config, parameters={"ant_max_hops": 1}))
    only_bypass = make_fork_context(closed_routes=("direct",))
    decision = limited.decide(only_bypass)
    assert decision.sampling == SamplingStats(attempted=24, completed=0, added_paths=0)
    assert decision.chosen_edge_ids == ("j-east", "east-north", "north-t")
    assert limited.decide(replace(only_bypass, snapshot=None)).sampling is None


def test_historical_score_and_swarm_eta_are_different_policy_objectives(
    make_fork_context,
):
    context = make_fork_context(t_ms=44_000)
    routes = (
        ("j-east", "gate-bypass-south", 6_000),
        ("east-north", "gate-bypass-middle", 24_000),
        ("north-t", "gate-bypass-north", 6_000),
    )
    outcomes = [
        _passage(f"{edge}-{index}", edge_id=edge, walk_ms=walk, gate_id=gate)
        for edge, gate, walk in routes
        for index in range(4)
    ]
    supported = (PolicyId.ANT_TRAILS, PolicyId.SWARM, PolicyId.SWARM_NO_TRAIL)
    ant, swarm, ablation = [
        create_policy(
            RunConfig(policy_id=policy, routing_seed=101),
            manifest_digest="paired-workload",
        )
        for policy in supported
    ]
    # Advancing through a suppressed interval does not deliver any passage to a policy.
    assert ant.apply_notice(TimeAdvanced(t_ms=44_000)) == ()
    assert ant.decide(context).chosen_edge_ids == ("j-t",)
    assert swarm.decide(context) == ablation.decide(context)

    delivery = _delivery(outcomes)
    assert len(ant.apply_notice(delivery)) == len(outcomes)
    updates = swarm.apply_notice(delivery)
    assert len(updates) == len(outcomes)
    assert all(update.payload["score_after"] <= 4.0 for update in updates)
    assert ablation.apply_notice(delivery) == ()

    decision = ant.decide(context)
    assert decision.chosen_edge_ids == tuple(row[0] for row in routes)
    assert decision.estimate_kind is EstimateKind.HISTORICAL_SCORE
    assert decision.candidates[0].predicted_arrival_ms is None
    assert decision.candidates[0].historical_score == pytest.approx(9_000)
    for policy in (swarm, ablation):
        result = policy.decide(context)
        assert result.chosen_edge_ids == ("j-t",)
        assert result.candidates[0].predicted_arrival_ms == 68_000

    untouched = create_policy(
        RunConfig(policy_id=PolicyId.ANT_TRAILS, routing_seed=101)
    )
    assert untouched.decide(context).chosen_edge_ids == ("j-t",)


def test_swarm_keeps_deterministic_seed_when_no_ant_completes(make_fork_context):
    config = RunConfig(
        policy_id=PolicyId.SWARM, routing_seed=101, parameters={"ant_max_hops": 1}
    )
    policy = create_policy(config)
    decision = policy.decide(make_fork_context(closed_routes=("direct",)))
    assert decision.chosen_edge_ids == ("j-east", "east-north", "north-t")
    assert decision.candidates[0].predicted_arrival_ms == 36_000
    with pytest.raises(ValueError, match="trail_floor <= trail_initial"):
        create_policy(replace(config, parameters={"trail_floor": 2}))
    with pytest.raises(ValueError, match="capped at 24"):
        create_policy(replace(config, parameters={"ant_attempts": 25}))
