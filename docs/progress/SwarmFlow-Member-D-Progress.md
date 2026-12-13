<!-- swarmflow-progress member=D schema=1 -->
# SwarmFlow Member D progress tracker

**Role** Evaluation and release
**Assigned teammate** Member D
**Integration reviewer** Member C
**Last reviewed** 13 December 2026 · Local verification
**Done** 3/8

Compose simulator and policies through the service and CLI. Own canonical outputs, KPI reduction, paired tests, CI, release facts and submission verification.

**Source of scope** [Four-member implementation plan](../SwarmFlow-Round-2-Four-Member-Implementation-Plan.md), §7. Check [Round 2 implementation architecture](../SwarmFlow-Round-2-Implementation-Architecture.md) and [Technical stack and implementation guide](../SwarmFlow-Technical-Stack-and-Implementation-Guide.md) for interfaces and acceptance behaviour.

**Repository path** `docs/progress/SwarmFlow-Member-D-Progress.md`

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
| D01 | In progress | [CI workflow](../../.github/workflows/ci.yml) and [locked environment](../../requirements-dev.txt) | Use the role review matrix. Configure automatic review routing only with confirmed handles. | Role-only assignments | [Release checks](../submission/Release-checks.md) |
| D02 | Verified | [Metric reducer](../../swarmflow/metrics.py) and [evidence checks](../../tests/evaluation/test_metrics_evidence.py) | Confirm field and status sign-off with A and C. | Member confirmation | [D02 handoff](#d02-handoff) |
| D03 | Done | [Service and CLI tests](../../tests/evaluation/test_cli_service.py) | — | — | [Service handoff](#d03-service-handoff) |
| D04 | Verified | [Full-wave CLI and Streamlit parity](../../tests/evaluation/test_fork_cli.py) | Attach the example and schema to the team issue if one is opened. | No parent issue linked | [Replay and export handoff](#d04-replay-and-export-handoff) |
| D05 | Done | [Frozen plan](../submission/heldout_v1/plan.json) and [suites](../../benchmarks/suites.py) | — | — | [Held-out results](../contributions/D-evaluation.md#held-out-results) |
| D06 | Done | [Coverage](../submission/heldout_v1/coverage.csv) and [paired results](../submission/heldout_v1/paired_summary.csv) | — | — | [Held-out results](../contributions/D-evaluation.md#held-out-results) |
| D07 | Implemented | [Report](../submission/SwarmFlow-Report.pdf), [Reviewer guide](../submission/Reviewer-README.md) and [Recording cues](../submission/Demo-script.md) | Collect four domain approvals and identify the final reviewed release. | Approvals and release tag | [Release checks](../submission/Release-checks.md) |
| D08 | Blocked | [Release checks](../submission/Release-checks.md) | Verify Drive permissions with C and retain a portal receipt after authorised submission. | Folder access and submission authority | [Release checks](../submission/Release-checks.md) |

## Owned paths

- `swarmflow/service.py`
- `swarmflow/cli.py`
- `swarmflow/metrics.py`
- `swarmflow/invariants.py`
- `swarmflow/evidence.py`
- `benchmarks/**`
- `tests/evaluation/**`
- `pyproject.toml`
- `requirements.in`
- `requirements.txt`
- `requirements-dev.in`
- `requirements-dev.txt`
- `.gitignore`
- `.github/**`
- `README.md`
- `docs/contributions/D-evaluation.md`
- `docs/submission/**`

## Work and acceptance by task

### D01 · Bootstrap collaboration

- **Plan target** 3–4 Dec 2026, Sri Lanka team schedule.
- **Depends on** Owner assignments.
- **Work** Add project skeleton, Python 3.12 dependency inputs/locks, Ruff, pytest config, ignores, CODEOWNERS and initial CI/README. Activate required status checks once jobs have a first valid run.
- **Relevant owned paths** `pyproject.toml`, `requirements*.in`, `requirements*.txt`, `.gitignore`, `.github/**`, `README.md`.
- **Acceptance and handoff** A–C can create separate branches and use the same environment. Tooling PR lists exact owned paths.

### D02 · Evidence and metric contracts

- **Plan target** 4–5 Dec 2026, Sri Lanka team schedule.
- **Depends on** A01.
- **Work** Define event-field joins and explicit outputs for queue, cycle, throughput, walk, holds and statuses. Build evidence schema and test reducers with tiny hand-checked examples.
- **Relevant owned paths** `swarmflow/metrics.py`, `swarmflow/invariants.py`, `swarmflow/evidence.py`, `tests/evaluation/**`.
- **Acceptance and handoff** A confirms every required event exists. C knows the visible fields and undefined/failed statuses. Sample results have mechanically verified units.

#### D02 handoff

`evaluate_wave(zone, manifest, trace)` returns per-order summaries, wave metrics, and the invariant report. `encode_run_evidence(zone, manifest, config, trace)` returns versioned file contents for the same trace.

| Event | Join fields and timing |
| --- | --- |
| Order release, dispatch and return | Use `order_id` and `picker_id`. The event time records each milestone. Release matches the manifest. Return follows the final pick and movement back to packing. |
| Service start and completion | Add `line_index` and `pick_point_id` to the order fields. The interval comes from the two event timestamps and matches the fixed line duration. |
| Gate request, queue, admission, cancellation and exit | Use the order fields plus `move_token`, `edge_id` and `gate_id`. Queue wait begins at the queued request and ends at admission or cancellation. Distance counts on exit. A scripted initial occupant exits using its manifest token, edge and gate. |
| Closure and reopen | Use `edge_ids` and `topology_revision`. Planned controls must match the manifest at the event timestamp. |
| Hold and termination | `HOLD_ALERT` uses the order fields and starts one hold interval. A later accepted response resumes the order. Return or termination closes any remaining hold interval. `RUN_TERMINATED` supplies the wave `status` and an optional `reason`. |

C can use `valid_for_comparison` to decide whether to display KPIs. Undefined KPIs are `None` in Python and blank in CSV. An observed zero remains numeric. Failed and incomplete waves retain their status, raw trace, and measured order intervals. An invariant issue has an event sequence when it can be tied to a specific record.

The [hand-checked trace](../../tests/evaluation/fixtures/d02-hand-check.jsonl) is authored test data. It measures a 75 s pick cycle, 8 s queue wait, 3 s hold, and 60 m walked. Throughput uses 77 s from first release to final return. The codec reuses the canonical event bytes and their digest. D03 connects the real simulator and D04 assembles the replay archive.

### D03 · Compose the CLI and service

- **Plan target** 5–6 Dec 2026, Sri Lanka team schedule.
- **Depends on** A02, A04 and B02 for real execution.
- **Work** Implement `run_wave`, `compare_wave`, config/fixture resolution and `run`/`compare` commands. Let compare accept an explicit policy subset for early integration. Instantiate one policy per run and retain a shared workload.
- **Relevant owned paths** `swarmflow/service.py`, `swarmflow/cli.py`, `tests/evaluation/**`.
- **Acceptance and handoff** First real static CLI wave completes. Post a canonical trace for C and a command B can use to debug.

#### D03 service handoff

The CLI calls `run_wave(zone, manifest, config)` and `compare_wave(zone, manifest, configs)`, the service entry points for dashboard integration. Load a scenario with `load_scenario` and resolve one manifest with `generate_workload`. Every policy gets a fresh session. Each result carries the resolved input, raw trace and D02 evaluation. A comparison retains the same manifest for every run.

The integrated service calls A04's `simulate_wave` and passes the workload digest to B's policy factory. Both swarm modes share sampling keys and resolved parameters. The [static fork command](../../README.md#run-and-reproduce-a-wave) produced `wave-f956ee7a132592bae9e7` with one completed order, no invariant issues and a 52 s cycle. Event 5 recommends the direct edge in `decision:P01:d1`.

### D04 · Reproducibility and exports

- **Plan target** 6–9 Dec 2026, Sri Lanka team schedule.
- **Depends on** D02, D03.
- **Work** Add `replay` command, canonical hashing, in-memory ZIP export, invariants and CI fork smoke. Preserve failure records and raw evidence.
- **Relevant owned paths** `swarmflow/evidence.py`, `swarmflow/cli.py`, `.github/workflows/**`, `tests/evaluation/**`.
- **Acceptance and handoff** CLI repeat matches on identical inputs/build. Same hosted/local code path compares with CLI on a selected fixture. Parent issue includes the static example and current output schema.

#### D04 replay and export handoff

`build_evidence_zip(result)` returns in-memory bytes from the same encoder as the CLI directory. A policy folder contains `zone_map.json`, `manifest.json`, `config.json`, `events.jsonl`, `decisions.jsonl`, `orders.csv`, `metrics.csv`, `invariants.json` and `run_metadata.json`. A paired export includes an aggregate metrics CSV and shared map and workload at its root.

Replay verifies the saved inputs and records the executing build. The static seed-101 fork event SHA-256 was `6eacc794bac9b786ac9f098697a0adfd25d729dc8d1d7c4f8f6463e7cc180556`. The local Streamlit ZIP matched all nine CLI files. CI exercises fresh runs, replay and local dashboard exports for static and SwarmFlow. Use the original build for older adaptive exports that predate workload-specific sampling and resolved settings.

### D05 · Batch suite and freeze

- **Plan target** 9–10 Dec 2026, Sri Lanka team schedule.
- **Depends on** A07, B07, D04.
- **Work** Define development and held-out suites, run config snapshots and one frozen release candidate. Audit scenarios, policy IDs and build metadata before batch.
- **Relevant owned paths** `benchmarks/**`, `tests/evaluation/**`, `docs/contributions/D-evaluation.md`.
- **Acceptance and handoff** Four scenarios, five policies and 20 held-out seeds per scenario are enumerated. Record manifest digests and release SHA. Run developmental smoke before committing to full batch.

### D06 · Run and audit held-out evidence

- **Plan target** 11–12 Dec 2026, Sri Lanka team schedule.
- **Depends on** D05.
- **Work** Run 400 planned waves, retain failures/incomplete waves, compute per-seed paired summaries and report target attainment and comparisons. Cross-check C’s display and B’s trace interpretation.
- **Relevant owned paths** `benchmarks/**`, `docs/contributions/D-evaluation.md`, `docs/submission/**`.
- **Acceptance and handoff** Data includes normal and stress results, coverage and invariant disposition. Report values trace to CSVs and exact run IDs.

### D07 · Assemble release and report

- **Plan target** 12–13 Dec 2026, Sri Lanka team schedule.
- **Depends on** D06, A08, B08, C07.
- **Work** Merge written contributions, maintain citations, build five-page report, short README and coherent video script. Tag the tested release revision and package evidence/README.
- **Relevant owned paths** `README.md`, `docs/submission/**`, `docs/contributions/D-evaluation.md`.
- **Acceptance and handoff** Each member signs off on their claims. Final report, video, evidence and hosted link point to a verified candidate and build.

### D08 · Submit and verify

- **Plan target** 13–14 Dec 2026, Sri Lanka team schedule.
- **Depends on** D07, C08.
- **Work** Assemble one Drive folder, check view access with C, confirm filenames, link, report length and video length, submit through the portal and retain the receipt.
- **Relevant owned paths** `docs/submission/**`, `README.md`.
- **Acceptance and handoff** A second member independently verifies access and receipt. Team can locate the exact release, report and benchmark archive.

## Interview evidence

Explain one paired scenario/seed comparison, the number of valid runs and observed limitations. Show the exact replay command and the matching build and evidence digests.

Before rehearsal, add the relevant PR or file, acceptance result and trace ID to the corresponding task. Use the final build's actual output when giving numbers or claiming that an exception is handled.

## Update log

| Date | Tasks | Review summary |
|---|---|---|
| 11 December 2026 | D02 | Verified metric units, event joins, failed-wave evidence, and deterministic file contents with authored traces. A and C review remains open. |
| 13 December 2026 | D03–D04 | Implemented and locally checked the service, CLI and portable evidence with the authored trace. Live static acceptance and dashboard parity still need the integrated engine. |
| 13 December 2026 | D03–D06 | Integrated the simulator locally. Two development passes matched all 120 event digests. Corrected the walking target to an inclusive ceiling and verified all 1,085 file hashes on the second pass. The held-out preview enumerated 80 manifests and 400 waves, with zero reserved waves executed. |
| 13 December 2026 | D02–D06 | Repeated all 120 default waves with matching hashes, checked the 24 s development trial and reproduced 24 search audits. See [development evidence](../contributions/D-evaluation.md). Held-out execution remains pending. |
| 13 December 2026 | D01–D08 | The clean ab30ced study passed all 400 waves. Verified the five-page PDF, local source package, replay, video and raw archive. External submission remains open. [Release checks](../submission/Release-checks.md) |
