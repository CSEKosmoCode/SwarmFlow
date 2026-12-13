<!-- swarmflow-progress member=A schema=1 -->
# SwarmFlow Member A progress tracker

**Role** Simulator and warehouse domain
**Assigned teammate** Member A
**Integration reviewer** Member B
**Last reviewed** 13 December 2026 · Local verification
**Done** 6/8

Deliver the synthetic zone, deterministic event clock, physical gate authority and policy-visible observations. Give B a policy context, D a measured trace and C stable IDs.

**Source of scope** [Four-member implementation plan](../SwarmFlow-Round-2-Four-Member-Implementation-Plan.md), §4. Check [Round 2 implementation architecture](../SwarmFlow-Round-2-Implementation-Architecture.md) and [Technical stack and implementation guide](../SwarmFlow-Technical-Stack-and-Implementation-Guide.md) for interfaces and acceptance behaviour.

**Repository path** `docs/progress/SwarmFlow-Member-A-Progress.md`

## How to update

Start a work session by checking this ledger and the current plan entry for your task. Finish by recording a narrow evidence link, current status, next action and any dependency or handoff. Author only your member file. If an expected dependency changed, record the risk or ask its owner for an update in your own ledger.

Use one working copy. If the file is in your team's project branch, keep updates there. For work using the shared document directly, update that document in place. Use **Done** for evidenced technical handoffs. Individual claim approval and external release checks are recorded separately in the [release ledger](../submission/Release-checks.md).

| Status | When to use |
|---|---|
| Not assessed | No progress evidence has been reviewed |
| Ready | Prerequisites are satisfied and work can begin |
| In progress | There is concrete work, with implementation or checks still ongoing |
| Blocked | A named dependency or problem prevents the next useful step |
| Implemented | The change exists, with verification or delivery outstanding |
| Verified | The task's acceptance checks passed, with any required handoff or delivery still open |
| Done | Acceptance and required handoff or submission are complete and evidenced |

Evidence can be a PR or commit with exact paths, a test command and result, an exported run/report identifier, or an explicitly attributed owner confirmation. A target date is a planning input. Record missing verification as a next action.

## Task ledger

