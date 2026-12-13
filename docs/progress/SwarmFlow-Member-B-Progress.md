<!-- swarmflow-progress member=B schema=1 -->
# SwarmFlow Member B progress tracker

**Role** Routing and ant-inspired mechanism
**Assigned teammate** Add name and GitHub handle
**Integration reviewer** Member A
**Last reviewed** 13 December 2026 · Local verification
**Done** 0/8

Deliver five isolated routing policies, observed queue estimates, versioned soft commitments and trail-weighted candidate search. Give A typed policy responses, C interpretable reasons and D policy IDs and resolved defaults.

**Source of scope** [Four-member implementation plan](../SwarmFlow-Round-2-Four-Member-Implementation-Plan.md), §5. Check [Round 2 implementation architecture](../SwarmFlow-Round-2-Implementation-Architecture.md) and [Technical stack and implementation guide](../SwarmFlow-Technical-Stack-and-Implementation-Guide.md) for interfaces and acceptance behaviour.

**Repository path** `docs/progress/SwarmFlow-Member-B-Progress.md`

## How to update

Start a work session by checking this ledger and the current plan entry for your task. Finish by recording a narrow evidence link, current status, next action and any dependency or handoff. Author only your member file. If an expected dependency changed, record the risk or ask its owner for an update in your own ledger.

