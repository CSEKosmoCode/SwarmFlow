# SwarmFlow implementation and acceptance

Start with the static fork. One synthetic order goes through the real simulator and service, returns to packing, and produces a CLI export with a decision and an ordered event trace. Use the plan’s [release gates](SwarmFlow-Round-2-Four-Member-Implementation-Plan.md#release-gates) to review each later slice.

## Implementation workflow

1. **A01 and D01.** Agree the event envelope, stable IDs, units, and decision context. Open small PRs against `main` with the task ID, acceptance case, and command used to verify it.
2. **G1 static run.** Connect A’s fork and order loop, B’s static policy, and D’s service and CLI. Run the seeded fork, verify the physical invariants, and give C the actual export for replay.
3. **G2 adaptive run.** Reuse the same workload for static and live queue routing. Add closure handling, telemetry fallback, commitments, and trail checks as those features land.
4. **G3 reviewer run.** Run the same fixture from the dashboard and CLI. Inspect an actual decision, download the evidence, and compare the canonical event digest.
5. **G4 evaluation.** Freeze the build and configuration. Run the held-out benchmark separately from PR checks, pairing policies on identical manifests.

## Acceptance cases

| Tasks | Setup | Expected result |
| --- | --- | --- |
| B02, B03 | Clear fork at 1,000 mm/s. Direct is 24,000 mm and bypass is 36,000 mm. | Static takes direct. Live queue routing also takes direct when both paths are clear or direct has only 5,000 ms of wait. |
| B03 | Fresh observation with 12,000 ms of direct wait. | Both estimates are 36,000 ms. Keep the active permitted route. If there is none, choose the shorter walk. |
| B03 | Fresh observation with 20,000 ms of direct wait and a clear bypass. | Live queue routing takes the bypass. Its estimated travel time is 36,000 ms versus 44,000 ms for direct. |
| A03 | Capacity-one gate shared by both directions. Admit P01 at 0 ms for a 24,000 ms traversal. Queue P02 in the opposite direction at 1,000 ms and P03 at 2,000 ms. | P02 enters after P01 exits at 24,000 ms. P03 enters after P02 exits. Occupancy never exceeds one. |
| A03, A06 | Repeat the shared-gate setup and close both directions at 24,000 ms, when P01 exits. | Closure applies before queue admission. P01 exits. P02 and P03’s original requests cancel with 23,000 ms and 22,000 ms of logged queue wait. Neither enters the closed gate. |
| A06, B02 | Admit P01 to direct at 0 ms for a 24,000 ms traversal. Close direct at 10,000 ms and request a route from the fork at 11,000 ms. | P01 exits at 24,000 ms. The later decision takes the open bypass. No later trolley enters direct while it is closed. |
| A06, B02 | Close both fork paths before a picker requests a route. Reopen direct at 30,000 ms. | The picker holds with `NO_PERMITTED_PATH`. Reopening retries the held picker once for the new topology revision. |
| A05, B03 | Give the policy a snapshot aged 1,499 ms, then one aged 1,500 ms. Suppress the next observation, then deliver fresh data. | The first snapshot is fresh. The second triggers static fallback. Suppressed data stays hidden and fresh data restores queue-aware decisions. |
| D03 | Run `fork_demo` with seed 101 and policy `static`. | The export shows a completed order and at least one recommendation with a route. Event sequence numbers are strictly increasing and event times never decrease. |
| D04, C04, C05 | Repeat the same static run. Replay its exported inputs and run the equivalent case from the dashboard. | The same manifest, resolved configuration, build, and runtime produce the same `events.jsonl` SHA-256. The dashboard can download the evidence for the run it displays. |

The [fork vectors](../tests/routing/fixtures/fork_cases.json) encode the [architecture’s worked examples](SwarmFlow-Round-2-Implementation-Architecture.md#when-a-permitted-detour-pays). The current reference checks verify those inputs and expected ETAs. B02 and B03 can use the same vectors against the real policies as their interfaces land.

The [full-wave CLI acceptance tests](../tests/evaluation/test_fork_cli.py) activate when A04 supplies `swarmflow.simulator.simulate_wave`. They check a completed order, a route recommendation, a passing invariant report and the event digest across two fresh runs and one replay. The [service and evidence tests](../tests/evaluation/test_cli_service.py) run in CI with the hand-checked trace and cover shared workloads, policy isolation, failed evidence and ZIP parity. Add the simulator and browser cases to their respective owner test directories as the entry points land.
