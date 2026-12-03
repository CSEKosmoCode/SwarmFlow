# SwarmFlow technical stack and implementation guide

**NEXUS 2026 Ideathon · Team CyberPirates · 3 December 2026**

Use this guide with *SwarmFlow Round 2 Implementation Architecture*. That document specifies the event model, routing algorithm, fixtures, benchmark and delivery milestones. This guide fixes the tools, software interfaces, local setup and deployment choices, and explains which operational requirement would justify adding each pilot service.

**Round 2 build.** Streamlit and Plotly for the reviewer frontend. Python 3.12 for the simulation and routing backend. Typed Python functions as the application API, plus a CLI for batch work. Use in-memory run state and versioned JSON, JSONL and CSV evidence. Show operational alerts in the dashboard. Deploy from GitHub to Streamlit Community Cloud and carry a local working build for the recording.

**Connected warehouse pilot.** Keep the Python routing engine. Add FastAPI over HTTPS when a WMS, handheld UI or sensor feed needs an independent application interface. Use managed PostgreSQL for shared, durable state, SQLAlchemy for transactions, Alembic for migrations and Resend for operator email if the site needs it. The dashboard remains the immediate operational channel.

## Contents

1. [Stack at a glance](#1-stack-at-a-glance)
2. [Frontend implementation](#2-frontend-implementation)
3. [Backend and core interfaces](#3-backend-and-core-interfaces)
4. [Data storage and database](#4-data-storage-and-database)
5. [APIs and WMS integration](#5-apis-and-wms-integration)
6. [Alerts and email](#6-alerts-and-email)
7. [Developer setup and repository](#7-developer-setup-and-repository)
8. [Testing and performance](#8-testing-and-performance)
9. [Hosting and deployment](#9-hosting-and-deployment)
10. [Implementation handoffs](#10-implementation-handoffs)
11. [Interview defence](#11-interview-defence)
12. [References](#12-references)

## 1. Stack at a glance

| Layer | Round 2 choice | Connected pilot choice | Reason for this project |
|---|---|---|---|
| Frontend | Streamlit | Keep Streamlit for shift-lead analytics. Add React with TypeScript and Vite for the handheld view if the pilot needs a dedicated picker UI | Reviewers need an interactive simulator and trace inspector. Pickers in a real aisle need a much smaller, touch-friendly workflow |
| Charts and map | Plotly `graph_objects` | Reuse dashboard projections. Keep the handheld map limited to the current stop and next instruction | The zone is a directed graph in local metres. The important layers are direction, gate capacity, closures, route and picker state |
| Backend | Python 3.12 package using `heapq`, `dataclasses`, `random` and standard-library file formats | Same graph, routing, forecast and trail logic behind an HTTP adapter with real observations | Seeded experiments, explicit event order and one authoritative simulator provide auditable evidence |
| Backend API | Typed in-process Python functions and `argparse` CLI | FastAPI, Pydantic v2 request/response models, Uvicorn and OpenAPI | The demo runs in one process. A network API becomes useful once field devices and WMS adapters run separately |
| Working state | One isolated in-memory state object per run | A single writer for live decisions in each zone, with PostgreSQL for durable shared state | Gates, snapshots and forecast reservations need deterministic sequencing now and consistent concurrent control later |
| Persistent data | Versioned JSON, JSONL, CSV and ZIP | Managed PostgreSQL, SQLAlchemy 2, Psycopg 3 and Alembic. Private object storage for large trace archives if needed | Files reproduce a synthetic run. A live pilot needs transactional closure edits, concurrent device access and an audit trail |
| Warehouse integration | Team-generated fixtures behind an observation adapter | Read-only WMS CSV import first, HTTP event ingestion when the vendor can supply it | The approved proposal assumes an older WMS and inconsistent barcode use. Existing order assignment remains authoritative |
| Alerts and email | Persistent dashboard alert panel and downloadable evidence | Email notifications via Resend with an operator allowlist and transactional outbox | Holds need immediate visibility. Email fits asynchronous escalation and shift reports |
| Access | Public review app with synthetic data | Site identity provider using OpenID Connect and backend role/zone checks | Signed-out reviewers can run the competition demo. A real facility needs role separation and privacy |
| CI and tooling | GitHub, GitHub Actions, `pytest`, Ruff, `venv`, `pip` and `pip-tools` | Same tools. Add Docker Compose for local API and PostgreSQL integration | Four people share one reproducible environment and can review tests alongside code |
| Deployment | Streamlit Community Cloud, with local `streamlit run app.py` | Managed Linux container for the API and managed PostgreSQL in the site’s approved environment | Review access is simple now. A pilot needs controlled access, persistent services and independent releases |

```mermaid
flowchart TB
    B["Reviewer browser"] --> U["Streamlit and Plotly"]
    U --> C["Python application API"]
    H["Headless CLI"] --> C
    F["Versioned fixtures"] --> C
    C --> S["Simulation and routing"]
    S --> R["Trace and KPI result"]
    R --> U
    R --> X["Downloadable evidence"]
```

The browser controls replay and asks the server to run a case. Python executes the routing policy and produces evidence. Streamlit renders that evidence. The same seed, manifest and policy configuration should reproduce the same event digest via either entry point.

## 2. Frontend implementation

### Build the reviewer flow

| View | Widgets and visualisation | Content and backend connection |
|---|---|---|
| Run controls | `st.form`, scenario/seed selectors, policy multiselect and submit button | On submit, validate the scenario, generate one shared workload and call the compare function once |
| Map and replay | `st.plotly_chart`, timeline slider, previous/next event buttons and policy selector | Build a frame from ordered events at the selected step. Show directed aisle edges, shared gate occupancy, picker, next pick and route |
| Decision inspector | Picker and decision selectors, candidate table and reason panel | Read the selected decision by stable ID from the retained result. Display which observed waits and expected arrivals contributed |
| Trail inspector | Line chart or compact table filtered by directed edge and target | Show observed traversal outcomes, deposit, decay and sample count. Use the trace generated by the engine |
| KPI comparison | `st.dataframe` and optional bar chart | Compare same-workload policies by measured time, wait, throughput and distance. Clearly identify precomputed held-out summaries |
| Alerts and export | Persistent status region and `st.download_button` | Render hold and stale-data transitions from events. Download measured outputs and the run inputs for reproduction |

### UI state and replay

- Keep run results, selected policy, picker, decision ID and replay cursor in `st.session_state`. A run persists across widget reruns within its browser session. It can be lost when the session disconnects, so expose evidence downloads as soon as a run completes. [D1]
- Track the displayed result separately from form input. A seed edit without submission should leave the displayed run labelled with its original seed. Publish a new result into the session only when complete, and show a useful error if fixture validation or execution fails.
- Use small, immutable render frames derived from the event stream. Select by event sequence when several events share a simulated timestamp. For side-by-side policies, synchronise by simulated time because route changes can produce different event sequences.
- Use Plotly scatter line traces with separate selectable markers for gates, junctions or trolleys. Attach stable IDs to marker `customdata` and read point selections with `on_select="rerun"`. Use a normal selector and decision table as keyboard-friendly alternatives. Keep line styles and labels legible without colour. [D2]
- Use a same-scale x and y axis in metres. Show closure and direction with a legend and text status. Label predicted ETA separately from actual arrival, and historical trail score separately from ETA.
- Use a bounded cache only for shared synthetic fixtures and pure derived data that are safe across sessions. Key reusable results by the fixture/configuration digest and implementation revision if needed. Keep active picker state, side effects and interactive runs session-owned. [D3]
- For interactive decline, use the scripted case from the architecture or a deliberate pause at an eligible decision. Save a reviewer action as an input to that run. A slider or chart selection should only change the visual projection of a completed run.

**Why Streamlit.** The dashboard is an instrument for evaluating the routing engine. One Python service interface supports the interactive demo, CLI and test harness, which is a good fit for a four-person team. A React/TypeScript handheld view becomes worth maintaining when operators need a dedicated mobile layout, access roles or a frontend release schedule independent of the simulator.

## 3. Backend and core interfaces

### Internal modules

| Package area | Implementation | Boundary |
|---|---|---|
| `domain.py`, `fixtures.py` | Frozen dataclasses, explicit parsers and validators, `json` and `pathlib` | Validate IDs, references, positive capacities and lengths, schema version, and the input digest before simulation |
| `simulator.py`, `gates.py` | Discrete-event clock and FIFO resources using `heapq` plus explicit event phases | Run owns true gate admission, queueing and picker movement. Only the simulator can commit a physical state transition in a replay |
| `observations.py` | Snapshot projection and passage delivery using a timestamped interface | Expose only observations allowed by the scenario. Closure control has a separate authoritative feed |
| `routing.py`, `forecast.py`, `trails.py`, `policies.py` | Directed adjacency, Dijkstra, arrival-time queue forecasting, per-target trail memory and deterministic candidate sampling | Policies receive a read-only decision context. A recommendation and a soft commitment are separate from physical admission |
| `metrics.py`, `replay.py` | Canonical events, JSONL/CSV output, replay projections and invariant audit | Compute KPIs from measured engine events. Preserve the seed, policies, digests and source revision |
| `cli.py`, `app.py` | `argparse` entry point and Streamlit adapter | Own local files, optional downloads, form inputs and presentation. Keep warehouse rules in the core package |

The event simulation uses integer time and length, stable event order and a bounded search budget. The routing policy can inspect the permitted graph and observations at decision time. It cannot inspect future releases, hidden gate facts or the other policy’s state. Run fixtures and application APIs should preserve this boundary even when the dashboard and simulator execute in one process.

### Python application API

| Operation | Contract | Used by |
|---|---|---|
| `generate_workload(zone, scenario, seed) -> WorkloadManifest` | Same input versions and seed produce a deterministic order, service and disruption manifest | UI and CLI |
| `run_wave(zone, manifest, config) -> RunResult` | One policy, one isolated run, canonical trace, metrics and terminal status | UI, CLI, integration tests |
| `compare_wave(zone, manifest, configs) -> PairedResult` | Reuse one immutable workload and start fresh engine state per policy | UI and benchmark runner |
| `write_evidence(result, destination) -> None` | Serialise a versioned evidence bundle. For the browser use the same codec through a byte buffer or a unique temporary directory | CLI and download adapter |

Use type annotations and documented units at boundaries. A frozen dataclass can still hold a mutable list or dictionary. Use tuples for ordered state and read-only or copied mappings for policy inputs. Preserve original errors for developer logs and show fixture/validation problems as action-oriented messages in the dashboard.

### Why this backend fits the problem

- **Python and explicit event phases.** The hard question is which observation and commitment was visible before an aisle decision, followed by whether capacity was actually available. An explicit clock and event ordering make that answer traceable, including when a closure and gate release share a timestamp.
- **Dijkstra and a bounded ant sampler.** Dijkstra provides a defensible deterministic route and baseline. Ant agents probe additional permitted paths using learned trails. Forecasted arrival time chooses the final route. Compare the ant weighting with the same planner minus the trail term to measure its contribution.
- **A directed graph without a graph server.** The graph is one small zone with a shared physical gate for certain directed edges. Python adjacency lists make the distinction explicit. A separate graph database adds operational work without improving this experiment.
- **Domain logic independent of UI.** A CLI batch, a judge’s browser run and a later HTTP API can all call the same routing implementation. That makes their differences inspectable and avoids rewriting route rules in JavaScript.

## 4. Data storage and database

### Round 2 data layout

| Data | Source of truth | Format and lifecycle |
|---|---|---|
| Zone geometry, directions, pick locations and gates | Git-versioned checked-in fixtures | `zone_map.json` in exports, with schema version and a content hash |
| Workload and scenario script | Seeded generator and fixture config | `manifest.json` fixes assignments, service times, order releases, closures and observation schedule |
| Routing parameters and provenance | Run configuration | `config.json` and `run_metadata.json` specify policy, parameter values, runtime, source commit and digests |
| Physical and policy transitions | Simulator event stream | `events.jsonl` and `decisions.jsonl` record ordered events and decision details |
| Aggregate and order statistics | Reducer over a run result | `orders.csv`, `metrics.csv`, `paired_summary.csv` and `invariants.json` support review |
| Active replay | Streamlit session plus run-owned memory | A session may be dropped or reset. Capture the evidence ZIP for durable review |
| Held-out evidence | Frozen CLI output | Store a versioned archive with the release or team evidence folder and display a labelled summary in the UI |

Generate safe download names from run references. Keep a consistent UTF-8 encoding and canonical JSON serialisation. Fingerprint the canonical event records independently of timestamps such as build or download time. Plotting values and UI interaction order should have no influence on the canonical hash.

**Round 2 database decision.** Use file-backed evidence and in-memory runs for the four-picker workload. The durable record is the downloadable evidence bundle, which carries its own inputs, results and provenance. For a single-laptop tool that later needs a filterable index across many local ZIP files, Python’s `sqlite3` can hold that index while the archives remain authoritative.

### Connected pilot database choice

Use **managed PostgreSQL** when supervisors or pickers share live state across devices. Use **SQLAlchemy 2** for transaction boundaries and persistence, **Psycopg 3** for connectivity and **Alembic** for reviewed schema migrations. This gives the team transactional route and closure updates, referential integrity and indexed operational queries. Choose the database host with the pilot site. [D8–D10]

| Table or group | Purpose | Integrity rule |
|---|---|---|
| `zones`, `map_versions`, `zone_control` | Active map and closure revision for each authorised zone | Immutable map revisions. A current control row names the active revision |
| `closure_events`, `observations` | Authoritative closure history and timestamped gate observations | Unique producer/event IDs. Keep observation time and ingest time separately |
| `orders`, `order_lines` | Imported external order ownership, target and fixed sequence | Unique source/order ID. Validate all location mappings and line order |
| `picker_sessions`, `route_decisions` | Temporary picker identity, proposal, state and response | Authorise per zone and session. Store the map/control revision and decision deadline |
| `commitment_plans`, `commitment_slots` | Versioned forecasts for accepted routes | At most one active plan per session. Each slot records edge/gate, ETA and expiry |
| `alerts`, `notification_outbox` | Operator-visible alert and durable send intent for approved email | Unique logical alert episodes and send keys. Record outcome, attempt count and retry state |
| `run_artifacts` | Optional historical synthetic or approved trial evidence index | Keep digests, metric summary and storage reference together. Use access-controlled storage for raw archives |

For live mutations, route accept/decline and closure updates through the same per-zone command authority. In the database transaction, lock the zone-control row and validate the current revision plus decision status before publishing commitments. Enforce a unique idempotency key scoped to the authenticated caller and command type. An exact authorised retry returns the original result even if the revision has since advanced. Reusing the key with a different payload is a conflict. Store the mutation and any associated outbox row together. Move bulk telemetry writes and email sending off this short critical path.

Keep high-volume traces in archive storage if a pilot accumulates them. PostgreSQL can hold searchable metadata and active records. Index zone/timestamp for observations, zone/revision for closure events and a scoped status field for open decisions and alerts. A zone graph is small enough to load by version and search in Python.

## 5. APIs and WMS integration

### Round 2 interfaces

No external website or third-party API is needed to generate routes. Streamlit calls the Python application API and starts a seeded run. The reviewer changes scenario, seed and policy. Run the fixed 20-seed scenario batches on the CLI. Both interfaces produce the same evidence schema. Use a trusted list of fixture IDs and numeric bounds at the app boundary. Allowing arbitrary uploads is unnecessary for the competition workflow.

For a WMS example, provide small synthetic export fixtures. Use a read-only CSV adapter that resolves legacy warehouse location codes to graph node IDs. Validate headers, record versions and reference integrity. Deduplicate by source order ID and line ID, preserve order ownership and sequence, and report unknown locations. WMS imports describe which items must be picked. Observations describe where and when a gate was used. Keep those inputs separate.

| Import example | Required shape |
|---|---|
| `orders.csv` | `source_order_id,picker_ref,released_at` |
| `order_lines.csv` | `source_order_id,line_no,location_code` |
| `locations.csv` | `location_code,zone_id,node_id` |
| `zone_observations.jsonl` | Source event ID, authorised zone, observed timestamp, event type and only the available observations |

The scenario generator explicitly supplies simulation pick-service times and feeds them to the engine. A WMS file may lack service times. In field use, measure them separately if needed and label their provenance. Inconsistent barcode scans may be sufficient for a zone-level view but too coarse for precise aisle arrival forecasts.

### HTTP interface when there is a real client

Use **FastAPI + Pydantic v2 + Uvicorn**. Make the HTTP layer validate and translate request objects into the existing dataclasses, call the application service, and produce typed responses. Use OpenAPI for documentation and a future TypeScript client. Use UTC timestamps at the pilot API boundary. Keep simulated `t_ms` within simulation records so it never gets confused with real sensor time. [D7]

| Endpoint | Caller | Behaviour |
|---|---|---|
| `GET /api/v1/zones/{zone_id}/map` | Picker and shift-lead clients | Return the authorised graph projection, closure revision and applicable directions |
| `POST /api/v1/zones/{zone_id}/routing-decisions` | Picker client | Take an idempotency key, current junction, session and next assigned stop. Validate against current assignment. Return a recommendation or hold |
| `POST /api/v1/decisions/{decision_id}/response` | The session that owns the decision | Accept or decline, with expected decision revision. Reject expired or invalidated proposals with a conflict and a refresh instruction |
| `POST /api/v1/zones/{zone_id}/closures` | Authorised shift lead | Apply a close or reopen command against an expected topology revision. Return the new revision and an audit reference |
| `POST /api/v1/zones/{zone_id}/observations` | Approved integration identity | Validate producer, event ID and source timestamp. Accept or dedupe events and preserve provenance |
| `GET /api/v1/zones/{zone_id}/alerts` | Shift lead | Return scoped alerts with status, severity and current action |
| `GET /api/v1/health` | Hosting monitor | Confirm whether the service is reachable. Keep detailed internal readiness separately scoped to operators |

For multi-user access, authenticate with the site identity provider, validate tokens on the backend and authorise worker, supervisor and integration roles by zone. A worker sees their assigned stop and recommendation. A supervisor can see aggregate flow and control closures for their zone. A sensor integration can ingest its permitted observations. Keep site credentials on the backend or in the approved identity flow.

### Example production response

```json
{
  "schema_version": 1,
  "decision_id": "dec-example-007",
  "decision_revision": 1,
  "topology_revision": 12,
  "status": "recommendation",
  "first_edge_id": "east-entry",
  "route_edge_ids": ["east-entry", "east-aisle", "east-exit"],
  "estimated_travel_ms": 36000,
  "observation_age_ms": 420,
  "reason_code": "EXPECTED_ARRIVAL_CONFLICT",
  "expires_at": "2026-12-03T04:45:30Z"
}
```

This is an illustrative boundary payload. A stale observation yields a closure-filtered static recommendation marked as free-flow guidance. A disconnected target returns a hold with the reason and no edge recommendation. A hold is a successful routing response. Use HTTP `409` for an expired or version-conflicted response so the client can request a new decision, and schema validation errors for invalid inputs. Send `Idempotency-Key` on mutating requests. The API server is the authority for the active closure revision.

Maintain separate credentials for staging and a real pilot. Use request IDs, input validation, bounded request size and server-side access checks. Use polling first for a small shared dashboard. Dedicated real-time transport or a durable batch-job queue becomes useful only if the measured latency or workload justifies it.

## 6. Alerts and email

### Round 2 alert behaviour

| Trigger | Dashboard action | Evidence |
|---|---|---|
| No permitted route to next stop | Show the picker, target, reason and holding location. Keep the alert visible until the route becomes available or the run terminates | Hold event and relevant topology revision |
| Observations stale | Mark queue status as stale and show that guidance uses the static route | Observation age, fallback event and recovery event |
| Aisle or cross-passage closes | Mark the edge on the map. Invalidate affected recommendations and show replacements or holds | Closure event, invalidation and next decision |
| Simulation ends with unresolved work or invariant error | Label the run result and keep the affected orders visible | Failed checks and specific event references |

The public prototype’s alert delivery channel is the dashboard. To demonstrate the planned email handoff without a recipient or external provider account, render sample subject and message text from a recorded alert in the UI. The same trigger can be covered with a fake notification adapter in tests.

### Pilot email provider and flow

Use **Resend through its Python SDK or transactional HTTP API** from a backend sender. Set up a verified warehouse-owned sending domain and a server-side API key on the site’s approved hosting environment. Configure warehouse supervisors as approved recipients. Put the run or zone reference, issue and dashboard link in the message. Keep worker identifiers, raw aisle observations and traces out of email. [D11]

| Message | Recipient | When to send |
|---|---|---|
| Persistent no-route escalation | The configured shift supervisor for the affected zone | After a site-defined persistence threshold. Deduplicate within one hold episode |
| Severe or widespread data outage | On-call lead | Only if the event affects the agreed part of the operation and the service stays degraded through the agreed threshold |
| Shift report | Opted-in operations lead | At the site’s reporting boundary, keyed by zone, shift and recipient |

```mermaid
flowchart TB
    A["Operational alert created"] --> D["Dashboard status"]
    A --> P{"Email rule applies?"}
    P -->|Yes| O["Write durable outbox record"]
    P -->|No| D
    O --> W["Sender retries with stable key"]
    W --> R["Resend and delivery status"]
```

Write the alert and any resulting email intent in the same PostgreSQL transaction. Run the send after commit. Use a unique key for the alert episode or shift report plus recipient and template. A small sender can lease pending rows, retry retryable failures with backoff and record the Resend message ID and send outcome. Reuse the provider idempotency key and the same payload after an ambiguous timeout. Resend documents a 24-hour idempotency window. Keep durable deduplication records in PostgreSQL and reconcile an ambiguous outcome before resending outside that provider window. Treat a provider acceptance as accepted for sending. Store delivery or bounce separately if the pilot integrates delivery webhooks. [D11]

Email failure should leave the alert visible and the routing engine responsive. Immediate incidents follow the warehouse’s approved communication procedure. For manual team coordination or submission, use the team’s ordinary communication tools. The application’s transactional email configuration serves a different audience.

## 7. Developer setup and repository

### Dependencies and version strategy

| File | Role |
|---|---|
| `requirements.in` | The direct Round 2 application dependencies, Streamlit and Plotly |
| `requirements-dev.in` | The runtime input plus test/lint tooling, constrained to the current runtime lock |
| `requirements.txt` | Generated pinned runtime dependencies with hashes. Deploy this file |
| `requirements-dev.txt` | Generated pinned development dependencies with hashes. Install this file locally and in CI |
| `pyproject.toml` | Project and tool configuration, including Python target, Ruff and pytest |
| `.gitignore` | Exclude virtual environments, local secrets, caches and unreviewed run outputs |
| `README.md` | Run commands, architecture links, fixtures, hosted demo and evidence reproduction |

The guide chooses Python 3.12 for the team and host. Once the app passes CI and the host smoke test, record the exact Python patch, runtime package versions, source revision and fixture digest. Commit the tested locks. Keep major-version upgrades out of the freeze window unless a concrete launcher or dependency issue requires a change. [D4–D6]

**Input files**

```text
# requirements.in
streamlit
plotly
```

```text
# requirements-dev.in
-r requirements.in
-c requirements.txt
pytest
ruff
```

**Maintainer commands to create or update the locks**

```bash
python -m pip install 'pip-tools==7.7.0'
pip-compile --generate-hashes --strip-extras --no-emit-index-url --no-emit-trusted-host \
  --output-file=requirements.txt requirements.in
pip-compile --generate-hashes --strip-extras --no-emit-index-url --no-emit-trusted-host \
  --output-file=requirements-dev.txt requirements-dev.in
```

Generate both files using the target Python version and test them on Linux. If a teammate uses a different platform and dependency resolution or wheel availability differs, align the release environment with CI and the deployment host. Record the version of the lock generator when refreshing locks. Streamlit’s host looks for a dependency file in the app entry point directory or repository root, so keep the hosting requirements discoverable there. [D5, D6]

### Fedora and Linux setup

Open the team repository root and confirm the Python interpreter before installing.

```bash
python3.12 --version
python3.12 -m venv .venv
source .venv/bin/activate
python --version
python -m pip install --require-hashes -r requirements-dev.txt
python -m pip check
```

If `python3.12` is absent, an installed copy of Astral uv can provision the interpreter and the virtual environment. Use this alternative environment setup with the same pip lock files. [D14]

```bash
uv python install 3.12
uv venv --python 3.12 --seed .venv
source .venv/bin/activate
python -m pip install --require-hashes -r requirements-dev.txt
```

### Normal entry points

These commands match the architecture’s planned modules and become runnable as those modules land. Begin with the fork when verifying the decision cycle.

```bash
python -m pytest
ruff check .
python -m streamlit run app.py

python -m swarmflow.cli run --scenario fork_demo --seed 101 --policy swarm --out runs/fork-101
python -m swarmflow.cli compare --scenario peak --seed 1001 --out runs/peak-1001-compare
python -m swarmflow.cli batch --suite heldout_v1 --out runs/heldout-v1
```

Reproduce a previously exported run by passing the saved manifest, map and resolved configuration. Use the matching source revision.

```bash
python -m swarmflow.cli replay \
  --manifest runs/fork-101/manifest.json \
  --map runs/fork-101/zone_map.json \
  --config runs/fork-101/config.json \
  --out runs/fork-101-replayed
```

### Recommended repository additions

Keep the architecture’s existing package layout. Add only the dependency inputs, Streamlit configuration if needed, and the ruled release files.

```text
app.py
pyproject.toml
requirements.in
requirements.txt
requirements-dev.in
requirements-dev.txt
README.md
swarmflow/
fixtures/
tests/
.github/workflows/ci.yml
```

Use GitHub issues for work with an owner, dependency and testable completion condition. Merge via small pull requests after CI. Commit generated fixture definitions, and publish large measured run archives through the release evidence location. The public competition app needs synthetic fixtures and bounded controls. Pilot-only environment keys such as `DATABASE_URL`, `OIDC_ISSUER` and `RESEND_API_KEY` belong in server-managed secrets if those integrations are built. Never put a real key in the repository, browser or ZIP.

### Other practical tools

| Tool | Use |
|---|---|
| VS Code with the selected Python interpreter | Shared editing and debugging across the team |
| GitHub Issues and PRs | Work assignment, code reviews, traceable decisions and a freeze revision |
| GitHub Actions | Clean Linux verification and smoke test before deployment |
| Mermaid or diagrams.net | Architecture diagram and review discussion |
| Python `cProfile` and `time.perf_counter` | Diagnose actual routing or dashboard overhead |
| curl or Bruno | Exercise FastAPI contracts once the HTTP adapter exists |
| Docker Compose | Recreate PostgreSQL and API dependencies for a connected pilot developer environment |

## 8. Testing and performance

| Scope | Tool and approach | Evidence |
|---|---|---|
| Core decisions | `pytest` parameterised fixtures for direction, closures, gate capacity, live forecast, expiry and trail use | Controlled fork and closure checks with expected paths and times |
| Simulator integration | Run static and adaptive policies against locked manifests | Valid order lifecycle and no invalid gate admission or hidden-data access |
| Reproducibility | Compare canonical event hash for identical manifest, policy and build. Check served and CLI paths on the same fixture | SHA-256 digest and source/runtime record |
| Comparative evaluation | CLI batch on the held-out seed set, with metrics reduced from events | Actual absolute and paired results with incomplete-run and zero-baseline flags |
| Public UX | Clean-browser test, export ZIP check and one normal and exception playback | A reviewer can reach, run, inspect and download the result |
| Pilot interfaces later | FastAPI contract tests, disposable PostgreSQL integration and a fake email sender | Role scoping, idempotency, revision conflicts and retry behaviour verified without sending mail |

The [CI workflow](../.github/workflows/ci.yml) runs on pull requests and pushes to `main`. It installs the locked development dependencies on Linux with Python 3.12, then runs Ruff and pytest. The [acceptance tests](acceptance-tests.md) include the static CLI smoke check, which starts running when the CLI module lands. Run the full held-out batch after the engine and configs are frozen. [D12, D13]

Profile engine runtime and frontend render time separately. If a single wave is slow, inspect candidate generation, gate lookups and replay frame creation. Common improvements are indexing gates by ID, caching reverse-graph lower bounds by topology revision and reusing replay checkpoints. Keep precomputed benchmark output independent of a reviewer’s run. The long benchmark belongs in the CLI, while a single bounded live run belongs in the demo app.

## 9. Hosting and deployment

### Round 2 release path

1. Merge the app, safe synthetic fixtures, runtime lock and README into the nominated release branch. Tag the exact revision that passed CI and produced the submitted benchmark.
2. Deploy its repository, branch and `app.py` entry point in Streamlit Community Cloud. Select Python 3.12 in the deployment settings and verify the resulting version in startup logs. Keep `requirements.txt` at the repository root. A branch-based app can update with new commits, so use a dedicated release branch or freeze the deployed branch after recording. [D4, D5]
3. Open the demo signed out and from a second session. Run the fork, a full peak wave and a closure or sparse-data case. Check simultaneous viewers get separate run state. Verify the downloaded ZIP opens and contains the matching config and manifest.
4. Run the same release locally for the screen recording. Keep dependencies, command and evidence archive ready for the team. Document local setup for reproducibility and use the browser link for reviewer access.
5. Put the hosted link, records of the release revision and the short run instructions in the submission README. Follow the Round 2 brief for the Google Drive folder, report and video access settings.

Keep operational logging concise. Include scenario, run ID, implementation revision, event count, wall-clock duration and terminal status. Real worker identifiers, secrets and raw warehouse data stay outside the public demo. If the host is slow, first narrow the default run to one wave and reuse invariant replay frames. Preserve the real live execution path.

### Connected pilot topology

```mermaid
flowchart TB
    F["Picker and supervisor clients"] --> A["FastAPI service"]
    I["Read-only WMS and sensor adapters"] --> A
    A --> E["Python route engine"]
    E --> A
    A --> P["PostgreSQL shared state"]
    P --> W["Email outbox sender"]
    W --> R["Resend"]
```

Deploy the pilot API on an approved managed Linux container platform. Run schema migrations as a controlled release step, with private database access, backups and service health monitoring. Keep one ordering authority per zone even if multiple API processes serve reads. Grow to durable observation ingestion and more service capacity only after measuring traffic and delivery needs. The acceptance/closure API continues to validate against the current zone revision as deployment changes.

## 10. Implementation handoffs

All four members should be able to clone, install the same lock and run the same fork fixture before branching into their areas.

| Owner | Build sequence | Handoff proof |
|---|---|---|
| A · Core simulation | Set up fixtures, dataclasses, order flow, clock, shared gate resources and control events | A headless static wave produces canonical gate and order events |
| B · Routing | Implement directed graph search, live observations, ETA forecast, reservations, ant search and ablation | The fixed fork returns expected routes for clear, queued, committed and closed cases |
| C · Frontend and hosting | Build form and summary, map and replay, decision and trail panels, alert view and deployment | A signed-out reviewer runs a scenario, inspects a decision and downloads its exact evidence |
| D · Benchmark and release | Wire metrics/invariants, add CI, validate logs, run held-out suite and verify disclosure | Repeated runs match digests and the final report table agrees with exported metrics |

Merge the shared contracts and the first static CLI wave before connecting the full frontend. Have C implement visual states from one captured trace and B implement policies against the same observation contract. Integrate all policies before freezing for evaluation. During the freeze, test the released browser link and record the exact run environment.

## 11. Interview defence

| Likely question | Defensible answer |
|---|---|
| **What is your final stack?** | Python 3.12 and explicit simulation/routing modules, with Streamlit and Plotly for the reviewer. The API is a set of typed Python functions reused in a CLI. GitHub Actions verifies the build, and Community Cloud hosts the synthetic demo. |
| **Why Streamlit instead of a separate JavaScript frontend for Round 2?** | The judge needs a scenario runner and a decision inspector. Streamlit keeps that flow directly connected to the Python event log and gets a browser demo from one deployable program. A separate handheld frontend makes sense when real picker devices have their own interaction and release needs. |
| **Where is the backend?** | Its job is to run the warehouse event clock, enforce shared-gate capacity and closures, estimate queues, choose routes and emit evidence. It lives in the `swarmflow` package, which the Streamlit UI and headless CLI both call. |
| **Why Python rather than Node.js or Java for the engine?** | Our pilot-sized workload needs reproducible simulation and transparent routing more than high fan-out network throughput. Python gives us a small typed implementation and one language across the experiment and dashboard. We measure the latency before making a scale claim. |
| **Why avoid an HTTP call for each simulation decision?** | A decision in the prototype is a deterministic function of a local snapshot and policy state. A network hop gains no independent client here and would complicate reproducing event order. FastAPI becomes useful when real clients or data producers cross a process boundary. |
| **Which database do you use?** | The competition run uses isolated memory and exports with their inputs and provenance. For a live multi-user warehouse, PostgreSQL handles concurrent route responses, versioned closures, constraints and audit transactions. |
| **Why would you choose PostgreSQL over a graph database for the pilot?** | Python handles the small directed geometry and gate rules. The shared persistence problem is relational. Orders have lines, closures belong to zones and revisions, and an accepted response and its commitments must commit together. |
| **What does email actually do?** | The dashboard shows operational alerts immediately. In a live pilot, Resend can email a supervisor about a persistent hold or send a shift digest without blocking the router. A database outbox makes the send intent durable. |
| **How is the route intelligent?** | It forecasts waits using the visible queue and accepted arrivals, explores candidate paths with decaying trail scores and selects the fastest permitted candidate it found. We measure the complete policy against static and live queue-aware routing, and test trail contribution with an ablation. |
| **Why no large machine-learning or LLM service?** | The project addresses local traffic and capacity with explicit graph and queue rules. An external model would add a dependency without a direct mechanism for respecting shared gate capacity or reproducing route decisions from the evidence. |
| **What happens when scans are stale or an aisle closes?** | Closures come from the authoritative control feed and remove the affected directions. Stale observations switch routing to closure-filtered static guidance. If the target is disconnected, the system returns a hold. |
| **How do you prove the technology choice worked?** | We show the live route decision, its observed inputs and candidate times, then export paired results using the same workload inputs for every policy. If simpler routing performs as well, that becomes the evidence-backed choice for a pilot. |

**Short interview answer**

> SwarmFlow is a Python routing and simulation engine with a Streamlit and Plotly reviewer interface. We used one engine for the browser and CLI so a judge can inspect exactly what was visible when a route was chosen and reproduce the run from its export. In a live warehouse, we would expose that engine through FastAPI, use PostgreSQL to coordinate versioned closures and commitments across devices, and send only selected supervisor emails through Resend. The core technical work is deciding when a permitted bypass saves time and measuring whether the ant-inspired memory improves that decision.

## 12. References

**Project sources**

- CyberPirates, *SwarmFlow Round 2 Implementation Architecture*, 3 December 2026.
- CyberPirates, *SwarmFlow, Congestion-aware routing for manual warehouse picking*, shortlisted Round 1 proposal, §§3–8.
- Rotaract Club of University of Moratuwa, *NEXUS 2026 Ideathon Round 2 Brief*, §§2–8.

**Official technology documentation**

- **D1.** Streamlit Session State and browser-session lifetime. [Streamlit documentation](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state)
- **D2.** Streamlit Plotly integration and point-selection events. [Streamlit documentation](https://docs.streamlit.io/develop/api-reference/charts/st.plotly_chart)
- **D3.** Streamlit caching behaviour. [Streamlit documentation](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.cache_data)
- **D4.** App deployment, entry point and Python version selection. [Streamlit Community Cloud documentation](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)
- **D5.** Dependency resolution in the deployed Streamlit app. [Streamlit Community Cloud documentation](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies)
- **D6.** Dependency compilation, hashes and layered requirements. [pip-tools documentation](https://pip-tools.pypa.io/en/stable/)
- **D7.** REST routes, OpenAPI and request body validation. [FastAPI first steps](https://fastapi.tiangolo.com/tutorial/first-steps/) · [Request body models](https://fastapi.tiangolo.com/tutorial/body/)
- **D8.** PostgreSQL explicit and row-level locking. [PostgreSQL documentation](https://www.postgresql.org/docs/18/explicit-locking.html)
- **D9.** Python transaction and connectivity tools. [SQLAlchemy transaction documentation](https://docs.sqlalchemy.org/en/20/orm/session_transaction.html) · [Psycopg documentation](https://www.psycopg.org/psycopg3/docs/)
- **D10.** Versioned schema migrations. [Alembic tutorial](https://alembic.sqlalchemy.org/en/latest/tutorial.html)
- **D11.** Resend domain and key requirements, Python API, and provider retry window. [Sending with Python](https://resend.com/docs/send-with-python) · [Resend idempotency keys](https://resend.com/docs/dashboard/emails/idempotency-keys)
- **D12.** Automated Python builds and tests. [GitHub Actions documentation](https://docs.github.com/en/actions/tutorials/build-and-test-code/python)
- **D13.** Python linting and formatting. [Ruff documentation](https://docs.astral.sh/ruff/)
- **D14.** Python versions and virtual environment flags. [uv Python installation](https://docs.astral.sh/uv/guides/install-python/) · [uv venv CLI](https://docs.astral.sh/uv/reference/cli/#uv-venv)

For the competition disclosure, record the libraries and versions actually used, hosting or APIs actually enabled, team-generated fixture provenance and any use of AI. This guide includes ChatGPT/Codex assistance. Pilot technologies listed here are design choices until the team implements and tests them.
