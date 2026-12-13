# SwarmFlow
## Round 2 implementation architecture

**NEXUS 2026 Ideathon · Team CyberPirates · 3 December 2026**

SwarmFlow recommends a route to a manual picker’s next assigned stop. At a junction, it compares permitted paths using visible congestion, expected trolley arrivals and ant-inspired route memory. The picker can decline the recommendation. The simulation owns aisle entry and movement rules, and every routing policy runs through those same rules.

Build one complete slice of the proposal. A reviewer opens the prototype, chooses a workload and seed, runs the policies on the same inputs, watches a bottleneck form, inspects a particular route decision and downloads the evidence. The headless CLI uses the same simulation and exports.

The official deadline is **14 December 2026 at 11:59 p.m.** according to the Round 2 brief. The submission is one viewable Google Drive folder containing the technical report, prototype link with a short README, and narrated demo video. The architecture below is the internal build specification. It defines proposed fixtures, parameters and acceptance criteria. Test results will come from running the implementation. [C1 pp. 2–8, P1 pp. 3–7]

### Contents

1. [Round 2 requirements](#1-round-2-requirements)
2. [Prototype boundaries](#2-prototype-boundaries)
3. [System architecture](#3-system-architecture)
4. [Map and workload fixtures](#4-map-and-workload-fixtures)
5. [Simulation and event ordering](#5-simulation-and-event-ordering)
6. [Observations and commitments](#6-observations-and-commitments)
7. [Routing and trail learning](#7-routing-and-trail-learning)
8. [Worked routing cases](#8-worked-routing-cases)
9. [Contracts and repository](#9-contracts-and-repository)
10. [Reviewer experience](#10-reviewer-experience)
11. [Evaluation and acceptance tests](#11-evaluation-and-acceptance-tests)
12. [Four-person delivery plan](#12-four-person-delivery-plan)
13. [Submission and demo](#13-submission-and-demo)
14. [Pilot and future architecture](#14-pilot-and-future-architecture)
15. [Sources and disclosures](#15-sources-and-disclosures)

## 1. Round 2 requirements

### The warehouse problem

Independent shortest-distance routes can send several trolleys through the same narrow aisle. A picker may wait longer than the time needed to use an open bypass. The picker loses productive time, the shift lead sees lag without a clear cause, and packing can receive finished orders unevenly. The question for a first trial is how often a permitted bypass saves time after accounting for its extra walking. The warehouse literature establishes picker blocking as a credible mechanism. Local frequency, operational impact and the value of the proposed router still need measurement. [C0 pp. 3–6, P1 pp. 1–3, R1, R2]

### Rubric and evidence

| Round 2 criterion | Marks | What CyberPirates will show |
|---|---:|---|
| Problem understanding and validation | 10 | One bottleneck with identifiable workers and root causes, the break-even case, literature and any documented observations gathered since Round 1 |
| Technical approach and justification | 15 | One architecture diagram, queue estimator with a worked example, simulator/router authority boundary, and explicit comparison with simpler controllers |
| Working prototype | 30 | Browser-accessible simulation that accepts scenario inputs, actually computes routes, reacts to a closure, and produces a trace with route alternatives |
| Testing and results vs baseline | 20 | Paired normal and stress runs plus promised exception cases, fixed input manifests, capacity and legality checks, and measured KPI tables |
| Nature-inspired design | 10 | Argentine-ant trail reinforcement, exploration and decay mapped to code and shown in a trace, with the limits of the analogy |
| Feasibility, KPIs and impact | 10 | Four operational KPIs, one-zone adoption path, five-model snapshot, cost assumptions and a bounded integration plan |
| Integrity, disclosure and clarity | 5 | Labelled synthetic data, references, dependency and AI disclosures, member roles, privacy note and honest limits |
| **Total** | **100** | Round 2 scores start fresh. The brief says six teams advance. |

Source for the rubric and submission requirements comes from [C1 pp. 2–9]. The four scenarios, policy comparisons and KPI targets come from the shortlisted proposal [P1 pp. 6–7].

### What each comparison answers

| Comparison | Question |
|---|---|
| SwarmFlow versus static shortest distance | Does adaptive routing improve this simulated manual operation against a plausible simple rule? |
| SwarmFlow versus live queue-aware routing | Does the broader design beat a controller that already sees the latest queues? |
| SwarmFlow versus the ant-routing comparator | How does the complete design compare with an ant-style controller using passage outcomes alone? |
| SwarmFlow versus SwarmFlow with trail memory disabled | When the forecast, candidate budget and final objective are held fixed, does learned trail weighting improve the outcome? |

A positive result against static routing supports only the first comparison. The team should choose the simplest defensible controller if the stronger comparisons show little advantage for additional mechanisms.

## 2. Prototype boundaries

| Build for Round 2 | Deliverable |
|---|---|
| One manual picking zone representing part of the illustrative warehouse | Directed graph, measured-in-model lengths, shared narrow-aisle capacity, one-way segment, packing and shelf-side pick points |
| Fixed workload across policies | Four anonymous simulated pickers, synthetic three-line orders, fixed pick order and service durations, recorded releases and disruptions |
| Real operating loop | Dispatch, route, accept or decline, request entry, queue, traverse, pick, return and complete |
| Five routing policies | Static, live queue-aware, ant-style, SwarmFlow and SwarmFlow without trail memory |
| Operational exceptions | Directed closures, blocked targets, stale observations, reservation expiry and manual decline |
| Evidence outputs | Live runner, replay and decision inspector, paired KPI table, manifests, traces and headless batch command |
| Review access | Hosted Streamlit app as the primary route and a recorded end-to-end demonstration as the submission fallback |

The project concerns congestion-aware movement between fixed stops. Order batching, pick sequencing, demand forecasting, robot navigation, camera tracking, and WMS write-back belong outside the Round 2 build. The 8,000 m² and 4,000 SKU profile comes from the organiser’s illustrative warehouse. The simulated zone and demand are team-designed and labelled synthetic. [C0 pp. 4, 8, P1 pp. 1, 4, 6]

**Release rule.** Prioritise the real decision loop, auditability, all five policies and normal/stress evidence. If time is tight, cut animation polish and optional presentation widgets first. Keep the same core replay, data exports and seeded scenarios.

## 3. System architecture

```mermaid
flowchart TB
    W["Zone map and workload"] --> E["Discrete-event simulator"]
    E --> G["Capacity gates and picker state"]
    G --> O["Observed queues and passages"]
    E --> C["Closures and decision requests"]
    O --> R["Routing policy"]
    C --> R
    T["Trail memory and commitments"] --> R
    O --> T
    R --> A["Accept, decline or hold"]
    A --> T
    A --> E
    E --> L["Run log and KPI reducer"]
    R --> L
    L --> U["Streamlit replay and CLI exports"]
```

The diagram shows two kinds of state. The simulator has ground truth and controls movement. A policy receives an observed snapshot, the current closure revision, the requesting picker’s current junction and target, and the memory allowed for that policy. It returns a recommendation. This interface prevents evaluation policies from bypassing missing telemetry or reading future workload events.

| Module | Owns | Inputs and outputs |
|---|---|---|
| Fixtures | Static map, scenario, generator and workload manifest | Scenario and seed → canonical workload with all releases, pick times, observation schedule and disruptions |
| Simulation | Event clock, picker states, order lifecycle, physical occupancy, FIFO queues | Manifest and policy → actual state transitions and trace |
| Observation adapter | Policy-visible queue estimates, passage reports and observation timestamps | Simulator gate snapshots plus sampling schedule → frozen observations |
| Routing | Directed path search, forecast, candidate traces and reason codes | Decision context and policy state → route, ETA and explanation, or hold |
| Memory | Accepted route projections and destination-specific trail scores | Acceptance, cancellation, expiry and observed passage events → next routing context |
| Evaluation | Order/gate metrics, validity checks and paired summaries | Completed runs and canonical manifests → result tables and reproducibility metadata |
| Streamlit and CLI | Inputs, replay controls, downloads and batch orchestration | Public service functions → shared run results |

### Technology decisions

| Component | Decision | Why it fits |
|---|---|---|
| Core language | Python 3.12, with the same patch release locally, in CI and where the host permits | One language across generation, simulation, routing and UI integration, with deterministic test coverage |
| Event simulation | Standard-library `heapq`, `dataclasses`, and explicit event phases | A small simulator can expose exactly when a join, release, closure or decision happens |
| Directed graph | Immutable adjacency lists and Dijkstra with `heapq` | Edge IDs, shared gates and deterministic tie-breaking stay explicit. The fixture graph is small |
| Swarm search | Bounded Python sampling with seeded `random.Random` streams | Virtual ants genuinely construct paths, and reviewers can inspect the same choices on replay |
| Dashboard | Streamlit with one Plotly map, standard tables and download controls | Keeps the accepted proposal’s Python/Streamlit direction, supports browser access and gives the inspector a clickable floor plan |
| I/O and data | Versioned JSON for manifests and configuration, JSONL for events, CSV for summaries and ZIP for downloads | Easy to inspect, diff and capture with no database dependency for synthetic replays |
| Testing and delivery | `pytest`, GitHub PRs and CI, Streamlit Community Cloud if deployment is available | One shared branch and a hosted entry point. Pin the tested dependency set and record it in each submitted evidence package |

Use one process per app instance and one isolated state object per replay. The Streamlit UI calls the same functions as the CLI. Storage for a live run can stay in memory. Batch archives are ordinary files that can be reproduced from their manifests. Review users need no account in the app. Test the hosted link in a signed-out browser before submission. Streamlit deployment expects a repository and entry point, with dependencies declared in the repo. [R5, R6]

## 4. Map and workload fixtures

### Directed topology

Create `warehouse_v1.json` as an original, synthetic map. Display coordinates in metres and store lengths in millimetres.

| Element | Fixture design |
|---|---|
| Aisles | A1–A6 at x = 0, 6, 12, 18, 24 and 30 m |
| Cross-passage rows | y = 0, 12, 36 and 48 m, joining adjacent aisle junctions |
| Packing | `PACK` at (12, −6), with a 6 m spur to A3 at y = 0 |
| Picks | Two shelf-side pick points per aisle at the y = 12 and 36 junctions. Service occurs at the side bay |
| Narrow aisle | Aisle segments share a one-trolley physical gate across the two permitted directions. Many route decisions will concern the 24 m middle segments |
| One-way example | On A5 between y = 12 and y = 36, allow increasing y only. Reachability must stay valid through cross-passages |
| Cross-passages and packing spur | Model two physically separated directions, one independent lane per direction, with one trolley per lane. A physical cross-passage closure can close both lanes |
| Nodes | Junctions, pick points and packing. Node capacity and pick-bay interaction are model limitations |

Each directed edge references one physical gate. For example, both directions of A3’s middle aisle reference `gate_a3_middle`. A routing view can display different arrows and directed trail scores for those edges while the simulator still applies one shared capacity. Different lengths for reverse directions on the same physical aisle require explicit justification. Validate unique IDs, positive lengths and capacities, endpoint existence, legal gate mappings, approved dispatch and return reachability, and at least one alternative in the bottleneck fixture.

### Synthetic workload profiles

The fixture inputs below are proposed design defaults. Freeze any changes before held-out runs.

| Input | Proposed default |
|---|---|
| People and orders | 4 anonymous pickers, 6 orders assigned to each, 3 distinct pick points per order, 24 orders and 72 picks per wave |
| Order ownership | Fixed by manifest. Within a picker’s worklist, use release time and order ID. An available picker takes their next released order |
| Walking speed | 1,000 mm/s for each picker. Use the same move duration for the same edge |
| Pick service | Draw once per line, as integers between 4,000 and 10,000 ms inclusive. Use the same values in all policies |
| Normal releases | For picker index `p = 0..3` and order index `k = 0..5`, release at `75k + 12p` seconds |
| Peak releases | Release each picker’s kth order at `65k` seconds. Draw each line from the hot-pick set with probability 0.60 and otherwise from the rest, removing already chosen bays for that order. Report the realised hot proportion |
| Hot-pick set | Four bays in the adjacent A2 and A3 aisles. Record the hotspot definition in each manifest |
| Observation cadence | Zone snapshot every 1,000 ms starting at zero. Suppress whole updates on the sparse scenario, as defined below |
| Run horizon | 3,600 simulated seconds as a watchdog. Report any uncompleted order and the reason |
| Behaviour | Benchmark pickers accept each valid route. Declines and acceptance timeouts use explicit separate fixtures and UI interaction |

| Scenario ID | Exogenous workload and events | What it exercises |
|---|---|---|
| `normal` | Staggered releases, pick bays drawn uniformly without replacement per order, no scripted closures | Typical operation and the cost of unnecessary detours |
| `peak` | Synchronous releases and the two-aisle hotspot | Repeated competition for shared capacity and payoff from bypasses |
| `closure` | Peak pattern with the cross-passage between A2 and A3 at y = 36 closed from simulation second 90 up to second 150 | Plan invalidation, alternate routing, re-opening, and no new entry after closure |
| `sparse` | Peak pattern, suppress every second zone snapshot starting with the second one | Freshness threshold, static fallback and recovery |
| `fork_demo` | Small scripted graph and labelled deterministic cases in §8 | Explain and verify mechanics independent of benchmark performance |

A separate disconnected fixture closes all feasible entrances into a target component and can reopen one later. A separate in-flight fixture guarantees a closure while a trolley is already on the affected segment. The benchmark closure is time-based and may hit different physical states under different policies. Keep that difference in the trace.

Generate the full manifest before policy execution. Keep workload draws separate from policy RNG. Use recorded release requests and pick-service times rather than drawing when a picker arrives. This preserves comparability when movement changes. Future orders and closure timestamps stay private to the simulator. Only the schedules and results that a reviewer is entitled to see appear in offline replay.

## 5. Simulation and event ordering

### Execution and authority

A picker follows a route toward the next assigned shelf or packing. The engine executes **one directed edge at a time** and requests a new decision at the next junction. During a queue or traversal the picker is still on that move. Model an open lane as a transit resource with a FIFO gate and a known traversal duration. The engine can stop future admission immediately on a closure. A traversal already in progress completes at its exit under the simulator’s assumed safe-drain rule.

```mermaid
sequenceDiagram
    participant S as Simulator
    participant R as Router
    participant P as Picker
    participant G as Capacity gate
    S->>R: Junction, target, observation, closures
    R-->>P: Recommended route and reason, or hold
    alt Accept
        P->>S: Accept current decision
        S->>S: Publish expected arrivals
        S->>G: Request entry to first edge
        G-->>S: Queue or admit in FIFO order
        G-->>S: Complete traversal
        S->>S: Record outcome and request next decision
    else Decline or timeout
        P-->>S: Decline or let decision expire
        S->>S: Clear intent and wait for valid next action
    end
```

| Current state | Trigger | Transition and emitted evidence |
|---|---|---|
| Idle at packing | Assigned order released and picker free | Dispatch, set first target and enter decision-ready state |
| At junction | Target differs from current node and an open path exists | Emit recommendation and wait for response, auto-accept in batch runs |
| At junction | Current node is target | Start service at a shelf or complete the order at packing |
| Recommendation pending | Accept current decision | Publish a commitment if policy uses it, and stage a gate request |
| Recommendation pending | Decline or deadline | Clear versioned intent. Offer request-again or allowed static route in interactive mode |
| Outside gate | Valid request with capacity available after earlier requests | Admit, record queue time and schedule exit |
| Outside gate | Valid request routed to a full gate | Enqueue with stable sequence. Wait at its upstream node |
| Queued | Gate closes before entry | Cancel request, record queued interval, clear affected plan and replan at that node |
| Traversing | Scheduled exit | Release capacity, record walk and passage outcome, take next junction decision |
| Picking | Fixed service elapsed | Advance to next order line or packing |
| Holding | Route blocked, or user action needed | Emit one alert per hold episode. Retry blocked routes on topology change; user-controlled holds require an explicit action |

Use integer milliseconds for timestamps and traversal durations, integer millimetres for length and a monotonic sequence for trace order. A wave starts at time zero, and the engine jumps to the next scheduled timestamp. No wall-clock sleeps drive the simulation.

### Same-timestamp ordering

Process a timestamp as one batch. Deterministic tie rules apply in every policy.

| Phase | Rules |
|---|---|
| 1. Control | Apply scheduled closure/reopen changes and expire old proposal or forecast versions. A closed gate rejects entry at the same timestamp. Ignore commands targeting an expired version |
| 2. State transitions | Process existing exits, service completions and order releases. Release gate slots. Remove invalid queue entries. Admit waiting requests that predate this timestamp in FIFO order where capacity allows |
| 3. Observation | If a heartbeat is scheduled for this timestamp, publish or suppress precisely this update. Delivered passage outcomes update trail memory before decisions |
| 4. Junction decisions | Process newly ready junctions and retries in sorted picker-ID order. Freeze one context per decision. Apply accepted commitments immediately so the next decision can see them. Stage first-edge gate requests |
| 5. New gate requests | Take staged requests in sequence, validate direction, closure revision and capacity on admission, enqueue or admit. Move durations are strictly positive, so new exits have later times |

Same-timestamp phases are simulator implementation rules and should be documented in the submission. For interactive mode, the race-free batch proceeds with deterministic auto-response for other pickers and pauses at a named decision for reviewer control. On resume, continue that phase and reuse the same state rather than advancing engine time. A separate scripted response fixture is enough if the interactive pause is too costly to implement.

Use `(arrived_at_ms, request_seq)` for gate order. Each request has one terminal event, admission or cancellation. Each admitted traversal has one exit. In-phase replans caused by external closures enter the next applicable decision phase. Entry errors emit a trace event and recover at a junction. Avoid recursive same-timestamp retries. A retry after a deliberate decline requires a new user action or an explicit scripted event at a strictly later timestamp.

### Closure and hold details

- Closure events carry a new topology revision and explicitly list affected directed edges. Reopening allocates another revision.
- Before entry, the engine checks admission against the current revision, edge permission and gate capacity. A pending plan with an affected future edge is invalidated. If its first requested edge is closed, cancel that queue entry. If the first edge stays permissible, the picker can finish that move before replanning.
- An occupied, closed edge continues to occupy its gate until the simulated trolley exits. A physical aisle with both directions closed admits neither direction. In the real deployment design, site supervisors govern evacuation and closure procedure.
- A disconnected picker stays at the upstream node with `NO_PERMITTED_PATH`. Give the shift lead the target, node and revision. A reopening retries held pickers once per revision.
- Individually loop-free paths can still cause a picker to alternate between junctions across replans. Track visited junctions for each target and topology revision. If a completed move returns to one of them, switch that picker to approved static guidance until the target or another topology revision. Emit `REPEATED_JUNCTION_FALLBACK` and count the switch in diagnostics. Apply this rule uniformly.
- Detect unfinished waves at the watchdog, and detect permanent holds early when the only remaining scheduled events are heartbeats and known topology changes cannot make progress. Keep the unresolved status and include the seed in the report.

## 6. Observations and commitments

### Observation boundary

```mermaid
flowchart TB
    G["Physical gate state"] --> S["Scheduled zone snapshot"]
    S --> F{"Delivered?"}
    F -->|Yes| V["Visible queues and passage outcomes"]
    F -->|Suppressed| L["Last delivered snapshot"]
    V --> D{"Observation fresh?"}
    L --> D
    D -->|Yes| Q["Policy-specific route estimate"]
    D -->|Stale| B["Approved static route or hold"]
    C["Authoritative closure feed"] --> Q
    C --> B
```

Every scheduled update can carry the active slots and observed waiters for each gate, plus completed-passage records accumulated since the previous scheduled update. A suppressed update discards that interval’s telemetry payload. The next delivered snapshot supplies a new gate snapshot and its own interval outcomes. Closures and the current picker’s declared decision context use the control channel and are available on time in every scenario.

| Data | Policy-visible representation |
|---|---|
| Gate active slot | Redacted move token and an estimated finish time. The prototype derives this from the observed entry time and the fixed walking-speed assumption |
| Gate waiting request | Redacted move token, direction, observed queue order, and nominal traversal duration |
| Passage outcome | Completion ID, directed edge, intended stop on entry, queue arrival, entry and exit times. Observed outcome retains both source and delivery time |
| Freshness | `age_ms = decision_time - last_delivered_observed_at_ms`. Fresh at age < 1,500 ms. Empty initial state without a delivered snapshot is stale |
| Authoritative control | Effective closure revisions and current decision node/target. These are recorded even during observation gaps |

In `sparse`, updates at 0, 2, 4 s and onward arrive, while alternate updates at 1, 3, 5 s are suppressed. The stale intervals begin at age 1.5 s. Tests must assert decisions inside and outside those intervals. During stale periods, all adaptive policies use the same closure-filtered approved shortest-distance route or hold. Label ETA as free-flow only. The static baseline naturally uses the same route rule at all times. Accepted stale fallback plans add no new forecast slots. Existing slots expire or clear normally. Fresh telemetry resumes adaptive decisions at junctions.

The snapshot approximation works because this virtual map has known lengths and nominal travel. Current occupancy after a heartbeat remains uncertain to the router. Future walks, closures and pick service drawn in the manifest are hidden from the policy. For real telemetry, the same contract would carry uncertainty and provenance, and may have only zone-level visibility.

### Reservation semantics

An accepted route creates one soft commitment for a picker’s route to the next assigned stop. It holds projected **arrival at the gate queue** for the first edge and a bounded suffix. The simulator advances one edge, then atomically replaces the remaining projection on the next accepted junction decision. The forecast does not allocate real capacity or give its owner priority.

| Rule | v1 behaviour |
|---|---|
| Identity | Use `(run_id, picker_id, route_version)` for the plan and a unique move token per projected edge. Real admitted moves carry the token issued for their edge |
| Visibility | Publish accepted slots before the next same-timestamp decision. A recommendation awaiting acceptance has no published slots |
| Projection | Use the selected candidate’s per-edge queue arrival ETA. Store slots at most 60 s ahead of acceptance. An omitted later slot has no queue influence |
| Lifetime | A slot is valid until `eta_ms + 8,000`, using an exclusive upper bound. On a small delay within grace, evaluate the intent at `max(eta_ms, now_ms)` |
| Renewal | At next junction, acknowledge the completed move. On a new acceptance, atomically replace the old plan’s residual slots with the new version. Exclude the requesting picker’s own slots during scoring |
| Removal | Expire by version, clear on decline, hold, timeout, target arrival, invalidation or withdrawal, and log the reason. A duplicate message must have no extra effect |
| Double-counting | A delivered active or queued token covers that same forecast slot. Skip covered slots before forecasting. A junction acknowledgement removes the fulfilled slot even if the observation has not yet arrived. With no fresh telemetry the router takes its fallback |
| Conflicting intents | Simulate conflicting slots in ETA order. At the same estimated arrival, earlier accepted commitments are ahead of the hypothetical candidate. Actual arrival order still governs the gate |

For an accepted plan, forecast entries beyond the next actual move are estimates. A previous snapshot can intentionally disagree with newer ground truth. Keep the snapshot version, forecast version and observed age in the trace so the reviewer can tell which evidence the router used.

## 7. Routing and trail learning

### Shared graph search

For each decision, take a read-only context. Build a view of directed edges permitted under the latest topology revision. Warm-start free-flow distances to the target with reverse Dijkstra, keyed by map version, closure revision, target and nominal speed. Treat a target at the current node as a service transition. If the target is unreachable, return `NO_PERMITTED_PATH` before sampling.

Let `base_ms(edge) = ceil(1000 × length_mm / speed_mm_per_s)`. Compute the shortest-distance path on the same open graph for the static policy, fallback and comparison in the inspector. Both shortest-path routines prefer shorter distance on time ties, then edge-ID order. A zero-length itinerary is valid only when already at target.

### Arrival-time queue estimator

Take one gate, the candidate’s arrival time `a` and a fresh decision snapshot at time `t`. The estimator works as a small virtual FIFO queue with as many server slots as the physical gate’s declared capacity.

1. Initialise a min-heap with a finish time per slot. Free slots are available at snapshot time. Occupied slots use their estimated finish times, bounded below by snapshot time.
2. Add visible waiters in the reported FIFO order. For each waiter, pop the earliest available slot, schedule service starting at the later of the slot’s availability and the snapshot time, and push its finish time.
3. In forecast-enabled policies, add matching reservations from other pickers using §6. Match by physical gate so opposite directed edges can contend. Sort effective arrivals by ETA and acceptance sequence. Process commitments with effective arrival up to and including `a`. For each one, place it on the earliest available slot no earlier than its effective arrival.
4. The candidate can start at `max(a, earliest_slot_free)`. Its expected delay is that start time minus `a`. Continue the candidate path at `start + base_ms(edge)`.
5. Use a local copy of gate schedule state. Candidate scoring never writes forecast or physical state. A capacity rule can still stop the actual trolley on arrival.

For the live comparator, use steps 1, 2, 4 and 5 with the same nominal durations and snapshot. In time-seed search, first flatten each edge’s weight using a hypothetical arrival at `t`. In full candidate scoring, advance the hypothetical time edge by edge, starting from `t`. This distinction lets the search consider a route whose downstream gate clears before the picker reaches it. It also helps avoid counting the same moment of congestion at every downstream edge. Initial search weights can be memoized within a decision. Build each candidate estimate against the same observed state and accepted intents. The estimate includes waiting and walking to the next stop. Pick service is identical for this decision’s target and therefore enters the operational simulation after arrival.

A loop-free candidate could theoretically revisit a shared gate through different edges on another map. For the submitted topology, shared reverse edges have the same endpoints, so a loop-free path uses each such gate at most once. If expanding the map beyond that property, account for a candidate’s own prior virtual gate uses or forbid repeated gates.

### SwarmFlow decision

1. Seed the candidate set with the frozen-weight shortest-time path. Include the current viable route suffix if one exists. For audit and consistent comparison, also include the permitted shortest-distance path.
2. Launch exactly 24 virtual ant attempts. Starting at the junction, each attempt chooses an outgoing eligible edge and never revisits a node. Restrict to successors with a finite open-graph free-flow lower bound. Stop on target, dead end, or `min(node_count − 1, 24)` hops. Drop incomplete attempts and deduplicate completed edge-ID sequences.
3. At the ant’s projected arrival at the current node, assign an eligible edge weight as below. Sort edges by ID before drawing. Sample once per step from the normalised weights and advance the ant time by the estimated wait and walk.
4. Rescore the completed candidates using arrival-time forecasts. Choose lowest predicted arrival time. On exact integer-time ties, keep the current viable suffix when present. Otherwise use shorter distance and then lexicographically smaller edge-ID sequence.
5. Emit the recommended path, first edge, ETA breakdown and reason. If the picker accepts, expose its projections and stage only the first move. Record the observations, commitment IDs, trails and candidate ranks used. If no ant reaches the target, the deterministic seed still supplies a viable path.

```text
weight(edge, target, arrival) =
    trail(edge, target)
    / max(1 ms, estimated_edge_ms(edge, arrival) + remaining_free_flow_ms(edge.to, target))
```

A positive trail floor gives alternatives a chance to be explored. The trail influences **which routes the ant attempts discover**. Final ranking uses the arrival estimate. A highly reinforced path can lose when a queue or later reservation makes it slower. The sampler does not send workers on exploratory paths simply to collect data.

### Trail update rule

Maintain trail scores by **directed edge and next target**. The target includes PACK for return trips. Each directed edge has its own score even when two edges share one gate.

| Parameter | Initial proposal |
|---|---:|
| Initial score `tau_initial` | 1.0 |
| Floor `tau_floor` | 0.2 |
| Upper bound `tau_max` | 4.0 |
| Half-life | 60 simulated seconds |
| Reward scale | 1.0 |
| Attempts per decision | 24 |
| Route decision response deadline in interactive fixtures | 5 simulated seconds |

Apply evaporation lazily at the current simulation time using the last materialised score and timestamp. An unseen trail behaves as a score initialised at time zero. Decay applies continuously in simulated time, including between events. Only visible, completed traversals reinforce memory. The wait component uses the elapsed time from physical queue arrival to the exit. A deduplication key ensures that one observed passage deposits once. Cancelled, unobserved and hypothetical ant traversals add no reward.

```text
decayed = tau_floor + (previous_tau - tau_floor) * 2^(-elapsed_ms / half_life_ms)
observed_ms = exit_ms - queue_arrival_ms
reward = min(1.0, base_ms / max(base_ms, observed_ms))
updated = clamp(decayed + reward_scale * reward, tau_floor, tau_max)
```

Store the update at delivery time and process a delivery’s outcomes in exit-time and event-ID order. Scores reset at the start of each run. Export a timeline for the inspected edge and target, including sample count, elapsed time, reward and score. Exposure and saturation can bias learning toward popular routes, so inspect the number of decisions in which trails actually change candidate discovery, alongside final operational results.

### Policy specifications

| Policy ID | Candidate search and selection | Adaptive information |
|---|---|---|
| `static` | Dijkstra by length on permitted edges. Use stable edge-ID ties | Authoritative topology and nominal walking speed only |
| `live_queue` | Freeze live queue-aware weights at the decision time to obtain a time seed. Rescore that seed, the static route and an open current suffix with arrival-time live queue estimates | Same latest observed gates, with no prospective commitments or trail weighting |
| `ant_trails` | Bounded ant walks with trail weights and free-flow heuristic. Include static and any viable current suffix. Rank by sum of `base_ms × tau_initial / max(tau_floor, tau)` over the path, stable ties as in SwarmFlow. Label this value a historical route score | Passage outcomes and shared closure/freshness rules. This is the team’s online ant-style comparator inspired by ant-system literature |
| `swarm` | Frozen-weight time seed, static seed, feasible current suffix and 24 trail-weighted walks. Rescore by arrival-time queue plus commitment ETA | Latest observations, accepted projections and destination-specific trail memory |
| `swarm_no_trail` | Same seeds, number of attempts, estimation, eligibility, ranking and RNG derivation as `swarm`. Substitute `1.0` for every trail lookup | Latest observations and accepted projections |

All policies have the same exogenous inputs, physical gates, permitted directions, closures, observation availability and picker response rules. They are allowed different uses of the available signals by definition. Actual queues differ when policies make different decisions. Each comparator earns its own operational outcome. Use the same ablation sampling draws at corresponding decision keys. Closed-loop outcomes can diverge after a different route, which is part of the test. For an isolated explanation of one choice, replay a saved decision context twice with and without trail weights and compare candidates and scores.

**What the novelty can prove.** Trail weighting can improve search within the bounded budget when the seed and purely heuristic sampling miss a promising route. If both modes discover the same best route under the same estimator, there is no extra gain from weights on that decision. Reserve an optional offline diagnostic that exhaustively enumerates loop-free paths on the tiny fork fixture. It measures missed-candidate error against the same forecast objective. A deterministic earliest-arrival search may also be a practical alternative for this small map if its FIFO assumptions hold. Start with the simpler policy for a future pilot if the measurements justify it.

### Nature lens and its limits

Argentine ants can reinforce frequently travelled branches. A shorter trip can return reinforcement sooner, while evaporation weakens old trails. SwarmFlow borrows the feedback, evaporation and probabilistic search. Recent observed fast passages reward a directed route toward an assigned stop. Slow passages reward it less, and old evidence fades. Virtual ants explore weak branches so the earlier pattern can be superseded. [P1 pp. 3–4, R3, R4]

The picker chooses whether to accept the advice. The simulator enforces one-way traffic, closures, capacity and FIFO access regardless of scores. Commitments forecast expected demand. A bounded probabilistic search makes no claim of global optimality or a universal warehouse throughput improvement.

## 8. Worked routing cases

### When a permitted detour pays

Construct the fork with the direct edge from J to T at 24 m and a parallel path of 6 m + 24 m + 6 m. Capacity on the direct route is one. Use a 1 m/s trolley and a separate upstream occupant or an observation fixture to produce the indicated remaining time. Audit all estimates in milliseconds and display seconds.

| Fresh observation at J | Direct ETA | Bypass ETA | Expected choice |
|---|---:|---:|---|
| Empty direct and empty bypass | 24 s | 36 s | Direct |
| Direct slot busy for 5 more seconds | 29 s | 36 s | Direct |
| Direct slot busy for 12 more seconds | 36 s | 36 s | Keep existing permitted route on tie, otherwise prefer shorter distance |
| Direct slot busy for 20 more seconds | 44 s | 36 s | Bypass, estimated saving 8 s |
| Direct closed | Ineligible | 36 s | Bypass |
| Both routes closed and no other route exists | Ineligible | Ineligible | Hold and alert |

This is a deterministic mechanism check using the design assumptions from the proposal. Results in the normal and stress scenario table must come from the end-to-end benchmark. [P1 pp. 2–3]

### Why expected arrivals can matter

A current snapshot shows direct and bypass gates open and empty. A previous picker in the same decision phase has accepted the 24 m direct edge, with expected queue arrival now. Its real gate request will run in the next phase after the decisions. The next picker sees the same snapshot. Live queue-aware predicts 24 s direct. With the earlier commitment, SwarmFlow predicts 24 s waiting plus 24 s walking, so an empty 36 s bypass wins. Once the earlier picker is recorded in a fresh snapshot, the forecast uses that observed token and omits the duplicate reservation. The worked case uses the gate-arrival tie rule and two virtual trolleys.

### What to show about trails

In the same fork, replay a completed 24 m passage with 20 s queued, then replay a different unqueued 24 m passage. Their rewards are approximately 0.545 and 1.000. Starting both illustrative scores at 1.0 at delivery, their updated values are 1.545 and 2.000. After 60 s without observations they move toward 0.2, becoming about 0.873 and 1.100. In the inspector, show how those scores change sampling weights for the same saved decision context. Use a seed fixed for the scripted demonstration and show both output ranks. A changed sampling weight can be demonstrated even if the winning route stays the same.

## 9. Contracts and repository

### Core contracts

Use frozen dataclasses at policy boundaries and explicit JSON serialisation. Integer fields use their unit in the name. Use stable identifiers and canonical ordering wherever sets would otherwise have arbitrary iteration order.

| Contract | Required fields |
|---|---|
| `ZoneMap` | Schema version, map ID, graph digest, node IDs and coordinates, directed edge IDs and endpoints, length in mm, gate ID, gate capacity, pick-point IDs and packing ID |
| `WorkloadManifest` | Schema version, scenario, workload seed, map digest, picker IDs/speeds, order releases, ownership, fixed line sequence and service durations, scripted closure/reopen and response events, initial gate conditions for scripted cases, snapshot delivery schedule parameters, watchdog |
| `RunConfig` | Policy ID, algorithm parameters, routing seed, run and schema versions, source commit and tested runtime versions at export |
| `DecisionContext` | Stable request ID, timestamp, picker ID, current node, target node, allowed edges and topology revision, active route suffix, repeated-junction fallback flag, visible snapshot ID/timestamp, optional policy-owned trail and reservation views |
| `Decision` | Decision ID, order/line context, route edges, first edge, forecast or historical-score kind, primary reason code, ETA breakdown if applicable, observation age, candidate records and policy/config version |
| `ForecastSlot` | Route version, move token, picker and target, directed edge and gate, ETA to gate, expected duration, expiry time and acceptance sequence |
| `RunResult` | Canonical run ID, workload/config digests, terminal status, typed event stream, order summaries, decisions, invariant report and aggregate metrics |

The CLI and dashboard share the following workload, simulation and export functions.

```python
def generate_workload(
    zone: ZoneMap, scenario: ScenarioConfig, seed: int
) -> WorkloadManifest: ...
def run_wave(
    zone: ZoneMap, manifest: WorkloadManifest, config: RunConfig
) -> RunResult: ...
def compare_wave(
    zone: ZoneMap, manifest: WorkloadManifest, configs: tuple[RunConfig, ...]
) -> PairedResult: ...
def write_evidence(result: RunResult | PairedResult, destination: Path) -> None: ...
def build_evidence_zip(result: RunResult | PairedResult) -> bytes: ...
```

### Trace and exports

Use `{schema_version, run_id, seq, t_ms, type, payload}` as the event envelope. Required event families are:

- Order release, dispatch, service start/complete and order return.
- Decision request, candidate evaluation, recommendation, response and hold alert.
- Reservation add, replace, expiry and removal.
- Gate request, queue, admission, exit, queued cancellation, closure and reopen.
- Snapshot delivered, snapshot suppressed and passage delivered.
- Trail update, stale fallback and run termination.

Include picker, order, target, edge or gate identifiers where needed to join events. `decisions.jsonl` contains recommendations and holds from the canonical event stream. The recommendation's ordered candidates carry the edge path, predicted arrival or historical score, reasons, queue delay, commitment contributors and rank where applicable. Recommendations that sampled virtual walks include optional `sampling` counts for `attempted`, `completed` and `added_paths`. The [routing study](contributions/Routing-research.md) explains how to interpret them.

The following abbreviated example illustrates the envelope. Use the [replay command](contributions/D-evaluation.md#decisions-to-inspect) to inspect measured events and the full candidate records.

```json
{"schema_version":1,"run_id":"fork-example","seq":19,"t_ms":100000,"type":"RECOMMEND","payload":{"decision_id":"d-002","picker_id":"P02","node_id":"J","target_id":"T","policy":"swarm","reason":"EXPECTED_ARRIVAL_CONFLICT","observation_age_ms":0,"chosen_edge_ids":["j-east","east-north","north-t"],"predicted_route_ms":36000,"static_route_predicted_ms":48000}}
```

The record illustrates the schema and represents a worked example. Optional reason codes include `DIRECT_FASTEST`, `VISIBLE_QUEUE_DETOUR`, `EXPECTED_ARRIVAL_CONFLICT`, `CLOSURE_DETOUR`, `KEPT_ROUTE_ON_TIE`, `STALE_STATIC_FALLBACK` and `NO_PERMITTED_PATH`. An estimate reason must be supported by its breakdown. If closure alone removed the alternate, show the excluded edge and omit an invented saving.

| Export | Contents |
|---|---|
| `manifest.json`, `zone_map.json` and `config.json` | Exact workloads, map and resolved configuration, with digests and synthetic provenance |
| `events.jsonl` and `decisions.jsonl` | Actual replay events and candidate evidence |
| `orders.csv` | Release, dispatch, completion, queue wait, hold, distance and status per assigned order |
| `metrics.csv` and `paired_summary.csv` | Per-policy raw KPIs and per-scenario aggregate comparisons, with failure and zero-baseline flags |
| `invariants.json` | Route, direction, capacity and order consistency assertions with offending event IDs |
| `run_metadata.json` | Source revision, runtime, config and workload hashes, canonical log hash and evidence notes |

### Repository layout and commands

```text
swarmflow/
  app.py
  requirements.txt
  requirements-dev.txt
  pyproject.toml
  README.md
  swarmflow/
    __init__.py
    domain.py
    fixtures.py
    simulator.py
    gates.py
    observations.py
    routing.py
    forecast.py
    trails.py
    policies.py
    metrics.py
    replay.py
    cli.py
  fixtures/
    warehouse_v1.json
    scenarios.json
    fork_demo.json
  tests/
    unit/
    integration/
  .github/
    workflows/
```

The command names below are implementation targets and become the documented public entry points at release.

```bash
python -m pip install -r requirements-dev.txt
python -m pytest
python -m swarmflow.cli run --scenario peak --seed 1001 --policy swarm --out runs/peak-1001
python -m swarmflow.cli replay --manifest runs/peak-1001/manifest.json --map runs/peak-1001/zone_map.json --config runs/peak-1001/config.json --out runs/peak-1001-repeat
python -m swarmflow.cli compare --scenario peak --seed 1001 --out runs/peak-1001-compare
python -m swarmflow.cli batch --suite heldout_v1 --out runs/heldout-v1
streamlit run app.py
```

For reproducibility, create workload and sampling seeds using explicit deterministic generators. Derive each ant RNG seed with SHA-256 of an unambiguous tuple containing the manifest digest, routing seed, picker ID, decision ordinal and ant index. Exclude policy ID from this seed derivation to share random draws where the two swarm modes match. Pin the Python/dependency environment. Sort output deterministically, omit wall-clock timestamps from canonical event files, and hash UTF-8 canonical JSONL with a fixed newline. Preserve canonical event order independently of browser play speed, input navigation, benchmark parallelism and UI refresh. Record optional runtime metadata separately from replay events. Same manifest, policy, config and implementation/runtime versions must reproduce the event hash.

## 10. Reviewer experience

### Primary workflow

1. Open the hosted app. The header shows the zone, the synthetic-data label and a one-sentence description of the decision.
2. Go to **Run & replay**, select Normal, Peak, Closure, Sparse, or the worked fork, and choose a seed. A **Run comparison** button executes the selected policies. Offer static, live and SwarmFlow by default, with all five available.
3. Pause, step to the next event or seek to a timestamp. The map highlights the selected picker, closed edges, queued gate, target and selected route. Clicking a picker or a decision row selects the same trace entry. Choose a timeslot without re-running the simulation.
4. Inspect **Why this route?** See the active snapshot time, accepted arrivals, route direction, candidate walk and wait by edge, total ETA, and the outcome once the trolley is simulated. Switch between policies for the same manifest, synchronised on simulated time. Offer a decision list by picker and target so comparable decisions can be found even when times differ.
5. Open **Benchmark results** for normal and stress summaries, raw per-seed rows, failure status and KPI targets. Download the evidence for this live run or the separately labelled precomputed held-out batch.

| Screen element | Content and interaction |
|---|---|
| Decision fork | Show move arrows and explain current location, selection and next pick. Different line styles and labels distinguish chosen, alternative and closed paths. Keep gate counts accessible in text |
| Candidate table | Predicted walk, queue wait, total travel time and selected status. For ant-style mode show the historical score in its own labelled column. Use a visible unavailable label where ETA is absent |
| Forecast detail | Which observed queue entry or earlier expected arrival formed a delay. Indicate age and whether the gate is shared by both directions |
| Trail detail | One directed edge and target, with a small score series or before/after table. Show real sample count, decay and the candidate-generation effect |
| Exceptions | Show **Route unavailable**, **Queue data stale**, or **Recommendation declined** with the appropriate action or fallback. Use a close/reopen scenario control or predefined event, and keep manual actions in the run manifest |
| Exports | Download CSV metrics and a ZIP with manifest, event and decision logs. Show a short run reference derived from the inputs |

The Streamlit page loads a bounded configuration and shows a runnable fork and full zone. Use session state for current controls and playback position. Reconstruct map snapshots from the trace using periodic in-memory checkpoints if needed. Mark a recommendation as advisory and display the difference between forecasted gate wait and measured queue wait. For the public demo, constrain seeds to an integer range, policy count, run duration and concurrency at the app boundary. Avoid writing arbitrary user-provided paths or loading remote pickled data.

Before recording, test the slowest default case from a fresh browser and record the time observed. An internal target is a completed five-policy, one-wave comparison within 15 seconds on the demo machine, excluding cold startup. Measure decision latency separately for diagnosis. Optimise by indexing shared gates, reusing lower bounds by topology revision and avoiding unnecessary render redraws. Batch runs execute from CLI and can be parallelised by seed after reproducibility is verified. Browser playback and export consume completed immutable results. Add a deliberate user-triggered acceptance control if the basic runner is already reliable. A scripted decline scenario with a visible response is the minimum evidence for that branch.

## 11. Evaluation and acceptance tests

### Pre-registered evaluation

1. Use development workload seeds `101–106` for implementation and parameters. Version and commit map, scenario generator, test definitions, policies and config before claiming held-out results.
2. Create workload manifests for seeds `1001–1020` in each of the four benchmark scenarios. Each manifest replays through all five policies for **400 planned runs**. Freeze routing randomness and parameter values. Store the actual manifest digests alongside the results.
3. Run the smoke fixtures and invariant checks, then the held-out suite. Every policy starts with equal cold trail scores and no other policy’s reservations. Within a wave, later decisions can learn from earlier passages.
4. Validate full orders and safety invariants before comparing KPI results. Keep all problematic seeds in the report with statuses. If a code defect requires a correction after the first suite, disclose the change and rerun all policy/seed pairs under one new frozen revision. Any tuning informed by those results requires a new held-out seed block for confirmatory claims.
5. Publish absolute baseline and candidate values, per-seed paired differences, medians and min–max range, plus completion counts. Show normal, peak, disruption and sparse separately. Keep the released manifest with the test inputs and exact CLI command.

Treat the benchmark as repeated conditions within a synthetic model. It can test behaviour and verify the implementation. For any field-impact claim, collect warehouse observations independently. A supervised analogue with a taped mock fork can validate traversal and wait semantics if the team measures it and records conditions. Keep such observations separate from the 400 runs and label the provenance.

### Operational KPI definitions

Use **B** for the paired static baseline on the same manifest and seed. Time metrics are in seconds when displayed. Include both outbound and return travel and all three service steps within the order-cycle window.

| KPI | Computation per completed wave | Proposed peak target relative to static | Interpretation |
|---|---|---:|---|
| Pick cycle time | Mean of `return_time − dispatch_time` over completed orders | ≤ 0.85B | Captures operational time after dispatch, including waiting, walking, picking and hold |
| Congestion wait | Sum of gate queue intervals during dispatched orders divided by completed order count | ≤ 0.80B | Includes queued time up to admission or closure cancellation. Separate closure hold outside the queue |
| Throughput | Completed orders divided by hours from first order release to final order return | ≥ 1.10B | Includes idle gaps and drain time with the same release schedule |
| Walking distance | Total actual travelled metres divided by completed order count | ≤ 1.05B | A guardrail against excessive detouring |

All four thresholds are Round 1 hypotheses. Apply the threshold to the median of applicable paired peak ratios, and expose how many individual seeds met it. For a zero baseline, show the absolute delta and flag the ratio as undefined. A reported percentage uses paired results and states the number of valid pairs contributing. An incomplete wave or a violation fails the operational comparison, even if an apparent partial throughput number is high. Display incomplete waves and their diagnostics, and report the planned and achieved denominators. A run with all orders completed and no queue has a genuine zero congestion metric.

Report two complementary views. For an operations reader, show candidate minus baseline in original units for each seed, with metric direction labelled. For the headline, show percentage change only when the baseline supports it and label the comparison. Display medians and range across seeds without collapsing absolute run values or implying real savings.

### Diagnostic evidence and release gates

| Check | Expected outcome |
|---|---|
| Static hand check | On the fork, choose 24 m where permitted. Force the 36 m path after closing direct. Hold when all routes close |
| Gate capacity and opposing directions | At most one trolley on a shared narrow gate, including opposite requests. Requests release FIFO. Separate lanes only where the map defines them |
| Timestamp ordering | An exit and close at the same time cannot admit into the closed segment. New same-time intents are visible in picker-ID order |
| Forecast math | Test current occupants, zero wait, multiple slots, blocked intervals, an earlier future arrival, a later arrival that should be ignored, exact ETA tie and suppression of a covered reservation |
| Trail learning | A slower observed traversal earns smaller reinforcement. Floor and cap hold, and elapsed time decays influence. Different directions and targets remain independent. Duplicate outcome is applied once |
| Valid candidates | Every sampled path is loop-free and permitted. The deterministic seed survives zero successful ant attempts. Keep a legal current suffix on ETA ties |
| Repeated junction | Force consecutive replans to propose a backtrack. Confirm the picker reaches the target via the shared static fallback or holds for a genuine disconnection |
| Staleness | Freshness differs at 1,499 ms and 1,500 ms. A dropped update and outcome are unavailable to all adaptive policies. Authoritative closures still take effect. Fresh data restores queue-based selection |
| Reservation lifecycle | Accept publishes, a new route replaces, expiry removes, and decline or invalidation clears. Repeated delivery is idempotent. Earlier soft intent cannot admit through a physical gate |
| Closure and recovery | Already admitted traversal drains in the dedicated fixture. A pending entry cancels with logged wait, no closed edge is newly entered, reopening retries a held picker |
| Fairness | Compare manifests by digest, verify all policies keep the same releases, ownership, service durations and sequence, and confirm no policy reads future events |
| Reproducibility | Canonical log SHA-256 matches across repeated CLI runs and the corresponding UI-triggered run with the same fixture and config |
| Final event invariants | Each dispatched order completes once or has a terminal failure status. No duplicate passage, negative duration, invalid direction, over-capacity event, unreported unfinished order or replan while traversing |
| Serving the demo | Signed-out browser opens the prototype, runs one scenario, shows a true trace and downloads evidence. The video shows the full prototype flow in case the live host is unavailable |

Also report counts of attempted and successful alternate walks, distinct complete alternatives, decisions where trail ablation changes the winner in a controlled context, detours, stale fallbacks, queued cancellations and holds. These counts explain outcomes without adding headline KPIs. Use the normal run to examine added walking without much congestion, the peak run for the main hypothesis and the exception runs for predictable fallback and recovery.

**Success for the competition build** requires a runnable, reproducible decision loop and an honest result for every planned test. Meeting the proposal’s peak KPI targets is a result to measure. A favourable pilot recommendation requires acceptable walking distance and a useful improvement against the live comparator. Claim a separate contribution from trail memory only when the ablation supports it. If the full policy loses to a simpler one, show where and why with one or two traces.

## 12. Four-person delivery plan

Use four owner slots until CyberPirates assigns names. Share one repository and agree the contracts in §9 before coding the policy and UI in parallel. Each owner reviews an adjacent boundary and adds acceptance evidence for their own output.

| Owner | Primary ownership | First handoff | Done when |
|---|---|---|---|
| A · Simulation and integration | Map, workload manifests, clock, gate resources, picker lifecycle and closure/recovery | Gives B a decision context and timestamp phases, C a stable sample trace, D fixed event schemas and fixture generator | Static wave runs end to end, physically valid, repeated from the same manifest |
| B · Routing and biomimicry | Graph search, live comparator, forecast, commitment rules, ant routing and trail ablation | Gives A pure policy interface and transition rules, C reason codes and candidate detail, D policy flags and freeze config | Five policies pass fork, path, trail and reservation checks |
| C · Reviewer experience and deployment | Streamlit controls, map, decision evidence, replay, exports presentation and hosting | Builds against A’s sample trace and swaps to real results when the engine is ready | Signed-out reviewer runs a real scenario, inspects a junction and downloads evidence |
| D · Evaluation and submission | KPI reducers, paired runner, invariant audit, experiment record, report coordination and video evidence | Supplies test fixtures, dataset provenance, scenario IDs and expected smoke outputs | Suite and report agree, artefacts are reproducible, and folder checks are complete |

| Sri Lanka planning dates | Milestone and merge condition |
|---|---|
| **3–4 Dec** | Freeze v1 contracts, map geometry, demo fork, reference list and issue ownership. Merge a runnable skeleton with a smoke fixture and stub-free static path calculation |
| **5–6 Dec** | Gate queues, closures and static replay integrated. Live queue-aware policy consumes observed state. UI can replay the same typed trace. Begin hosting smoke test |
| **7–8 Dec** | Merge commitment forecast, trail updates, ant policy and no-trail path. Verify same-time ordering, stale fallback, decline and disconnected hold on scripted cases |
| **9–10 Dec** | End-to-end hosted alpha, CSV/ZIP exports, decision inspector, all benchmark scenarios. Run development seeds. Fix reproducibility or trace-contract issues and freeze the evaluation revision |
| **11–12 Dec** | Execute and audit the held-out suite, produce evidence tables, choose one explanatory decision and one exception from actual traces, draft technical report |
| **13 Dec** | Record demo, finalise report and README, rehearse a signed-out walkthrough, and check the folder and video from a second device or independent session |
| **14 Dec** | Use as recovery buffer. Team target is submission by 8:00 p.m. Sri Lanka time. Verify the exact deadline display and receipt in the official portal |

The official development window in the Round 2 brief is 1–14 December. The schedule assigns the remaining work from 3 December. If the team already has part of the engine, finish the contract and acceptance check and bring integration forward.

### Practical merge sequence

- Merge the event/dataclass contracts and the fixture IDs first. Name schema-changing PRs with the affected outputs and review them with A and D.
- Keep routing from importing private simulator state. Have B supply deterministic policy unit tests and A supply the integration fixture that drives them.
- Let C start from one captured canonical trace and produce replay-driven views before every algorithm ships. Switch to live `run_wave` via the agreed interface.
- D verifies output after each integration, runs the development suite on candidate builds and stores the release manifest with its revision.
- Use small PRs and one short daily end-to-end check. Freeze the final tag used for hosting, CLI output, README and recording so reviewers see consistent results.

The longest dependency is **shared contracts → static and physical gate loop → adaptive routing → full replay → paired results → report and video**. Hosting smoke tests, the UI shell, the held-out runner and evidence documentation can happen alongside the core implementation. A missed milestone should narrow presentation features before cutting the mechanism or fairness checks.

## 13. Submission and demo

### Official package

Put these three items in one Google Drive folder, set to **Anyone with the link can view**, and submit that folder URL through the official portal. Use the portal’s displayed naming and deadline requirements. [C1 pp. 2, 4–6]

| Required item | Final content |
|---|---|
| Technical report | One PDF, up to 5 pages excluding references. Use the six required sections and carry in actual measured results |
| Working prototype | One browser-accessible link and a short README with the link, demo steps and any necessary login details. Provide a runnable source or project package if hosted access fails, and show the local prototype fully in the video |
| Demo video | One screen recording with voice, up to 5 minutes, uploaded as a video file. Include the actual app running and baseline and exception evidence |

The brief says reviewers start with the report and video. The link confirms the application works, and review should not depend on installing packages. Include the CLI and reproduction instructions for inspection and internal verification. Keep demo logins unnecessary where possible. Verify signed-out access to the folder, video, source package where supplied and prototype. Save submission acknowledgement with the team.

### Five-page report layout

| Page | Required content |
|---|---|
| 1 | **Problem and validation.** The picker-blocking example, affected roles, evidence since Round 1 and the testable break-even for a permitted bypass |
| 2 | **Solution and architecture** plus **Nature lens.** One component diagram, a junction decision flow in prose, ant principle and hard gate boundary. Give a concise justification for Python, simulation and using a simpler router where measurements support it |
| 3 | **Prototype and testing.** Actual screenshots or trace excerpts, manifest and test methods, normal/peak baseline table and one disruption or sparse-data trace |
| 4 | **Feasibility and impact.** Four KPI definitions, baseline and targets, observed values and assumptions, five-model table and pilot economics caveats |
| 5 | Finish **Prototype and testing** limitations if needed and provide **Disclosures and references** coverage. State member roles, dataset provenance, libraries/tools, AI use and a privacy note. Full references can follow |

### Suggested 4 min 50 s video cut

| Time | What to show |
|---|---|
| 0:00–0:35 | Two pickers, one narrow aisle and an available bypass. State the decision and effect on picker and shift lead |
| 0:35–1:00 | Explain active queue, accepted arrivals and fading trail memory with the architecture diagram and one observed trace |
| 1:00–2:30 | Open the app, run the selected fixture, play the actual events, inspect one candidate ETA, and show how the gate enforces entry. Show an accepted intent or meaningful trail trace |
| 2:30–3:20 | Run or replay a closure or sparse-data moment. Show the path changing, the hold, or the fallback and recovery |
| 3:20–4:20 | Show measured normal and peak data, static and live comparator, plus the ablation outcome. State the synthetic status, number of seeds and limitations |
| 4:20–4:50 | Explain one-zone pilot needs, show or read out the prototype link location and manifest export, and close |

Use a scripted fork for a reliable explanation and a held-out trace for performance claims. In results discussion, use denominators and numbers from the actual exported run. Reserve time to prove that the app’s run button drives the real engine.

## 14. Pilot and future architecture

### A credible one-zone pilot

1. Start with a manual zone where a safe, site-approved bypass exists. The operations lead confirms distances, one-way restrictions, pick bay locations, and alternate routes.
2. Use read-only order and location exports. Map warehouse location codes to graph nodes. Compare a few expected routes with supervisors and use anonymised gate-entry and exit counts to estimate validity of the observed queue model.
3. Record a peak and quiet period using aggregate arrival, entry, wait and exit times. Calculate how often the direct-route queue exceeds the detour time. Preserve the source, period and sampling restrictions.
4. Run recommendations in shadow mode, with the shift lead comparing advice and actual routing before any worker-facing deployment. If observation data is too coarse to support aisle advice, use approved static guidance or a zone-level view.
5. Trial advisory routing with opt-out and existing site safety procedures. Measure waits, distance and cycle time with a paired or crossover design approved by the site. Check worker feedback, late orders and realised operational value before expanding.

### Production-oriented interfaces after the prototype

| Future component | Design from the prototype |
|---|---|
| WMS import | Read-only batch adapter for orders, releases and location master. Validate schema/version, dedupe source IDs and quarantine unknown location mappings. Let the WMS own the assignment |
| Observations | Ingest barcode, entry/exit counts or supervisor events through a separate adapter. Record source and observation age. Sparse zone scans justify only zone-level facts |
| Operator controls | Authorised closure editor with versioned changes and audit events. Approved static route list remains available. Blocked passages can be reported by workers |
| Routing service | Partition by zone, use one authority for the observed state and commitment order per zone, and keep versioned configuration. Add durable event history only when deployment needs it |
| Worker surface | Mobile-friendly advisory path and explanation with accept, decline or stop-and-report. Use temporary trolley or session IDs and avoid worker ranking |
| Pilot data safeguards | Publish aggregated operational measures, restrict supervisor edit access and set a documented log-retention window with the site before collecting data |

Capacity and closure enforcement in this prototype are simulation guarantees. A real rollout depends on safe floor markings, trained operators, known restrictions and a reliable observation method. Simple route guidance remains available when the system cannot estimate current flow.

### Five-model snapshot

| Model | Proposed pilot approach |
|---|---|
| Technical | Reproduce one warehouse zone offline, approve a map with a bypass and a valid overlay, then add read-only WMS/file inputs and measured observations |
| Operational | A shift lead approves closures and route guidance. Pickers can decline, report a blocked route and use the existing floor procedure |
| Financial | Round 1 illustrative assumptions give LKR 20,000 setup and LKR 3,000 monthly support on existing hardware. At 200 orders/day, 24 days/month and 15 seconds less per order, 20 hours/month are released. At LKR 500/hour, estimated net capacity value is LKR 7,000/month, with about 2.9 months of setup payback. Six released hours per month covers assumed support before setup. Cash savings require realised reductions such as avoided overtime. [P1 p. 7] |
| Business | Operations manager sponsors a one-zone trial, identifies the relevant backlog or overtime bottleneck and funds expansion only after local validation |
| Risk and sustainability | Route advice respects known closure rules and can be declined. Use anonymous session IDs and aggregate data. Time and walking distance measure model outcomes. Energy and emissions need separate evidence. The retrofit aligns with the resource-efficiency intent of SDG 9.4. [P1 p. 7, R7] |

### Known model limits

- One layout, simple release/service assumptions and four simulated pickers cannot establish effects across industrial sites.
- Trolleys queue off the gate resource. The model omits junction spillback, picker interaction at shelves and physical safety validation.
- Nominal traversal and observed remaining times are more reliable in the simulation than in a warehouse using inconsistent scans.
- Route quality is bounded by candidate search, modelled capacity and forecast quality. Future noncommitted arrivals and interventions introduce error.
- Shorter cycle time may have little effect on throughput under light releases. Higher throughput and lower loaded time may not translate directly to labour savings.
- With few comparable passages per edge and target, trail memory can be sparse. Results from the live comparator and ablation determine whether its maintenance cost is justified.

## 15. Sources and disclosures

### Competition and team sources

- **C0.** Rotaract Club of University of Moratuwa, *NEXUS 2026 Ideathon Round 1 Problem Statement, Intelligent & Digital Warehouse Innovation Challenge*, supplied PDF, pp. 3–10.
- **C1.** Rotaract Club of University of Moratuwa, *NEXUS 2026 Ideathon Round 2 Brief, Develop: Build & Validate Your Solution*, supplied PDF, pp. 2–9.
- **P1.** CyberPirates, *SwarmFlow, Congestion-aware routing for manual warehouse picking*, shortlisted Round 1 proposal, supplied PDF, pp. 1–8.

### Research and documentation

- **R1.** De Koster, R., Le-Duc, T. and Roodbergen, K. J. (2007). *Design and control of warehouse order picking: A literature review*. European Journal of Operational Research, 182(2), 481–501. [Publisher DOI](https://doi.org/10.1016/j.ejor.2006.07.009)
- **R2.** Hong, S., Johnson, A. L. and Peters, B. A. (2012). *Batch picking in narrow-aisle order picking systems with consideration for picker blocking*. European Journal of Operational Research, 221(3), 557–570. [Publisher DOI](https://doi.org/10.1016/j.ejor.2012.03.045)
- **R3.** Goss, S., Aron, S., Deneubourg, J.-L. and Pasteels, J. M. (1989). *Self-organized shortcuts in the Argentine ant*. Naturwissenschaften, 76, 579–581. [Publisher DOI](https://doi.org/10.1007/BF00462870)
- **R4.** Dorigo, M., Maniezzo, V. and Colorni, A. (1996). *Ant system: Optimization by a colony of cooperating agents*. IEEE Transactions on Systems, Man, and Cybernetics, Part B, 26(1), 29–41. [Publisher DOI](https://doi.org/10.1109/3477.484436)
- **R5.** Streamlit. *Deploy your app on Community Cloud*. [Deployment documentation](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)
- **R6.** Streamlit. *App dependencies for your Community Cloud app*. [Dependency documentation](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies)
- **R7.** United Nations. *Sustainable Development Goal 9*, target 9.4. [UN Goal 9 documentation](https://www.un.org/sustainabledevelopment/infrastructure-industrialization/)

Declare ChatGPT/Codex assistance in synthesising the architecture and verifying references. For submission, add the exact datasets, tool and package versions, APIs, software licences, any AI-assisted implementation or writing, and each actual member’s contribution. The planned benchmark uses team-generated synthetic inputs. Register any later pilot evidence independently, with its measurement method and provenance.