Use one working copy. If the file is in your team's project branch, keep updates there. For work using the shared document directly, update that document in place. Initial statuses are **Not assessed** because implementation evidence has yet to be checked.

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
| B01 | Verified | [Policy factory](../../swarmflow/policies.py) and [A01 fork contexts](../../tests/routing/conftest.py) | Review the factory with A and D. | — | [Static routing handoff](#static-routing-handoff) |
| B02 | Verified | [Directed search](../../swarmflow/routing.py) and [static fork checks](../../tests/routing/test_fork_reference.py) | Include the static fork in the release replay check. | — | [Static routing handoff](#static-routing-handoff) |
| B03 | Verified | [Live fork cases](../../tests/routing/test_fork_reference.py) and [FIFO tests](../../tests/routing/test_forecast.py) | Retain the downstream queue and reverse closure cases during release verification. | — | [Routing handoff](../contributions/B-routing.md) |
| B04 | Verified | [Versioned commitments and A03 integration](../../tests/routing/test_forecast.py) | Review accepted intent at peak 101 with C. | — | [Routing handoff](../contributions/B-routing.md) |
| B05 | Verified | [Trail memory and sampling checks](../../tests/routing/test_trails.py) | Review the measured trail updates with D. | — | [Routing handoff](../contributions/B-routing.md) |
| B06 | Verified | [Historical score test](../../tests/routing/test_trails.py) | Verify historical score labels on the hosted build. | C06 hosted preview | [Routing handoff](../contributions/B-routing.md) |
| B07 | Verified | [Five-policy registry](../../swarmflow/policies.py) and [controlled ablation](../../tests/routing/test_trails.py) | Review the 25 changed winners in the [matched search audit](../contributions/Routing-research.md). | — | [Routing handoff](../contributions/B-routing.md) |
| B08 | In progress | [Candidate defaults](../../swarmflow/policy_defaults.py) and [mechanism notes](../contributions/B-routing.md) | Freeze the tested defaults with D and review held-out trace IDs. | D05 freeze and D06 results | [Routing handoff](../contributions/B-routing.md) |

## Owned paths

- `swarmflow/routing.py`
- `swarmflow/forecast.py`
- `swarmflow/trails.py`
- `swarmflow/policies.py`
- `swarmflow/policy_defaults.py`
- `tests/routing/**`
- `docs/contributions/B-routing.md`

## Work and acceptance by task

### B01 · Policy contract and unit contexts

- **Plan target** 3–4 Dec 2026, Sri Lanka team schedule.
- **Depends on** A01.
- **Work** Accept the context and notice types. Add a policy factory and fresh in-memory policy sessions. Build routing-owned test contexts for a free, occupied, closed and disconnected fork.
- **Relevant owned paths** `swarmflow/policies.py`, `tests/routing/**`.
- **Acceptance and handoff** A can inject a policy without importing B’s state. D knows registry IDs and construction arguments.

### B02 · Deterministic static router

- **Plan target** 4–5 Dec 2026, Sri Lanka team schedule.
- **Depends on** B01, A02.
- **Work** Build directed adjacency and Dijkstra with stable edge-ID ties. Support permitted routes, no-path holds and static fallback decisions.
- **Relevant owned paths** `swarmflow/routing.py`, `swarmflow/policies.py`, `tests/routing/**`.
- **Acceptance and handoff** Direct 24 m wins on empty fork, visible closure forces the permitted 36 m bypass, and disconnection returns hold. D receives `static` for the first full CLI check.

#### Static routing handoff

- **A** can inject the returned `PolicySession` and call `decide(context)` and `apply_notice(notice)`. The static policy uses `allowed_edges` for routing and emits no notice traces. The simulator handles service or return when the picker is already at its target.
- **D** can import `AVAILABLE_POLICY_IDS` and `create_policy` from `swarmflow.policies`. Create one session per run with `create_policy(config, zone=zone)` and `RunConfig(policy_id="static", routing_seed=101)`. The public zone lets the policy identify a closure detour. Link `decision:<request_id>` within the run and use A01’s `request_id`, `order_id`, `line_index`, and move-token joins.
- **C** can display the selected `RouteCandidate` as free-flow evidence with per-edge walking time and zero forecast wait. The candidate carries both `edge_id` and `gate_id`. Join to the simulator’s closure event for the affected edge IDs.
- **Verification** `python -m pytest -q tests/routing` passed 21 checks on Python 3.12. The static policy takes the 24 m direct route when clear or occupied, the 36 m bypass when direct is closed, and holds when both routes are closed.

### B03 · Queue forecast and live comparator

- **Plan target** 5–6 Dec 2026, Sri Lanka team schedule.
- **Depends on** B02.
- **Work** Arrival-time virtual FIFO heap and per-edge time breakdown. Implement `live_queue` with the same public observation snapshot. Use observed queues only for this policy.
- **Relevant owned paths** `swarmflow/forecast.py`, `swarmflow/policies.py`, `tests/routing/**`.
- **Acceptance and handoff** Five-second direct wait keeps it faster. Twenty-second wait yields 44 s direct versus 36 s bypass. Trace identifies the contributing queue evidence.

### B04 · Accepted commitments

- **Plan target** 6–7 Dec 2026, Sri Lanka team schedule.
- **Depends on** B03, A01.
- **Work** Implement accepted-slot publication, ETA and expiry, suffix replacement, fulfilment, cancellation and de-duplication against observed tokens. Match by physical gate.
- **Relevant owned paths** `swarmflow/forecast.py`, `swarmflow/policies.py`, `tests/routing/**`.
- **Acceptance and handoff** Same-timestamp accepted intent changes the next forecast. Covered tokens count once, expired slots clear, and rejected proposals never create real or virtual capacity rights.

### B05 · Ant trail memory

- **Plan target** 7 Dec 2026, Sri Lanka team schedule.
- **Depends on** B02, A05 contract.
- **Work** Implement directed edge/target scores, evaporation toward the floor, reward from delivered completed passages and a deterministic 24-attempt sampler. Include stable RNG inputs.
- **Relevant owned paths** `swarmflow/trails.py`, `swarmflow/routing.py`, `swarmflow/policy_defaults.py`, `tests/routing/**`.
- **Acceptance and handoff** Lower reward for a slow observed traversal, observed gates only, no reward for a cancelled or suppressed passage, reproducible candidate sequence.

### B06 · Ant-trails comparator

- **Plan target** 7–8 Dec 2026, Sri Lanka team schedule.
- **Depends on** B05.
- **Work** Implement `ant_trails` with its historical trail score, same topology/age rules and bounded search. Keep it distinguishable in the decision record.
- **Relevant owned paths** `swarmflow/policies.py`, `swarmflow/trails.py`, `tests/routing/**`.
- **Acceptance and handoff** C can show historical score as a score. D can run the comparator on the same exogenous inputs.

### B07 · SwarmFlow and ablation

- **Plan target** 8–9 Dec 2026, Sri Lanka team schedule.
- **Depends on** B03, B04, B05, B06, A06 contract.
- **Work** Implement `swarm` and `swarm_no_trail`. Use the same seeds, budget, graph permissions, arrival-time objective and fallback. In the ablation substitute a constant trail lookup.
- **Relevant owned paths** `swarmflow/routing.py`, `swarmflow/forecast.py`, `swarmflow/policies.py`, `swarmflow/policy_defaults.py`, `tests/routing/**`.
- **Acceptance and handoff** All five IDs run against the same manifest. Saved-context ablation changes sampling weights and can be replayed. Compare candidate generation and show where estimates select the route.

### B08 · Explain and freeze

- **Plan target** 10–13 Dec 2026, Sri Lanka team schedule.
- **Depends on** B07.
- **Work** Freeze policy defaults before D’s held-out batch. Review result outliers using trace IDs. Write `B-routing.md` covering mechanism, nature lens and comparison limits.
- **Relevant owned paths** `docs/contributions/B-routing.md`, `swarmflow/policy_defaults.py`.
- **Acceptance and handoff** D gets the resolved policy values. B can walk through a calculated fork and explain the observed benchmark and ablation on the final build.

## Interview evidence

Show the 24 m versus 36 m fork, a covered intent token and one observed trail update. Explain how the held-out no-trail comparison isolates trail weighting.

Before rehearsal, add the relevant PR or file, acceptance result and trace ID to the corresponding task. Use the final build's actual output when giving numbers or claiming that an exception is handled.

## Update log

| Date | Tasks | Review summary |
|---|---|---|
| 10 December 2026 | B01–B02 | Python 3.12 suite passed 40 tests and skipped two pending CLI tests. Ruff passed. The `fork_demo` CLI command could not start because `swarmflow.cli` is absent. |
| 13 December 2026 | B03–B08 | Registered all five policies and passed 43 routing tests on Python 3.12. A03 verified same-time intent publication before physical requests. The routing handoff records candidate defaults and the workload digest argument. Full-wave acceptance and the release freeze are open. |
| 13 December 2026 | B03–B08 | All five policies completed the same 24 workloads. Reproduced 6,726 matched decisions and retained the 60 s horizon after the [development trial](../contributions/Routing-research.md). |
