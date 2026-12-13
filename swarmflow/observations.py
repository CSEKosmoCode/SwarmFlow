"""Delivery and suppression of the policy-visible gate telemetry."""

from dataclasses import asdict

from swarmflow.domain import (
    JsonValue,
    ObservationSchedule,
    ObservationSnapshot,
    PassageOutcome,
    SnapshotDelivered,
)
from swarmflow.gates import GateNetwork, GateTraversal


def snapshot_payload(snapshot: ObservationSnapshot) -> dict[str, JsonValue]:
    """Preserve every gate in the trace without deep-copying empty queues."""
    return {
        "snapshot_id": snapshot.snapshot_id,
        "observed_at_ms": snapshot.observed_at_ms,
        "delivered_at_ms": snapshot.delivered_at_ms,
        "gates": tuple(
            asdict(gate)
            if gate.active_slots or gate.waiters
            else {"gate_id": gate.gate_id, "active_slots": (), "waiters": ()}
            for gate in snapshot.gates
        ),
    }


class ObservationFeed:
    def __init__(self, schedule: ObservationSchedule) -> None:
        self._schedule = schedule
        self._index = 0
        self._passages: list[GateTraversal] = []
        self.latest: ObservationSnapshot | None = None

    @property
    def snapshot_id(self) -> str:
        return f"snapshot-{self._index}"

    def complete(self, traversal: GateTraversal) -> None:
        if (
            traversal.arrival is not None
            and traversal.arrival.request.target_id is not None
        ):
            self._passages.append(traversal)

    def tick(self, t_ms: int, gates: GateNetwork) -> SnapshotDelivered | None:
        self._index += 1
        passages, self._passages = self._passages, []
        suppress_every = self._schedule.suppress_every_nth
        if suppress_every is not None and self._index % suppress_every == 0:
            return None

        self.latest = ObservationSnapshot(
            snapshot_id=self.snapshot_id,
            observed_at_ms=t_ms,
            delivered_at_ms=t_ms,
            gates=gates.observe(),
        )
        outcomes = []
        for traversal in passages:
            arrival = traversal.arrival
            assert arrival is not None and traversal.entry_ms is not None
            target_id = arrival.request.target_id
            assert target_id is not None
            outcomes.append(
                PassageOutcome(
                    completion_id=f"passage:{traversal.move_token}",
                    move_token=traversal.move_token,
                    edge_id=traversal.edge.edge_id,
                    gate_id=traversal.edge.gate_id,
                    target_id=target_id,
                    queue_arrival_ms=arrival.arrived_at_ms,
                    entry_ms=traversal.entry_ms,
                    exit_ms=traversal.exit_ms,
                    observed_at_ms=traversal.exit_ms,
                    delivered_at_ms=t_ms,
                )
            )
        return SnapshotDelivered(snapshot=self.latest, passages=tuple(outcomes))
