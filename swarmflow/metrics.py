"""Reduce audited, measured events to the Round 2 operational KPIs."""

from dataclasses import dataclass, replace

from swarmflow.domain import RunStatus, WaveTrace, WorkloadManifest, ZoneMap
from swarmflow.invariants import InvariantReport, OrderSummary, audit_trace


@dataclass(frozen=True, slots=True, kw_only=True)
class WaveMetrics:
    status: RunStatus
    assigned_orders: int
    completed_orders: int
    valid_for_comparison: bool
    observed_elapsed_ms: int | None
    termination_reason: str | None = None
    wave_elapsed_ms: int | None = None
    pick_cycle_time_s: float | None = None
    congestion_wait_s: float | None = None
    throughput_orders_per_hour: float | None = None
    walking_distance_m: float | None = None
    mean_hold_s: float | None = None


@dataclass(frozen=True, slots=True)
class WaveEvaluation:
    orders: tuple[OrderSummary, ...]
    metrics: WaveMetrics
    invariants: InvariantReport


def evaluate_wave(
    zone: ZoneMap, manifest: WorkloadManifest, trace: WaveTrace
) -> WaveEvaluation:
    """Compute full-wave KPIs only when all assigned orders return in a valid trace."""
    audit = audit_trace(zone, manifest, trace)
    orders = audit.orders
    completed = tuple(order for order in orders if order.status is RunStatus.COMPLETED)
    first_release = min(
        (order.release_at_ms for order in orders if order.release_at_ms is not None),
        default=None,
    )
    observed_elapsed = None
    if first_release is not None and audit.observed_through_ms is not None:
        observed_elapsed = audit.observed_through_ms - first_release

    wave_elapsed = None
    if (
        trace.status == RunStatus.COMPLETED
        and audit.invariants.passed
        and first_release is not None
        and completed
        and len(completed) == len(orders)
    ):
        last_return = max(
            order.return_at_ms for order in completed if order.return_at_ms is not None
        )
        wave_elapsed = last_return - first_release

    metrics = WaveMetrics(
        status=trace.status,
        assigned_orders=len(orders),
        completed_orders=len(completed),
        valid_for_comparison=False,
        observed_elapsed_ms=observed_elapsed,
        termination_reason=audit.termination_reason,
        wave_elapsed_ms=wave_elapsed,
    )
    if wave_elapsed is not None and wave_elapsed > 0:
        count = len(completed)
        cycle_ms = sum(
            order.cycle_ms for order in completed if order.cycle_ms is not None
        )
        metrics = replace(
            metrics,
            valid_for_comparison=True,
            pick_cycle_time_s=cycle_ms / count / 1_000,
            congestion_wait_s=sum(order.queue_wait_ms for order in completed)
            / count
            / 1_000,
            throughput_orders_per_hour=count * 3_600_000 / wave_elapsed,
            walking_distance_m=sum(order.distance_mm for order in completed)
            / count
            / 1_000,
            mean_hold_s=sum(order.hold_ms for order in completed) / count / 1_000,
        )
    return WaveEvaluation(orders, metrics, audit.invariants)
