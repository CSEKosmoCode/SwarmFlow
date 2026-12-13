"""Policy-owned virtual FIFO schedules and accepted route projections."""

from collections import defaultdict
from dataclasses import asdict
from heapq import heapify, heapreplace

from swarmflow.domain import (
    DecisionContext,
    DirectedEdge,
    EdgeEstimate,
    EstimateKind,
    EventType,
    ForecastSlot,
    MoveFulfilled,
    PolicyTrace,
    RouteAccepted,
    RouteCleared,
    traversal_time_ms,
)
from swarmflow.policy_defaults import PolicyDefaults


class QueueForecast:
    """Estimate each candidate against a fixed view of observed and expected demand."""

    def __init__(
        self, context: DecisionContext, slots: tuple[ForecastSlot, ...] = ()
    ) -> None:
        if context.snapshot is None:
            raise ValueError("A queue forecast requires a delivered snapshot.")
        self.context = context
        permitted = {edge.edge_id for edge in context.allowed_edges}
        observed_at = context.snapshot.observed_at_ms
        observed = {gate.gate_id: gate for gate in context.snapshot.gates}
        self._schedules: dict[str, list[int]] = {}
        covered: set[str] = set()
        for gate in context.gates:
            state = observed.get(gate.gate_id)
            active = state.active_slots if state else ()
            waiters = state.waiters if state else ()
            if gate.capacity < 1 or len(active) > gate.capacity:
                raise ValueError(
                    f"Invalid observed capacity for gate {gate.gate_id!r}."
                )
            finishes = [max(observed_at, slot.estimated_finish_ms) for slot in active]
            finishes.extend([observed_at] * (gate.capacity - len(active)))
            heapify(finishes)
            covered.update(slot.move_token for slot in active)
            for waiter in waiters:
                # A closure cancels queued moves, while admitted trolleys drain.
                if waiter.edge_id not in permitted:
                    continue
                heapreplace(finishes, finishes[0] + waiter.nominal_traversal_ms)
                covered.add(waiter.move_token)
            self._schedules[gate.gate_id] = finishes

        self._arrivals: dict[str, list[tuple[int, int, str, int]]] = defaultdict(list)
        for slot in slots:
            if (
                slot.picker_id != context.picker_id
                and slot.edge_id in permitted
                and context.t_ms < slot.expires_at_ms
                and slot.move_token not in covered
            ):
                self._arrivals[slot.gate_id].append(
                    (
                        max(slot.eta_ms, context.t_ms),
                        slot.acceptance_seq,
                        slot.move_token,
                        slot.duration_ms,
                    )
                )
        for arrivals in self._arrivals.values():
            arrivals.sort()

    def estimate(self, edge: DirectedEdge, arrival_ms: int) -> EdgeEstimate:
        # Candidate scoring works on a fresh heap, so alternative paths share the same evidence.
        finishes = self._schedules[edge.gate_id].copy()
        used_tokens: list[str] = []
        for eta_ms, _, token, duration_ms in self._arrivals.get(edge.gate_id, ()):
            if eta_ms > arrival_ms:
                break
            heapreplace(finishes, max(eta_ms, finishes[0]) + duration_ms)
            used_tokens.append(token)
        return EdgeEstimate(
            edge_id=edge.edge_id,
            gate_id=edge.gate_id,
            queue_eta_ms=arrival_ms,
            walk_ms=traversal_time_ms(edge.length_mm, self.context.speed_mm_per_s),
            wait_ms=max(arrival_ms, finishes[0]) - arrival_ms,
            commitment_tokens=tuple(used_tokens),
        )


