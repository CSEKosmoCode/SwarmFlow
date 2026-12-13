# Simulator audit and demonstration

SwarmFlow uses an immutable synthetic workload and a deterministic clock. Every policy sees the same assigned picker, released orders, fixed pick lines and service times for a given manifest. Each lane uses directed edges and a physical gate with shared capacity. The engine executes one edge at a time, measures queue wait and distance from movement events, and completes an order when the picker returns to packing.

## Reproduce the closure case

```bash
python -m swarmflow.cli run --scenario fork_demo --case in_flight --seed 101 \
  --policy static --out runs/a06-in-flight-101
```

The development run `wave-fe64cda2b55b93def6ce` completed one order with zero invariant issues. Its canonical event SHA-256 is `372e4d382e5b537fe808da6d866dc27ba714e087069ed900b86b2f1a5a05f8cf`.

| Event | Time | What happened |
| --- | ---: | --- |
| #18 `CLOSURE` | 10 s | Both directions of the direct aisle closed. |
| #19 `GATE_CANCEL` | 10 s | P01's queued request ended with 10 s of measured wait. The next decision could use the bypass. |
| #46 `GATE_EXIT` | 24 s | The scripted trolley already occupying the gate completed its simulated movement. |
| #53 `REOPEN` | 30 s | The direct aisle was available for later decisions. |
| #115 `ORDER_RETURN` | 74 s | The picker had completed its assigned line and returned to packing. |

The deployed workplace would need its own closure and evacuation procedures. The simulation assumes an already admitted trolley can finish its movement.

## Development audit

Seed 101 was run twice with every registered policy in each of Normal, Peak, Closure, Sparse and the default Routing fork. All 25 case-policy combinations completed with passing physical invariants and matching event bytes on repeat. Each policy set used one shared manifest, and delivered passages joined to their real gate exits. The live queue policy also used the bypass with a snapshot aged 1,499 ms and switched to static guidance at 1,500 ms in a controlled fork.

| Scenario | Workload SHA-256 |
| --- | --- |
| Normal | `01f6098b38e4b322b4d3fb2997e5c0c893b2dc9102f042046dd33e177dcd4a2d` |
| Peak | `fed5f5a47e2bf2e344e3b8ede1a48ddcefd8eb13006200a3a21b43ca48849122` |
| Closure | `3f3d9bf4710f1f642ce12d59690f4a3b136467204f81dd3c7ddeb0fe2bf1153f` |
| Sparse | `bce0e477ee2d44e1a740e1620070979c413151489b8b20510fe1dcacc7a36f08` |
| Routing fork | `707ad729a7d702397841c4808bd4e9f1846a81c3d7b4845f5ff8cb45bda2b6d6` |

The [service](../../swarmflow/service.py) now forwards the workload digest to the policy factory. The [trace audit](../../swarmflow/invariants.py) checks logged queue waits against request times, joins delivered passages to gate exits in that heartbeat interval and rejects repeated completion IDs and unsupported trail updates. Suppression discards the interval. The [negative tests](../../tests/evaluation/test_search_audit.py) deliberately corrupt these joins.

The simulator and replay loader use the same workload checks. An invalid observation interval fails before scheduling a heartbeat, even if the manifest digest matches. The engine reuses immutable idle-gate observations and the exporter encodes each event once. On one local five-policy peak comparison with seed 101, wall time was 15.43 s before these optimizations and 11.00 s afterward with identical event bytes. A subsequent run including the new sampling fields took 9.95 s. These single observations include exports and depend on machine load.

## Frozen physical checks

The [measured build](../submission/Release-checks.md) reproduced the seed 101 closure trace above. Event 22 follows cancellation and chooses a permitted detour while the original occupant is still crossing. In the full peak-like closure workload the timing is different. In SwarmFlow seed 1001, run `wave-a995c649f5c643c4efa6`, events 417 and 742 block and restore the A2–A3 link at 90 s and 150 s. Use the scripted fork to demonstrate queue cancellation.

Sparse seed 1001, run `wave-06510079060156d68baf`, shows why delivery time matters. Event 280 records a 1,559 ms old reading at 61.559 s and event 281 recommends the permitted static path for `decision:P04:d6`. A missing update cannot reveal an unobserved traversal. Across 20 sparse waves SwarmFlow took 1,361 stale fallbacks. The [coverage table](../submission/heldout_v1/coverage.csv) counts every policy, including the historical and constant-trail variants.
