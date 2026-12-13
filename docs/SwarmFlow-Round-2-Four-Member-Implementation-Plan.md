# SwarmFlow Round 2 four-member implementation plan

**CyberPirates · NEXUS 2026 Ideathon · 3–14 December 2026**

The team’s first deliverable is a working SwarmFlow prototype. A reviewer selects a synthetic workload, runs the routing policies, inspects a trolley decision and downloads the exact evidence. The team then uses that build to run the benchmark, write the report and record the demo.

This plan assigns one primary editor to each tracked path. Member labels A–D match the existing architecture and technical guide. Replace the labels with your names and GitHub handles when you start. The dates and checkpoints below are proposed team targets in Sri Lanka time. The official brief lists **14 December 2026 at 11:59 p.m.** as the submission deadline. Confirm the portal’s displayed deadline. Aim to submit by **8:00 p.m. Sri Lanka time on 14 December**.

**Build references.** Use the [implementation architecture](SwarmFlow-Round-2-Implementation-Architecture.md) for algorithm and simulation semantics and the [technical stack guide](SwarmFlow-Technical-Stack-and-Implementation-Guide.md) for dependency setup and hosting. Use this document for task ownership, interfaces, sequencing, acceptance and presentation.

## Contents

1. [First session and working prototype](#1-first-session-and-working-prototype)
2. [File ownership and Git workflow](#2-file-ownership-and-git-workflow)
3. [Interfaces and parallel development](#3-interfaces-and-parallel-development)
4. [Member A — simulator and warehouse domain](#4-member-a--simulator-and-warehouse-domain)
5. [Member B — routing and ant-inspired mechanism](#5-member-b--routing-and-ant-inspired-mechanism)
6. [Member C — reviewer experience and hosting](#6-member-c--reviewer-experience-and-hosting)
7. [Member D — evaluation and release](#7-member-d--evaluation-and-release)
8. [Daily integration and gates](#8-daily-integration-and-gates)
9. [Benchmark, report and submission](#9-benchmark-report-and-submission)
10. [Interview and live demo ownership](#10-interview-and-live-demo-ownership)
11. [After Round 2](#11-after-round-2)
12. [References](#12-references)

## 1. First session and working prototype

### Four accountable owners

| Member | Technical ownership | Delivers to the rest of the team | Leads in interviews |
|---|---|---|---|
| **A** | Map, workloads, event clock, physical gates, observation adapter, closures, domain contracts | Immutable map and workload, simulator with injected policy interface, measured physical events | Warehouse problem, event order, shared capacity and safety boundary |
| **B** | Static and live routing, ETA forecast, soft commitments, ant trails, five policies | Policy factory, decisions with candidate evidence, forecast and trail events | Algorithm, fair comparators, nature mechanism and ablation |
| **C** | Streamlit and Plotly, replay, decision inspector, downloads and hosted access | A browser workflow backed by the real engine and a verified release URL | Reviewer workflow, architecture choices, UI state and accessibility |
| **D** | Project bootstrap, service and CLI integration, metrics and invariants, batch experiment, report and release | Reproducible commands, evidence archives, verified results and final submission package | Experiment design, results, feasibility, limitations and reproducibility |

### First 90 minutes

| Time | What happens | End condition |
|---|---|---|
| 0–15 min | Assign A–D, record GitHub handles, choose the repository and nominate D as release coordinator. Choose one team integration time. | The board shows four named owners and one reviewer per initial PR |
| 15–35 min | A and B walk through the junction contract, timing phases and one accepted commitment. D writes down result and evidence needs. C lists the fields the map and inspector need | A owns the schema decision and posts the agreed shape with sample IDs, units and optional fields |
| 35–55 min | D creates the small repository scaffold and starts dependency locking. A starts the fork and six-aisle fixture. B writes graph and policy tests against agreed types. C creates the UI shell and a test-only trace projection | Four independent branches exist. Each first PR has an explicit file list |
| 55–90 min | A posts the initial types and fork fixture, D wires the bootstrap check, B runs the controlled direct/bypass calculations, and C renders a labelled preview | A direct 24 m candidate and 36 m bypass are inspectable in the agreed shape. The first end-to-end gate is still the real simulation |

Open work by the task IDs in §§4–7. Copy the acceptance column into each issue. If a task spans two owners, each opens a PR for their paths and links the other issue. The earliest branch slice should be small enough to review after one work session.

### What ships first

1. **Static slice.** A valid fixture, fixed order, real gate events, one completed order and a CLI export through the application service.
2. **Adaptive slice.** A real live-queue comparison on the same workload, then accepted intent and trail-based candidate search using the settled contract.
3. **Reviewer slice.** A hosted run with a map and trace, working closure or sparse-data handling, exact ZIP output, and a linked results page or panel.
4. **Evaluation and submission.** Run the held-out suite on the frozen build, audit the results, then package the PDF, prototype link and recorded video.

Round 2 uses the one-zone Python 3.12 engine, Streamlit/Plotly, in-process API, CLI and file evidence defined in the technical stack. Pilot integration work belongs after the competition prototype and evidence gates.

## 2. File ownership and Git workflow

### Exact path assignments

The table is the editing authority. Reviewers leave suggestions or send a patch to the primary editor. Test locations are split by team member to keep changes local.

| Owner | Directory or exact files | Assigned responsibility |
|---|---|---|
| **A** | `swarmflow/__init__.py`, `swarmflow/domain.py` | Core contracts, units, stable identifiers, version fields and canonical encoder primitive. Keep package init lightweight |
| **A** | `swarmflow/fixtures.py`, `fixtures/**` | Validated maps, synthetic workload generator, normal/peak/closure/sparse configs and scripted operational fixtures |
| **A** | `swarmflow/simulator.py`, `swarmflow/gates.py`, `swarmflow/observations.py` | Physical event phases, order lifecycle, gate authority, telemetry delivery and accept/decline orchestration |
| **A** | `tests/simulator/**`, `docs/contributions/A-simulation.md` | Physical tests and the warehouse/model/engine report contribution |
| **B** | `swarmflow/routing.py`, `swarmflow/forecast.py`, `swarmflow/trails.py`, `swarmflow/policies.py`, `swarmflow/policy_defaults.py` | Graph search, queue estimates, commitment ledger, trail memory, policy factory, policy defaults and decision reasons |
| **B** | `tests/routing/**`, `docs/contributions/B-routing.md` | Path, forecast, commitment and trail tests, plus nature-lens contribution |
| **C** | `app.py`, `swarmflow/replay.py`, `swarmflow/ui/**`, `.streamlit/config.toml` if needed | Streamlit controller, raw-event-to-screen projection, Plotly views and deployment presentation settings |
| **C** | `tests/ui/**`, `docs/contributions/C-prototype.md` | Preview test data, reviewer checks, deployment instructions and recorded UI walkthrough inputs |
| **D** | `swarmflow/service.py`, `swarmflow/cli.py`, `swarmflow/metrics.py`, `swarmflow/invariants.py`, `swarmflow/evidence.py` | Application composition, command entry points, measures, validations and on-disk/in-memory export |
| **D** | `benchmarks/**`, `tests/evaluation/**` | Seed suites, batch runner fixtures, end-to-end reproducibility and export checks |
| **D** | `pyproject.toml`, `requirements.in`, `requirements.txt`, `requirements-dev.in`, `requirements-dev.txt`, `.gitignore`, `.github/**`, `README.md` | Project tooling, dependency locks, ownership, CI and release instructions |
| **D** | `docs/contributions/D-evaluation.md`, `docs/submission/**` | Evaluation and disclosure inputs, assembled report, script, release manifest and submission checklist |

The small additional modules `service.py`, `evidence.py`, `invariants.py` and `policy_defaults.py` give the existing application interfaces explicit owners. Path ownership applies to generated fixtures and CI configuration as well as Python files. Keep large generated runs in ignored `runs/` directories or the agreed release evidence location. Use local fixtures inside each owner’s test directory. If a shared test fixture becomes necessary, give it one owner before adding it.

### Hot-file decisions

| Shared need | How it is handled |
|---|---|
| Schema, new event or fixture field | Give A the field name, type, units, nullable behaviour, example and consumer. A edits `domain.py` or `fixtures/`, then the consumer updates their files |
| Route algorithm parameter | B edits `policy_defaults.py`. D selects named config and snapshots the resolved values in the export. A defines the typed config shape |
| Dashboard download or new CSV column | C specifies what the view needs. D edits the evidence codec and tests, then C updates the UI |
| Additional dependency | Request the package and reason in D’s tooling issue. D changes the appropriate input file and both affected locks within one PR |
| Metrics definition | D drafts the formula and edge cases with A. A supplies missing event data if needed. D implements the reducer, C renders its output |
| Report or README wording | Each member writes in their own contribution file. D assembles the report and README. C verifies the actual deployment instructions |
| Preview data for a blocked boundary | C or B puts declared test-only data in their own test folder. D supplies the first actual exported static run. The hosted demo uses the real run path |

### Branch and merge procedure

1. D creates a shared default branch, typically `main`, and the first ownership/tooling PR. Use topic branches such as `feat/a03-fifo-gates`, `feat/b03-live-estimate`, `feat/c02-replay-map`, `feat/d03-service-cli`.
2. Start from current `main`. Put the issue ID, owned paths, dependency PR and test command in the PR description. Split a large task into smaller PRs at meaningful interfaces.
3. Before opening a PR, run the relevant focused tests plus `git diff --name-only origin/main...HEAD`. If an out-of-area path appears, give the owner a focused change request. Keep interface PRs small and merge them before their implementation followers.
4. Use one independent review and the currently active CI checks. Suggested routing is **A ↔ B** for engine boundaries and **C ↔ D** for interfaces, evidence and release, with additional consumer review only when their contract changes.
5. Merge one interface change first. The upstream owner merges its code, then consumers update their branches. Merge or rebase latest `main` into your own topic branch using the team’s usual Git practice. Resolve code in your owned area. Have the relevant owner resolve their area if overlapping edits are unavoidable.
6. D controls the release candidate tag and protected release pointer. C controls deployment settings and records the revision they deployed. Keep report numbers, evidence and the filmed demo trace tied to that revision.

A `.github/CODEOWNERS` file can route reviews if the repository supports it. Set it on the PR base branch, use actual write-enabled handles and give each listed path one primary owner. With only one named owner per path, use an independent reviewer for an owner’s own PR. GitHub disallows approving one’s own PR, so avoid a setting that would require that author alone to provide approval. If repository settings are unavailable, use the same ownership checks in the board and PR review. [G1–G3]

Suggested `CODEOWNERS` for D to instantiate after assigning real accounts. Later matching patterns override earlier ones. Replace every `@github-member-*` placeholder before committing.

```text
*                         @github-member-d
/.github/                 @github-member-d
/swarmflow/__init__.py    @github-member-a
/swarmflow/domain.py      @github-member-a
/swarmflow/fixtures.py    @github-member-a
/swarmflow/simulator.py   @github-member-a
/swarmflow/gates.py       @github-member-a
/swarmflow/observations.py @github-member-a
/fixtures/                @github-member-a
/tests/simulator/         @github-member-a
/docs/contributions/A-simulation.md @github-member-a
/swarmflow/routing.py     @github-member-b
/swarmflow/forecast.py    @github-member-b
/swarmflow/trails.py      @github-member-b
/swarmflow/policies.py    @github-member-b
/swarmflow/policy_defaults.py @github-member-b
/tests/routing/           @github-member-b
/docs/contributions/B-routing.md @github-member-b
/app.py                   @github-member-c
/swarmflow/replay.py      @github-member-c
/swarmflow/ui/            @github-member-c
/.streamlit/config.toml   @github-member-c
/tests/ui/                @github-member-c
/docs/contributions/C-prototype.md @github-member-c
```

### Short exception for a shared edit

If an owner is unavailable or a dependency is blocking the daily integration, post the file, task and smallest required patch in the issue. The owner can apply it or assign a single temporary editor for that PR. Pause edits to that file while the replacement branch is open, then record the hand-back. For a defect spanning several domains, open linked owner-specific fixes. Recheck the boundary together after all dependent changes land.

## 3. Interfaces and parallel development

### Package dependency direction

```mermaid
flowchart TB
    C["C · Streamlit"] --> D["D · Application service"]
    H["D · CLI and batch"] --> D
    D --> A["A · Simulator"]
    D --> B["B · Policy factory"]
    A --> T["A · Domain contracts"]
    B --> T
    D --> E["D · Metrics and evidence"]
    E --> T
    C --> E
```

The diagram shows import direction. D composes the engine and B’s policy. During a run A invokes a policy through the shared interface. A can test the simulator with an injected test policy before B’s code ships. B can test against small public decision contexts before A’s real clock is complete. C never needs to import the mutable gate state.

### Integration contracts to agree in A01

| Boundary | Owner and consumer | What crosses | Implementation detail |
|---|---|---|---|
| Fixture → simulator and service | A → B, C, D | `ZoneMap`, `WorkloadManifest`, seed, scenario IDs and digests | Freeze the exogenous order, service, release and disruption inputs. Keep policy RNG separate |
| Simulator → policy | A → B | One read-only `DecisionContext` and explicitly permitted lifecycle notices | Pass time, known open graph/closure revision, picker’s junction and target, public snapshot and current route context. The underlying gate objects and future manifest are private |
| Policy → simulator | B → A | `Decision` and optionally typed trace details | Return a legal route or hold, with stable IDs and reason codes. A chooses which first-edge request to stage after acceptance and validates the real gate |
| Simulator → service | A → D | A typed run trace, called `WaveTrace` in this plan, with terminal status and canonical events | A owns the ordered evidence of physical events and policy observations. D derives validity and metrics from the trace |
| Service → dashboard and CLI | D → C, team | `RunResult`, `PairedResult`, evidence writers and useful validation errors | Same public service calls from UI and CLI. D owns result assembly and metadata. C uses the result as read-only data |
| Evidence → report | D → A, B, C and judges | Map/manifest/config, checks, CSV metrics, events, decisions, runtime and digests | Archive files carry enough data to reproduce the run. One encoder serves ZIP and CLI export |

The integrated [policy factory](../swarmflow/policies.py) and [service](../swarmflow/service.py) use these interfaces. The service passes the zone and workload digest for each run.

```python
class PolicySession(Protocol):
    def decide(self, context: DecisionContext) -> Decision: ...
    def apply_notice(self, notice: PolicyNotice) -> tuple[PolicyTrace, ...]: ...


# A owns the simulation entry point.
def simulate_wave(
    zone: ZoneMap, manifest: WorkloadManifest, config: RunConfig, policy: PolicySession
) -> WaveTrace: ...


# B constructs fresh policy memory for this run.
def create_policy(
    config: RunConfig,
    *,
    zone: ZoneMap | None = None,
    manifest_digest: str | None = None,
) -> PolicySession: ...


# D exposes the established application API to Streamlit and CLI.
def run_wave(
    zone: ZoneMap, manifest: WorkloadManifest, config: RunConfig
) -> RunResult: ...
def compare_wave(
    zone: ZoneMap, manifest: WorkloadManifest, configs: tuple[RunConfig, ...]
) -> PairedResult: ...
```

### Ownership of commitments, observations and replay

- **A owns when state advances.** A applies closures, validates gate entry and stamps the ordered event log. A sends a policy notice for expiry, delivered observations, acceptance, invalidation, fulfilled moves or target arrival in the prescribed phases. Keep the current route suffix and picker transitions in the physical run state.
- **B owns how memory changes.** B’s policy session owns the trail store and soft commitment ledger. Accept creates projections from the returned decision, a refresh replaces old suffix projections, and a completion acknowledgement consumes the relevant move token. The token identifying the executed first move is carried through the acceptance/gate/observation chain using the agreed contract. B’s hooks return trace details. A stamps the final sequence and time.
- **D owns how events become outputs.** D’s service instantiates a fresh policy for each run and calls A’s simulator. The metrics and invariant passes are downstream. D packages canonical JSONL and summary CSV. C calls D’s ZIP builder using the same output codec as the CLI.
- **C owns how events become visuals.** C’s `replay.py` builds frame projections from the canonical trace and asks for the selected decision. Map positions, slider movement and UI callbacks are display state. A new manual response in a scripted run is an input to the simulator.

| Notice or call | A sends it when | B’s required action |
|---|---|---|
| Time advances | Control phase at the current simulation time | Expire elapsed forecast slots once. Evaporation can be calculated lazily in simulated time |
| Snapshot delivered | Observation phase, before junction decisions | Consume reported outcomes once and make permitted trail changes visible. A suppressed interval supplies no outcomes |
| Decision request | Junction phase, by stable picker ID | Read the public context and return the decision plus candidate evidence |
| Decision accepted | Immediately in junction phase | Publish eligible projections before the next picker is processed. The engine then stages the first directed move |
| Move fulfilled or route cleared | Junction acknowledgement or cancellation, target or control transition | Remove the fulfilled slot or invalid plan. Keep identity and removal reasons auditable |

### First handoff examples

| Producer | Early artefact | Consumer can validate | Replaced or confirmed by |
|---|---|---|---|
| A | Map with stable edge and gate IDs for the fork plus a map schema | B can check 24 m direct and 36 m bypass. C can draw the topology once IDs settle | Validated `fork_demo` fixture and static replay |
| A | Typed contract and one small documented timeline | B can test equal-time intent scheduling. D can draft metric/event assertions | Simulator acceptance tests with actual trace |
| B | Scripted decision with candidate walks/waits, reason code and one accepted intent | A can bind the request and token. C can render the candidate table | Real comparator output on the fork |
| D | Canonical static-run ZIP and one `RunResult` sample | C can exercise the map, inspector and download without guessing keys | Current CI smoke-run artefact |
| C | Browser verification checklist and one screenshot or screen recording from the real service | Everyone can reproduce and explain the observed route | Signed-out live test of the candidate release |

### Core contract checklist

- Timestamps and travel durations use integer milliseconds. Distances use integer millimetres. Trail values are policy scores. Physical gate IDs and directed edge IDs have distinct fields.
- `seq` is a total event order, including within one timestamp. Exported snapshots and decisions have stable IDs. Candidate reports name their estimate type, including free-flow, live estimate or historical trail score.
- Acceptance can change projections during the decision phase. Admission remains a separate later gate action. Closure controls and snapshot visibility use distinct channels.
- `RunResult` gives each tested policy a terminal status and scoped trace. A comparison shares the identical workload digest, preserves per-policy state isolation and includes raw outcomes even when a run fails.
- Use backwards-compatible additive fields with defined defaults while v1 integrations are underway. If meanings, units or required fields change, A and D coordinate a schema version decision and notify all consumers before the dependent merges.

**Handoff message format.** In the issue, post the PR/SHA, interface or artifact, command to reproduce it, expected result, any compatibility detail, and the named consumer. Mark a handoff accepted only after the consumer runs the named check.

## 4. Member A — simulator and warehouse domain

**Mission.** Deliver a deterministic manual picking environment where every policy obeys the same orders, directions, closures and capacity. B can trust the public inputs and D can measure the physical consequences from the trace.

| Task | Target | Depends on | Implement | Acceptance and handoff |
|---|---|---|---|---|
| **A01 · Lock the contracts** | 3 Dec | Agreed team roles | Add domain dataclasses and protocol, units, event envelope, version fields, route/hold shape, read-only decision context and notice payloads. Publish examples for an acceptance, gate admission and closure | B can construct a policy test context, D can decode the event and C can bind IDs. A owns this PR and each consumer signs off their field needs |
| **A02 · Build the fixtures** | 4 Dec | A01 | Create `warehouse_v1.json`, `scenarios.json` and `fork_demo.json`. Validate graph direction, shared gates, target reachability and referential integrity. Generate immutable seeded workloads | Two generations yield the same map/workload digests. Full wave has 4 pickers, 24 orders and 72 fixed lines. B receives the fork and D receives known fixture IDs |
| **A03 · Implement event clock and gates** | 5 Dec | A01 | Integer-time priority queue, phase ordering, physical FIFO requests, shared opposing directions, gate lifecycle and trace. Test with an injected deterministic test policy | Two opposing requests to one narrow gate never overlap. FIFO and same-time closure/exit rules pass. Send D a minimal trace |
| **A04 · Finish the order loop** | 5–6 Dec | A02, A03 | Dispatch, move one edge, service fixed lines, return to packing, release next work and finish or record unresolved state. Wire public decision context without exposing mutable physical objects | A real static wave completes via integration with B02 and D03. Order-line sequence, return and metrics source events are visible |
| **A05 · Deliver observations** | 6 Dec | A03, A04 | Snapshot reports, delivery/suppression, observed passage outcomes, token coverage and age. Preserve separate authoritative closures | A dropped update does not leak through a policy notice or trail update. B verifies the 1,499/1,500 ms boundary against the integration fixture |
| **A06 · Close operational exceptions** | 7–8 Dec | A04, A05, B01 | Closure/reopen, capacity recheck, no-path hold, retry on reopen, queued cancellation, in-flight drain, scripted decline/timeout and repeated-junction guard. Invoke B’s lifecycle hooks in the agreed phase | Assert no entry into a closed segment, existing in-flight wave safely exits in simulation, decline adds no commitment or movement, and reopening allows recovery |
| **A07 · Audit the integrated full wave** | 9–10 Dec | A06, B07, D04 | Run all scenarios, verify physical and observation invariants, validate delivered notices with B and input manifest joins with D | Same manifest across policies. Event order and matching route/gate tokens verified. Fixture digest frozen for D05 |
| **A08 · Evidence and interview prep** | 11–13 Dec | A07 | Write `A-simulation.md`, describe what the synthetic zone abstracts, record one physical proof case and rehearse the gate/closure explanation | D has actual event sequences, file references and supported wording. A can show the frozen commit without switching branches |

### A’s implementation order and tests

1. Draw the static zone topology in fixtures first. Represent narrow aisles with one shared physical gate and two directed edges where travel is permitted. Include the one-way example from the architecture and the two walk lengths in the fork.
2. Implement the gate reducer in isolation. Assert every request terminates as admission or cancellation and every admission ends with one exit. Model the occupied closed segment draining, while blocking new admissions.
3. Implement the clock using the agreed ordering of control, state transitions, observation, decisions and new gate requests. During the decision phase, an earlier accepted intent must be visible to the next picker before physical requests are processed. Test one equal-timestamp timeline explicitly.
4. Implement the picker lifecycle and workload generation. Keep each manifest’s assignments, line order and service times fixed. Incomplete or blocked orders retain a reason.
5. Expose queue and passage signals through the observation adapter. Use the same sparse-drop schedule for comparators. Connect route notices and trace fragments to the adapter boundary.
6. Make final scenario checks pass before changing geometry, scenarios or generators. If a change is essential, notify D and include the updated map/manifest digest on the PR.

**A’s showable proof.** Open `gates.py` for shared capacity, `simulator.py` for phase order, and a trace with opposing gate requests. Point to the first admission, second waiting request, exit, and later admission. For a closure proof, choose a recorded trace where an in-flight trolley drains and new entry is blocked.

## 5. Member B — routing and ant-inspired mechanism

**Mission.** Deliver the five comparable policies behind one interface. Each new component must show up in a decision trace and have a focused test that distinguishes its effect.

| Task | Target | Depends on | Implement | Acceptance and handoff |
|---|---|---|---|---|
| **B01 · Policy contract and unit contexts** | 3–4 Dec | A01 | Accept the context and notice types. Add a policy factory and fresh in-memory policy sessions. Build routing-owned test contexts for a free, occupied, closed and disconnected fork | A can inject a policy without importing B’s state. D knows registry IDs and construction arguments |
| **B02 · Deterministic static router** | 4–5 Dec | B01, A02 | Build directed adjacency and Dijkstra with stable edge-ID ties. Support permitted routes, no-path holds and static fallback decisions | Direct 24 m wins on empty fork, visible closure forces the permitted 36 m bypass, and disconnection returns hold. D receives `static` for the first full CLI check |
| **B03 · Queue forecast and live comparator** | 5–6 Dec | B02 | Arrival-time virtual FIFO heap and per-edge time breakdown. Implement `live_queue` with the same public observation snapshot. Use observed queues only for this policy | Five-second direct wait keeps it faster. Twenty-second wait yields 44 s direct versus 36 s bypass. Trace identifies the contributing queue evidence |
| **B04 · Accepted commitments** | 6–7 Dec | B03, A01 | Implement accepted-slot publication, ETA and expiry, suffix replacement, fulfilment, cancellation and de-duplication against observed tokens. Match by physical gate | Same-timestamp accepted intent changes the next forecast. Covered tokens count once, expired slots clear, and rejected proposals never create real or virtual capacity rights |
| **B05 · Ant trail memory** | 7 Dec | B02, A05 contract | Implement directed edge/target scores, evaporation toward the floor, reward from delivered completed passages and a deterministic 24-attempt sampler. Include stable RNG inputs | Lower reward for a slow observed traversal, observed gates only, no reward for a cancelled or suppressed passage, reproducible candidate sequence |
| **B06 · Ant-trails comparator** | 7–8 Dec | B05 | Implement `ant_trails` with its historical trail score, same topology/age rules and bounded search. Keep it distinguishable in the decision record | C can show historical score as a score. D can run the comparator on the same exogenous inputs |
| **B07 · SwarmFlow and ablation** | 8–9 Dec | B03, B04, B05, B06, A06 contract | Implement `swarm` and `swarm_no_trail`. Use the same seeds, budget, graph permissions, arrival-time objective and fallback. In the ablation substitute a constant trail lookup | All five IDs run against the same manifest. Saved-context ablation changes sampling weights and can be replayed. Compare candidate generation and show where estimates select the route |
| **B08 · Explain and freeze** | 10–13 Dec | B07 | Freeze policy defaults before D’s held-out batch. Review result outliers using trace IDs. Write `B-routing.md` covering mechanism, nature lens and comparison limits | D gets the resolved policy values. B can walk through a calculated fork and explain the observed benchmark and ablation on the final build |

### B’s policy checklist

| ID | What to test before A/D integration |
|---|---|
| `static` | Picks legal shortest distance, closure-filtered graph and deterministic tie handling |
| `live_queue` | Can prefer a longer route due to observed waiting. It uses the public queue snapshot, with no committed arrivals or trail weights |
| `ant_trails` | Uses the historical route score and same topology/freshness constraints |
| `swarm` | Generates deterministic and sampled candidates, scores predicted arrival with accepted commitments and keeps a valid current suffix on a time tie |
| `swarm_no_trail` | Keeps all SwarmFlow logic except trail weighting. The same context and RNG derivation can be inspected side by side |

A useful first controlled prediction is direct 24 s before an earlier intent becomes visible and direct 48 s after the intent, against a 36 s bypass. Use the architecture’s equal-time commitment case for that proof. A second test should verify covered-token de-duplication when the earlier trolley appears in the public snapshot. Saved-context differences show how the heuristic changed search. Closed-loop paired runs determine whether the change improved operations.

**B’s showable proof.** Open `forecast.py` for a queue estimate, `trails.py` for one observed update, and `policies.py` for the shared ranker and distinction between `swarm` and `swarm_no_trail`. In the UI, point to one decision, its candidate estimates and the actual outcome.

## 6. Member C — reviewer experience and hosting

**Mission.** Give a signed-out reviewer a browser path from a scenario choice to a genuine decision, transparent explanation and reproducible export.

| Task | Target | Depends on | Implement | Acceptance and handoff |
|---|---|---|---|---|
| **C01 · Create Streamlit shell** | 3–4 Dec | D01 bootstrap, fixture IDs from A | Add run form, scenario/seed/policy selection, baseline notes, failure state and empty state. Separate input form values from displayed result settings | A teammate sees the selected choices and clear synthetic data label. Preview data is confined to the development/test path |
| **C02 · Build the map and playback projection** | 4–5 Dec | A01 and early fork IDs | Use Plotly line edges, selectable markers and a simple picker/decision selector. Render directions, shared gates, closure, path and target. Implement frame reconstruction by event `seq` | Step through a labelled test timeline with two equal timestamps. Verify map scale, keyboard-readable selection and explicit closure state |
| **C03 · Build decision and trail panels** | 5–7 Dec | A01, B01 trace examples | Candidate details, estimated walk/wait, chosen path, reason, observation age, used intents, trail reward and observed arrival if available. Handle free-flow and historical score as distinct labels | A/B can identify from the view which inputs changed a route. Empty and unavailable fields are handled without invented estimates |
| **C04 · Connect live service** | 6–8 Dec | D03, integrated A04 + B02 | Invoke D’s `run_wave`/`compare_wave` from form submit. Retain immutable results and replay cursor in session state. Point the actual app at the running engine | UI and CLI match canonical digest on one fixed configuration. Seeking events and switching policies reuse the completed run |
| **C05 · Alerts, comparison and downloads** | 8–9 Dec | D04, B07 | Show hold, stale fallback, closure and invariant status. Connect D’s evidence archive. Distinguish metrics from live run and frozen held-out summary | Downloaded archive has the exact manifest, map and policy config. Precomputed results and current run are visibly labelled |
| **C06 · Deploy and smoke test** | 6 Dec preview, 10 Dec full | D01 dependencies, C04 for live path | Deploy from GitHub to Streamlit Community Cloud with Python 3.12. Set dev preview and then the candidate branch. Record source revision and tested environment | Signed-out preview opens early. Full candidate launches independently and runs normal, peak and an exception fixture without setup |
| **C07 · Browser failure recovery and demo** | 11–13 Dec | C05, C06, D06 traces | Test cold load, two concurrent sessions, selectors, ZIP and mobile-width readability. Prepare local fallback from the same commit. Write `C-prototype.md` and hand off recording cues | A teammate runs the candidate without help. D has the prototype write-up and verified trace IDs for the demo |
| **C08 · Final viewer and link check** | 13–14 Dec | C07, D07 | Verify the prepared release link and commit, rehearse hosting explanation and independently check reviewer access | D includes the tested release link and short reviewer path in the submission. C independently opens the final folder |

### C’s implementation guardrails

- A reviewer’s first successful run should require only a scenario and a Run button. Offer static, live queue-aware and SwarmFlow by default and make all five selectable. Keep the full held-out suite in the CLI.
- Keep model logic and metric reduction out of widgets. Stable IDs connect a selected marker or table row to a decision. Use CLI evidence to debug discrepancies before changing UI labels.
- Scripted decline is sufficient to demonstrate the branch. Interactive acceptance pause is optional if the core run, comparison and exports are already stable. A prerecorded run may illustrate results, but the primary Run button must execute the real engine.
- Structure the dashboard around one map, one selected decision and one comparison view. If time is tight, use step and seek controls, and postpone autocycling animation. Capture modelled and observed times separately.

**C’s showable proof.** From a clean browser, run a seed, click a gate or picker marker, inspect the decision, scrub to the actual outcome and export the ZIP. Show where the Streamlit adapter calls the application service and how the browser stores display state.

## 7. Member D — evaluation and release

**Mission.** Deliver a consistent, reproducible experiment and release. Your files connect independent implementations without duplicating them, and your measure and report checks make the claims defensible.

| Task | Target | Depends on | Implement | Acceptance and handoff |
|---|---|---|---|---|
| **D01 · Bootstrap collaboration** | 3–4 Dec | Owner assignments | Add project skeleton, Python 3.12 dependency inputs/locks, Ruff, pytest config, ignores, CODEOWNERS and initial CI/README. Activate required status checks once jobs have a first valid run | A–C can create separate branches and use the same environment. Tooling PR lists exact owned paths |
| **D02 · Evidence and metric contracts** | 4–5 Dec | A01 | Define event-field joins and explicit outputs for queue, cycle, throughput, walk, holds and statuses. Build evidence schema and test reducers with tiny hand-checked examples | A confirms every required event exists. C knows the visible fields and undefined/failed statuses. Sample results have mechanically verified units |
| **D03 · Compose the CLI and service** | 5–6 Dec | A02, A04 and B02 for real execution | Implement `run_wave`, `compare_wave`, config/fixture resolution and `run`/`compare` commands. Let compare accept an explicit policy subset for early integration. Instantiate one policy per run and retain a shared workload | First real static CLI wave completes. Post a canonical trace for C and a command B can use to debug |
| **D04 · Reproducibility and exports** | 6–9 Dec | D02, D03 | Add `replay` command, canonical hashing, in-memory ZIP export, invariants and CI fork smoke. Preserve failure records and raw evidence | CLI repeat matches on identical inputs/build. Same hosted/local code path compares with CLI on a selected fixture. Parent issue includes the static example and current output schema |
| **D05 · Batch suite and freeze** | 9–10 Dec | A07, B07, D04 | Define development and held-out suites, run config snapshots and one frozen release candidate. Audit scenarios, policy IDs and build metadata before batch | Four scenarios, five policies and 20 held-out seeds per scenario are enumerated. Record manifest digests and release SHA. Run developmental smoke before committing to full batch |
| **D06 · Run and audit held-out evidence** | 11–12 Dec | D05 | Run 400 planned waves, retain failures/incomplete waves, compute per-seed paired summaries and report target attainment and comparisons. Cross-check C’s display and B’s trace interpretation | Data includes normal and stress results, coverage and invariant disposition. Report values trace to CSVs and exact run IDs |
| **D07 · Assemble release and report** | 12–13 Dec | D06, A08, B08, C07 | Merge written contributions, maintain citations, build five-page report, short README and coherent video script. Tag the tested release revision and package evidence/README | Each member signs off on their claims. Final report, video, evidence and hosted link point to a verified candidate and build |
| **D08 · Submit and verify** | 13–14 Dec | D07, C08 | Assemble one Drive folder, check view access with C, confirm filenames, link, report length and video length, submit through the portal and retain the receipt | A second member independently verifies access and receipt. Team can locate the exact release, report and benchmark archive |

### D’s reproducibility sequence

1. Derive run and workload identity from canonical inputs. Include schema versions, map and configuration digest, commit and Python runtime in metadata. Keep wall-clock timing out of canonical JSONL.
2. Reduce metrics from the same trace C plays. Calculate queued wait from queue intervals through admission or cancellation. Record closure hold separately. Use completed full waves for primary paired ratios and retain duration, distances and failed seeds for inspection.
3. Export run files and the evidence ZIP with one writer. Browser receives it as bytes. CLI writes it to the target directory. Include the map, exact manifest, resolved config and source provenance needed to rerun.
4. In CI, begin with unit tests and static fork as soon as available. Add SwarmFlow fork and repeated-run hash checks when B07 lands. Keep the full held-out suite out of the PR loop.
5. Publish the benchmark and two to three decision IDs that the team can discuss. For any package rebuilt after testing, record the change and verify whether its relevance requires repeating the suite.

**D’s showable proof.** Open `service.py` for per-policy isolation, `metrics.py` for queued wait and throughput, and `evidence.py` or the CLI replay command for reproducibility. Then show the raw control, candidate and paired result for one held-out workload.

## 8. Daily integration and gates

### Calendar

| Date | A · Simulator | B · Routing | C · Reviewer experience | D · Evaluation and release | Shared exit check |
|---|---|---|---|---|---|
| **3 Dec** | Agree A01 contract and hand off fork IDs | Confirm B01 inputs, reason types and test contexts | Start C01 shell and write screen data needs | Start D01 repo/locks/board and capture planned check names | Each member has a named issue, unique edit paths and a first review partner |
| **4 Dec** | Merge A02 map, fork and generator | Land B01 and start B02 | Render C01 and early C02 from a labelled test fixture | Finalise D01 and draft D02 expected event fields | The checked-in fork, event shape and policy IDs are discoverable on `main` |
| **5 Dec** | Gate/clock tests A03 and first order transitions A04 | Finish B02 and build virtual gate estimate B03 | Finish C02 visual replay and start candidate evidence C03 | Write CLI path D03 and tiny metric tests D02 | First real static fork in CLI with a capacity trace. If possible, show one complete order |
| **6 Dec** | Full static wave A04 and observation A05 | First live policy, with worked 44 s vs 36 s case | Connect static service C04 and open signed-out preview C06 | Finish real `run`/`compare`, publish static ZIP and sample trace | Same manifest completes static and live runs. C replays a real stored run |
| **7 Dec** | Implement physical closures, holds and scripted responses A06 | Commitment ledger B04 and trail contract B05 | Candidate and trail view C03 from current contracts | Build evidence hashing, replay and invariant checks D04 | Test equal-time acceptance and stale fallback on the current integration revision |
| **8 Dec** | Close A06 including in-flight drain and recovery | Finish trail and ant baseline B05–B06, wire B07 | Live comparison and alerts C04–C05 | Compare policies from CLI and audit evidence schema and negative cases | A real closure/sparse case displays with the correct fallback/hold reason |
| **9 Dec** | Audit full wave A07 with B and D | Complete five policies and fair ablation B07 | Finish evidence download and result display C05 | Finalise D04 and run development suite for D05 | All five policies run from one manifest and pass edge, capacity and closure invariants |
| **10 Dec** | Freeze fixture and engine inputs | Freeze policy defaults and trace reasons | Deploy and verify candidate C06 | Complete D05 preflight, freeze and record candidate SHA | Signed-out viable prototype, validated smoke and reproducible digest |
| **11 Dec** | Review failures in A-owned domain and start contribution A08 | Audit outlier decisions and contribute nature section B08 | Test clean browser, exports and interruption states C07 | Run held-out suite and retain all outcomes D06 | Candidate passes browser and CLI smoke; complete benchmark progress visible |
| **12 Dec** | Supply one verified simulator trace and engineering limitations | Supply exact comparison/ablation explanations | Select and practise video clicks using real trace IDs | Audit benchmark and draft report/README D07 | Headline numbers match CSV, device and reviewer steps are ready |
| **13 Dec** | Approve problem/model report and rehearse physical explanation | Rehearse forecast/trail and approve algorithm claims | Record app walkthrough and verify final link C08 | Finish five-page report, review video and submit package if ready | Signed-out folder and demo checks complete. Candidate or final revision recorded |
| **14 Dec** | Support any last physical/model questions | Support replay/benchmark questions | Independently verify folder and prototype access | Submit no later than team cutoff, verify portal receipt D08 | Portal records the final Drive link and confirmation reaches the team |

### Integration rhythm

- At the start of each day, post one expected deliverable, one dependency and one test command. When blocked, continue on owned files with agreed test data while the producer completes the handoff.
- Use one short team integration slot daily, for example **6:30–6:50 p.m.** A and B pair at the first physical/policy boundary. C and D pair at the service/evidence boundary. D records the tested SHA and one outstanding blocker.
- If a PR blocks another member, merge the reviewable interface slice first. Put the implementation follow-up in its owner’s path. Keep branch histories and open PRs focused enough for the reviewer to understand the change.
- Time-box visual or tooling work when it delays gates. Swap animation for step/seek, use scripted decline, preserve the actual engine and use the same trace format in every viewer.
- Announce contract changes before pushing. After **10 December**, scope changes to necessary fixes. D decides whether a fix affects the experiment and logs it with the new revision and reproduction steps.

### Release gates

| Gate | Target | Who verifies | Evidence to pass |
|---|---|---|---|
| **G0 · Contract accepted** | 3–4 Dec | A with B/C/D | Agree types and event/observation units. Post the two path lengths, gate IDs and ownership table |
| **G1 · Real static run** | 5–6 Dec | D with A/B | The actual CLI run records a completed order, at least one decision and a clean gate/route invariant report |
| **G2 · Adaptive demonstration** | 8–9 Dec | B with A/C | A planned interruption and queue example change actual decisions. The trace shows accepted commitments, trail updates and the no-trail comparator |
| **G3 · Reviewer-ready candidate** | 10 Dec | C with D | Signed-out live run, exact ZIP, all policies usable, normal and stress inputs launch, CLI repeat digest verified on fixed environment |
| **G4 · Verified experiment** | 12 Dec | D with A/B/C | Four scenario summaries, failures/invariants shown, reproducible contrast with live and no-trail comparisons, selected trace IDs |
| **G5 · Submission candidate** | 13 Dec | D and C with A/B claim review | Report, prototype link and video all accessible and tied to release. Evidence basis and disclosures signed off |

**Required commands after the corresponding implementation lands**

```bash
python -m pytest
ruff check .
python -m swarmflow.cli run --scenario fork_demo --seed 101 --policy static --out runs/g1-fork
python -m swarmflow.cli compare --scenario peak --seed 101 --policies static live_queue --out runs/g1-static-live
python -m swarmflow.cli compare --scenario peak --seed 101 --out runs/g2-peak
python -m streamlit run app.py
python -m swarmflow.cli batch --suite heldout_v1 --out runs/heldout-v1
```

The early static smoke can run while adaptive policies are in progress. The compare command targets all available release policies once the five policy IDs are registered. Take the exact run and replay commands from the submitted release README.

### Failure response and priority

| Problem | First owner and action | Recovery |
|---|---|---|
| Schema drift breaks integration | A writes the exact mismatch in the domain issue and fixes the type/default with affected consumers | Merge compatible type change first and rerun dependent unit and static smoke |
| Physics or legality violation | A diagnoses with the earliest offending event. B checks whether the policy emitted an invalid edge | Keep the bad run in diagnostics. Fix at the ownership boundary and rerun all affected policy pairs if outcomes change |
| Same inputs yield different digests | D compares earliest differing sequence, environment and manifest/config hashes. A and B check event order and RNG | Restore stable ordering or version the actual environment difference. Re-run replay before using that build in the report |
| SwarmFlow fails to beat live or no-trail | B and D inspect where routes, weights or estimates diverge | Report the measured result, keep the fair comparators and explain when a simpler policy is preferable. Show genuine trace evidence |
| Host slow or unavailable | C tests a bounded one-wave run, reduces display overhead and checks a clean session | Maintain a working local prototype and a full filmed walkthrough. Share source/project files and access as allowed in the brief |
| Late report or recording risk | D prepares report scaffold and C rehearses before results freeze | Prioritise actual operation and measured normal/stress evidence. Use one recording take and concise voiceover |
| Team member unavailable | The connected reviewer takes a single explicitly assigned PR or verifies the prior release | Record the temporary file owner. Protect the critical path and reschedule optional presentation work |

**Priority order.** Preserve valid physical simulation, genuine live route calculation, one normal and one stress/exception walkthrough and fair measured evidence. The remaining promised scenarios and all five policies are planned release requirements. As a recovery decision, if verified execution of the full matrix cannot finish, report planned versus obtained coverage and outstanding issues. Cut optional animation, extra charts, live interaction and visual polish first.

## 9. Benchmark, report and submission

### D’s experiment order with A/B review

| Step | What stays fixed | Deliverable |
|---|---|---|
| Development | Seeds 101–106, with all changes logged before freeze | Relative performance and failure diagnosis for parameter/config decisions |
| Freeze | Versioned map, scenarios, all policy defaults, runtime, source revision and suite definition | Release candidate SHA, exact config and planned manifest list |
| Held-out | Seeds 1001–1020 for each of normal, peak, closure and sparse across five policies | **400 planned runs**, 80 distinct workload manifests. Matched policies share a manifest digest |
| Verify | Absolute KPIs and paired differences for valid full waves, with failed/incomplete seeds retained and separately identified | Per-run CSV, paired summaries, invariants, file hashes and one useful trace per main claim |
| Publish | Same benchmark build for all compared results. If a change affects the simulator, routing, fixtures or metric semantics, rerun the full suite under one new frozen revision. Use a new held-out block if tuning followed the earlier held-out results | One evidence note stating exact provenance, observed outcome and limits |

| KPI | Raw comparison | Proposed peak target against static |
|---|---|---:|
| Pick cycle time | Mean seconds from dispatch to return per completed order | ≤ 0.85× baseline |
| Congestion wait | Queued seconds per completed order | ≤ 0.80× baseline |
| Throughput | Completed orders per elapsed wave hour | ≥ 1.10× baseline |
| Walking distance | Metres per completed order | ≤ 1.05× baseline |

D reports per-seed absolute figures, paired changes, median, range and applicable denominator. For a zero baseline, show absolute difference and mark its ratio undefined. An unfinished or invariant-violating wave must remain visible in the record and stay out of a successful full-wave ratio. Treat thresholds as hypotheses. Show static, live, ant-trails, full SwarmFlow and no-trail results where applicable. Explain any negative result using trace evidence. All warehouse benchmark outputs are synthetic.

### Release artefact responsibilities

| Artefact | Owner | Contributors and second check |
|---|---|---|
| Technical report PDF, up to five pages excluding references | D | A supplies problem/model and validation, B mechanism/nature lens, C prototype operation, D results/impact/disclosures. Everyone verifies claims in their domain |
| Prototype link and short README | D packages, C validates and deploys | A and B test one route from a clean launch. C verifies signed-out access and records release revision |
| Demo video file, up to five minutes, with voice | C records, D edits and packages | A explains the problem and exception, B explains the mechanism, D supplies checked comparison and limitations |
| Supporting benchmark/source evidence | D | A confirms map and input provenance, B confirms policy configs and caveats, C checks downloadable evidence in the video and hosted app |
| Google Drive folder and portal receipt | D | C independently verifies view permissions, video playback and prototype access. D confirms portal submission |

Use the official report sections **Problem and validation**, **Solution and architecture**, **Nature lens**, **Prototype and testing**, **Feasibility and impact**, and **Disclosures and references**. D builds the five-model snapshot with A/B/C inputs. Disclose use of synthetic data, libraries, tools, any APIs actually used, member contributions, AI assistance and what private information the prototype handles. Judges start from the report and video. The browser prototype should run without the reviewer installing the project.

### Final release checks

- The linked PDF has the page count, citations and one architecture diagram. Its reported benchmark numbers match the frozen CSV.
- The video plays signed out, includes actual UI execution, normal and stress or exception results against baseline, explains limitations and fits the time cap.
- The prototype link opens from a signed-out session. If it only runs locally, the video shows the full working application and the team shares the allowed project files.
- Google Drive is set to “Anyone with the link can view.” Verify all required materials from the folder link in a separate signed-out session.
- Submit the folder link before the portal deadline. Retain the portal receipt, final Drive link and release SHA with team records.

## 10. Interview and live demo ownership

### Who answers what

| If the panel asks about… | First speaker | Second speaker, if needed | Show this implementation evidence |
|---|---|---|---|
| Warehouse bottleneck, fixed order ownership, workload assumptions | **A** | D for what the test does and does not establish | `warehouse_v1.json`, manifest, normal/peak difference and busiest gate trace |
| Clock, capacity, one-way edges, closure timing, holds | **A** | B for how routing reacts | `gates.py`, `simulator.py`, same-time or in-flight fixture and event sequence |
| Which queues or outcomes a policy can observe | **A** | B for fallback logic | `observations.py`, trace with observation age and confirmed closure revision |
| Why a 36 m detour wins, what the ETA estimates | **B** | A for actual measured waiting | `forecast.py`, candidate table and queue wait breakdown |
| What ants do, why trails decay, where biology stops mapping | **B** | D for results | `trails.py`, observed passage reward, candidate-generation trace and ablation config |
| Why reservations do not act as capacity grants | **B** | A for the gate authority | Accepted-token and gate-admission events side by side |
| Why Streamlit/Plotly and how the browser calls the engine | **C** | D for shared service entry points | `app.py`, `replay.py`, live click-through and matching CLI digest |
| Reviewer usability, accessibility, hosting and downloadable evidence | **C** | D for export schema | Signed-out browser, labelled closure/score view, archive link and README |
| Fair testing, case seeds, KPI formulas and static/live comparison | **D** | B for policy details | Frozen suite, raw metrics CSV, paired result and held-out summary |
| Scale, pilot cost, WMS compatibility, privacy, external DB/API/email decisions | **D** | A for safety and operational limits, C for UI, B for measurement needs | Five-model table, documented synthetic inputs and pilot design boundaries |
| Individual work and integration conflicts | **Each member for their own work** | D for integration process | One owned PR, a tested code path and a consumed or produced handoff |

### Prepare a 45-second answer per domain

- **A.** Start with two trolleys sharing a narrow gate. Show the directed edges and shared resource ID. Explain the phase in which a closure takes effect. End with the exact event pair that proves a later trolley waited.
- **B.** Say which candidates were allowed and explain the direct-versus-bypass arithmetic. Show how observed outcomes update pheromone and how the same forecaster is tested with trail weights removed. Finish with what the actual comparison supports.
- **C.** Show the real Run button, selected event and explanation. Describe why the simulator runs on the server, how replay reads the trace, and how a reviewer downloads a reproducible run.
- **D.** Define the paired unit as one scenario/seed workload replayed across policies. Name the actual number of completed and valid comparisons. Use a raw total, its paired difference and a limitation from the same result card.

### Use real evidence when answering

| Panel prompt | Short answer to adapt after testing |
|---|---|
| “Why not always take the shortest path?” | **B:** “Distance misses gate wait. In the controlled fork, a 24-second walk plus a 20-second wait predicts 44 seconds. The open 36-second bypass is faster. Our recorded benchmark tells us how often this matters across the whole wave.” |
| “Can two pickers enter from opposite sides?” | **A:** “The permitted directions can share one gate ID. Admission is applied to that physical resource, so one occupies it and the other waits in the fixture. Here are their events.” |
| “How do I know this isn’t a scripted animation?” | **C:** “I’ll change the seed and run the same engine. The UI receives the trace and uses it for replay. Here’s the resulting manifest and event log, which the CLI can reproduce.” |
| “What does ant memory improve?” | **B, then D:** “Trail value changes which candidates get explored. The final pick uses the forecast. Our no-trail run keeps the same forecast and search budget, so the observed difference in this matched evaluation is [measured result].” |
| “What if the model’s assumptions are wrong?” | **D:** “The observed outcomes are synthetic. A pilot would measure actual gate arrival and wait, check whether bypasses are available and compare with live-queue guidance before using route memory in operations.” |
| “Why no database, web API or email in the prototype?” | **D:** “The judge runs a single reproducible wave in the browser. Memory plus portable export covers that job. Shared supervisor state, handheld clients and asynchronous alerts would justify PostgreSQL, FastAPI and email during a pilot.” |

Square-bracketed result text is a rehearsal cue. Replace it with a verified number or a plain description of the measured outcome. An owner can answer the narrow question first and hand off the adjacent part to the colleague who owns that domain.

### Video and live walkthrough

| Approximate time | Lead | What appears on screen |
|---|---|---|
| 0:00–0:35 | A | One zone, shared aisle, affected workers and why waiting can exceed a safe detour’s travel time |
| 0:35–1:00 | B | Architecture flow and one calculated ETA, including the nature-inspired search and physical gate boundary |
| 1:00–2:30 | C | A real browser run, scenario and seed, computed decision, evidence panel and actual movement. Briefly let B narrate the route reason |
| 2:30–3:20 | A with C operating | Closure or sparse observation, active fallback or hold, and the resulting trace |
| 3:20–4:20 | D | Normal and peak or exception KPI table, number of valid pairs, stronger baseline and ablation result |
| 4:20–4:50 | D with C operating | Synthetic limitation, pilot needs, hosted link or export and final close |

For rehearsal, save one fork manifest, one held-out peak manifest, one exception trace and one ZIP that you have opened. Give each speaker the decision ID and event sequence they will show. The operator keeps the browser open and reset before starting, with local release available for recovery.

## 11. After Round 2

Use the benchmark to decide which controller deserves a pilot. If trail memory adds little over a simpler live policy, keep the more maintainable controller as a candidate for the first trial. Preserve the benchmark evidence and keep the pilot data separate from the synthetic evaluation.

| Member | Next work after the working prototype and submission | Entry condition |
|---|---|---|
| A | Validate one real zone and allowed bypasses, specify safe observation sources, and implement the read-only WMS adapter and zone control contract | A site permits aggregate data collection and staff confirm map restrictions |
| B | Reuse routing against measured queue inputs, quantify the error of nominal traversal and recalibrate only on separately labelled pilot data | The site can observe gate traffic with adequate freshness |
| C | Extend the shift-lead dashboard. Study a small handheld advisory interface if workers need it | Supervisor and picker walkthroughs validate the two workflows |
| D | Lead FastAPI integration, managed PostgreSQL and migrations, role-scoped audit, test and release. Introduce outbox/Resend only for agreed supervisor messages | A real multi-user pilot needs durable shared state, and recipients and data rules are approved |

The next gate is a one-zone shadow trial with supervisors comparing recommended routes and recorded movement. Use observed field evidence to decide whether to progress to operational advice. The existing simulation continues to serve as a regression and replay harness.

## 12. References

- Rotaract Club of University of Moratuwa, *NEXUS 2026 Ideathon Round 2 Brief*, supplied PDF, pp. 2–9.
- CyberPirates, *SwarmFlow, Congestion-aware routing for manual warehouse picking*, shortlisted proposal, §§3–8.
- *SwarmFlow Round 2 Implementation Architecture*, §§4–13. [Architecture file](SwarmFlow-Round-2-Implementation-Architecture.md)
- *SwarmFlow Technical Stack and Implementation Guide*, §§2–10. [Technical stack file](SwarmFlow-Technical-Stack-and-Implementation-Guide.md)
- **G1.** GitHub, *About code owners*. [GitHub Docs](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners)
- **G2.** GitHub, *About protected branches*. [GitHub Docs](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)
- **G3.** GitHub, *Approving a pull request with required reviews*. [GitHub Docs](https://docs.github.com/en/pull-requests/how-tos/review-pull-requests/approving-a-pull-request-with-required-reviews)

The member allocations and dates are planning decisions. Record actual owner handles, changes, tests and contributions as the team implements the prototype. This plan includes ChatGPT/Codex assistance.