| Task | Status | Evidence | Next action | Blocker | Handoff |
|---|---|---|---|---|---|
| A01 | Verified | [Domain contracts](../../swarmflow/domain.py) and [contract tests](../../tests/simulator/test_domain.py) | Confirm consumer sign-off on the shared fields. | B, C and D confirmation | [A01 handoff](#a01-handoff) |
| A02 | Done | [Fixture loader](../../swarmflow/fixtures.py) and [fixture tests](../../tests/simulator/test_fixtures.py) | — | — | [A02 handoff](#a02-handoff) |
| A03 | Done | [Clock and movement tests](../../tests/simulator/test_simulator.py) and [gate trace](../../tests/simulator/fixtures/a03-gate-trace.jsonl) | — | — | [A03 handoff](#a03-handoff) |
| A04 | Done | [Full wave entry point](../../swarmflow/simulator.py) and [order lifecycle tests](../../tests/simulator/test_wave.py) | — | — | [Simulator handoff](../contributions/A-simulation.md) |
| A05 | Done | [Observation feed](../../swarmflow/observations.py) and [delivery tests](../../tests/simulator/test_wave.py) | — | — | [Development audit](../contributions/A-simulation.md#development-audit) |
| A06 | Done | [Exception tests](../../tests/simulator/test_wave.py) and [closure evidence](../contributions/A-simulation.md#reproduce-the-closure-case) | — | — | [Simulator handoff](../contributions/A-simulation.md) |
| A07 | Done | [Frozen physical checks](../contributions/A-simulation.md#frozen-physical-checks) and [Held-out results](../contributions/D-evaluation.md#held-out-results) | — | — | [Held-out results](../contributions/D-evaluation.md#held-out-results) |
| A08 | Verified | [Frozen physical checks](../contributions/A-simulation.md#frozen-physical-checks) | Approve the model assumptions and rehearse the frozen closure explanation. | Member A review | [Recording cues](../submission/Demo-script.md) |

## Owned paths

- `swarmflow/__init__.py`
- `swarmflow/domain.py`
- `swarmflow/fixtures.py`
- `swarmflow/simulator.py`
- `swarmflow/gates.py`
- `swarmflow/observations.py`
- `fixtures/**`
- `tests/simulator/**`
- `docs/contributions/A-simulation.md`

## Work and acceptance by task

### A01 · Lock the contracts

- **Plan target** 3 Dec 2026, Sri Lanka team schedule.
- **Depends on** Agreed team roles.
- **Work** Add domain dataclasses and protocol, units, event envelope, version fields, route/hold shape, read-only decision context and notice payloads. Publish examples for an acceptance, gate admission and closure.
- **Relevant owned paths** `swarmflow/domain.py`, `tests/simulator/**`.
- **Acceptance and handoff** B can construct a policy test context, D can decode the event and C can bind IDs. A owns this PR and each consumer signs off their field needs.

#### A01 handoff

- **B** can use the [fork context and policy example](../../tests/simulator/test_domain.py) to implement `PolicySession`. `DecisionContext` contains the permitted directed edges, gate specifications and the last delivered snapshot. It uses `line_index=None` on a return to packing. `RouteAccepted` keeps the move tokens in path order.
- **C and D** can decode the [sample JSONL excerpt](../../tests/simulator/fixtures/a01-events.jsonl) and order records by `seq` within a run. At 0 ms, the acceptance and admission share `decision_id=d-001` and move token `m-001`. The admission identifies `j-t` separately from `gate-direct`. At 10,000 ms, closure revision 1 lists both directed edges on that gate. These records are contract examples.
- **Replay** uses integer milliseconds and millimetres. `Event.to_jsonl()` writes UTF-8 with sorted keys and one final newline per record. The direct fork edge `j-t` is 24,000 mm and the bypass is 6,000 + 24,000 + 6,000 mm.

### A02 · Build the fixtures

- **Plan target** 4 Dec 2026, Sri Lanka team schedule.
- **Depends on** A01.
- **Work** Create `warehouse_v1.json`, `scenarios.json` and `fork_demo.json`. Validate graph direction, shared gates, target reachability and referential integrity. Generate immutable seeded workloads.
- **Relevant owned paths** `swarmflow/fixtures.py`, `fixtures/**`, `tests/simulator/**`.
- **Acceptance and handoff** Two generations yield the same map/workload digests. Full wave has 4 pickers, 24 orders and 72 fixed lines. B receives the fork and D receives known fixture IDs.

#### A02 handoff

```python
from swarmflow.fixtures import generate_workload, load_scenario

zone, scenario = load_scenario("fork_demo")
manifest = generate_workload(zone, scenario, seed=101)
```

- **A and B** can use the [four-node fork](../../fixtures/fork_demo.json). The default `clear` case is one picking order from `J` to `T` and back. `j-t` and `t-j` share `gate-direct`. The 36 m bypass can also carry the return. Pass `case_id` to select an occupied, closed, reopening, in-flight, or scripted response case.
- **C** can render the same [warehouse map](../../fixtures/warehouse_v1.json) and fork using their stable node, edge, gate and pick-point IDs. Coordinates and lengths are in millimetres.
- **D** can load `normal`, `peak`, `closure`, `sparse` and `fork_demo` from the [scenario catalog](../../fixtures/scenarios.json). Generate the manifest once per scenario and seed, then reuse it across policies. The manifest records the hotspot IDs, exposes the realised hot-pick proportion and carries the map and manifest digests.
- Hash each record's canonical JSON after removing its own digest field. The map loader also accepts an exported map and verifies its embedded digest.

### A03 · Implement event clock and gates

- **Plan target** 5 Dec 2026, Sri Lanka team schedule.
- **Depends on** A01.
- **Work** Integer-time priority queue, phase ordering, physical FIFO requests, shared opposing directions, gate lifecycle and trace. Test with an injected deterministic test policy.
- **Relevant owned paths** `swarmflow/gates.py`, `swarmflow/simulator.py`, `tests/simulator/**`.
- **Acceptance and handoff** Two opposing requests to one narrow gate never overlap. FIFO and same-time closure/exit rules pass. Send D a minimal trace.

#### A03 handoff

- `EventClock` runs integer timestamps in phase order. Exits and other state transitions free slots before existing queued requests enter. Observations and ID-ordered decisions follow, then new gate requests. An accepted intent reaches the policy immediately during its decision, so a later picker at the same time can use it.
- `MovementSimulation` executes each move through `GateNetwork`. A physical gate shares FIFO and capacity across its directed edges. Closing an edge cancels affected waiters with measured wait. An admitted traversal keeps its scheduled exit.
- The [generated gate excerpt](../../tests/simulator/fixtures/a03-gate-trace.jsonl) captures a close and exit at 24,000 ms. P02 and P03 cancel with 23,000 ms and 22,000 ms of wait. D can join gate events by `move_token` and follow the total order by `seq`. A04 will supply dispatch, service, return and run termination.

### A04 · Finish the order loop

- **Plan target** 5–6 Dec 2026, Sri Lanka team schedule.
- **Depends on** A02, A03.
- **Work** Dispatch, move one edge, service fixed lines, return to packing, release next work and finish or record unresolved state. Wire public decision context without exposing mutable physical objects.
- **Relevant owned paths** `swarmflow/simulator.py`, `tests/simulator/**`.
- **Acceptance and handoff** A real static wave completes via integration with B02 and D03. Order-line sequence, return and metrics source events are visible.

### A05 · Deliver observations

- **Plan target** 6 Dec 2026, Sri Lanka team schedule.
- **Depends on** A03, A04.
- **Work** Snapshot reports, delivery/suppression, observed passage outcomes, token coverage and age. Preserve separate authoritative closures.
- **Relevant owned paths** `swarmflow/observations.py`, `swarmflow/simulator.py`, `tests/simulator/**`.
- **Acceptance and handoff** A dropped update does not leak through a policy notice or trail update. B verifies the 1,499/1,500 ms boundary against the integration fixture.

### A06 · Close operational exceptions

- **Plan target** 7–8 Dec 2026, Sri Lanka team schedule.
- **Depends on** A04, A05, B01.
- **Work** Closure/reopen, capacity recheck, no-path hold, retry on reopen, queued cancellation, in-flight drain, scripted decline/timeout and repeated-junction guard. Invoke B’s lifecycle hooks in the agreed phase.
- **Relevant owned paths** `swarmflow/gates.py`, `swarmflow/simulator.py`, `fixtures/**`, `tests/simulator/**`.
- **Acceptance and handoff** Assert no entry into a closed segment, existing in-flight wave safely exits in simulation, decline adds no commitment or movement, and reopening allows recovery.

### A07 · Audit the integrated full wave

- **Plan target** 9–10 Dec 2026, Sri Lanka team schedule.
- **Depends on** A06, B07, D04.
- **Work** Run all scenarios, verify physical and observation invariants, validate delivered notices with B and input manifest joins with D.
- **Relevant owned paths** `swarmflow/simulator.py`, `fixtures/**`, `tests/simulator/**`.
- **Acceptance and handoff** Same manifest across policies. Event order and matching route/gate tokens verified. Fixture digest frozen for D05.

### A08 · Evidence and interview prep

- **Plan target** 11–13 Dec 2026, Sri Lanka team schedule.
- **Depends on** A07.
- **Work** Write `A-simulation.md`, describe what the synthetic zone abstracts, record one physical proof case and rehearse the gate/closure explanation.
- **Relevant owned paths** `docs/contributions/A-simulation.md`.
- **Acceptance and handoff** D has actual event sequences, file references and supported wording. A can show the frozen commit without switching branches.

## Interview evidence

Walk through shared opposing-direction capacity, closure/exit timing and one blocked or stale case. Use the physical event sequence as proof.

Before rehearsal, add the relevant PR or file, acceptance result and trace ID to the corresponding task. Use the final build's actual output when giving numbers or claiming that an exception is handled.

## Update log

| Date | Tasks | Review summary |
|---|---|---|
| 10 December 2026 | A01 | Contract tests and Ruff passed on Python 3.12. Consumer review remains open. |
| 11 December 2026 | A02 | Verified fixture validation, repeated digests, full workload counts and static fork routing. Consumer review remains open. |
| 11 December 2026 | A03 | Verified phase ordering, FIFO, opposing capacity, closure timing and policy intent visibility. The gate excerpt is ready for consumer review. |
| 13 December 2026 | A04–A08 | Ran full waves through D03, verified observation suppression and closure recovery, and repeated 25 development case-policy combinations with matching event bytes and passing invariants. Captured the seed-101 in-flight event IDs for the team. |
| 13 December 2026 | A05–A07 | Verified shared replay validation, heartbeat suppression, measured waits and passage joins on the integrated development matrix. [Audit record](../contributions/A-simulation.md#development-audit) |
| 13 December 2026 | A01–A08 | Checked all 80 shared workloads and the signed-out local replay. The closure run shows cancellation, a permitted detour and the original occupant exiting. [Release checks](../submission/Release-checks.md) |