class CommitmentLedger:
    """Keep projected slots for the latest accepted route of each picker in one run."""

    def __init__(self, defaults: PolicyDefaults) -> None:
        self._defaults = defaults
        self._versions: dict[str, int] = {}
        self._slots: dict[str, tuple[ForecastSlot, ...]] = {}

    @property
    def slots(self) -> tuple[ForecastSlot, ...]:
        return tuple(
            slot for picker in sorted(self._slots) for slot in self._slots[picker]
        )

    def accept(self, notice: RouteAccepted) -> tuple[PolicyTrace, ...]:
        context = notice.context
        picker = context.picker_id
        version = notice.route_version
        if version <= self._versions.get(picker, -1):
            return ()
        selected = next(
            (
                candidate
                for candidate in notice.decision.candidates
                if candidate.edge_ids == notice.decision.chosen_edge_ids
                and candidate.estimate_kind == EstimateKind.LIVE_ETA
            ),
            None,
        )
        estimates = selected.edge_estimates if selected is not None else ()
        # A new accepted route supersedes the old suffix even if it has no projections.
        slots = tuple(
            ForecastSlot(
                route_version=version,
                move_token=token,
                picker_id=picker,
                target_id=context.target_id,
                edge_id=edge.edge_id,
                gate_id=edge.gate_id,
                eta_ms=edge.queue_eta_ms,
                duration_ms=edge.walk_ms,
                expires_at_ms=edge.queue_eta_ms + self._defaults.commitment_grace_ms,
                acceptance_seq=notice.acceptance_seq,
            )
            for token, edge in zip(notice.move_tokens, estimates)
            if notice.t_ms - self._defaults.commitment_grace_ms
            < edge.queue_eta_ms
            <= notice.t_ms + self._defaults.commitment_horizon_ms
        )
        previous = self._slots.pop(picker, ())
        self._versions[picker] = version
        if slots:
            self._slots[picker] = slots
        if not previous and not slots:
            return ()
        return (
            PolicyTrace(
                type=EventType.RESERVATION_REPLACE
                if previous
                else EventType.RESERVATION_ADD,
                payload={
                    "picker_id": picker,
                    "decision_id": notice.decision.decision_id,
                    "route_version": version,
                    "move_tokens": tuple(slot.move_token for slot in slots),
                    "removed_move_tokens": tuple(slot.move_token for slot in previous),
                    "slots": tuple(asdict(slot) for slot in slots),
                },
            ),
        )

    def expire(self, t_ms: int) -> tuple[PolicyTrace, ...]:
        traces: list[PolicyTrace] = []
        for picker in sorted(self._slots):
            expired = tuple(
                slot for slot in self._slots[picker] if t_ms >= slot.expires_at_ms
            )
            traces.extend(
                self._remove(picker, expired, "expired", EventType.RESERVATION_EXPIRE)
            )
        return tuple(traces)

    def fulfill(self, notice: MoveFulfilled) -> tuple[PolicyTrace, ...]:
        if self._versions.get(notice.picker_id) != notice.route_version:
            return ()
        completed = tuple(
            slot
            for slot in self._slots.get(notice.picker_id, ())
            if slot.move_token == notice.move_token
        )
        return self._remove(notice.picker_id, completed, "fulfilled")

    def clear(self, notice: RouteCleared) -> tuple[PolicyTrace, ...]:
        if self._versions.get(notice.picker_id) != notice.route_version:
            return ()
        return self._remove(
            notice.picker_id, self._slots.get(notice.picker_id, ()), notice.reason
        )

    def _remove(
        self,
        picker: str,
        slots: tuple[ForecastSlot, ...],
        reason: str,
        event_type: EventType = EventType.RESERVATION_REMOVE,
    ) -> tuple[PolicyTrace, ...]:
        if not slots:
            return ()
        removed = tuple(slot.move_token for slot in slots)
        remaining = tuple(
            slot for slot in self._slots[picker] if slot.move_token not in removed
        )
        if remaining:
            self._slots[picker] = remaining
        else:
            del self._slots[picker]
        return (
            PolicyTrace(
                type=event_type,
                payload={
                    "picker_id": picker,
                    "route_version": slots[0].route_version,
                    "move_tokens": removed,
                    "reason": reason,
                },
            ),
        )
