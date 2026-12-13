<!-- swarmflow-progress member=C schema=1 -->
# SwarmFlow Member C progress tracker

**Role** Reviewer experience and hosting
**Assigned teammate** Member C
**Integration reviewer** Member D
**Last reviewed** 13 December 2026 · Local verification
**Done** 5/8

Connect Streamlit and Plotly to the shared real service. Give a signed-out reviewer a live run, event replay, decision explanation and exact evidence download.

**Source of scope** [Four-member implementation plan](../SwarmFlow-Round-2-Four-Member-Implementation-Plan.md), §6. Check [Round 2 implementation architecture](../SwarmFlow-Round-2-Implementation-Architecture.md) and [Technical stack and implementation guide](../SwarmFlow-Technical-Stack-and-Implementation-Guide.md) for interfaces and acceptance behaviour.

**Repository path** `docs/progress/SwarmFlow-Member-C-Progress.md`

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
| C01 | Done | [Streamlit app](../../app.py) and [UI tests](../../tests/ui/test_run_setup.py) | — | — | [C01 handoff](#c01-handoff) |
| C02 | Done | [Replay projection](../../swarmflow/replay.py) and [UI tests](../../tests/ui/test_replay.py) | — | — | [C02 handoff](#c02-handoff) |
| C03 | Done | [Decision inspector](../../swarmflow/ui/decision_panel.py) and [dashboard tests](../../tests/ui/test_dashboard_results.py) | — | — | [Decision handoff](#c03-decision-handoff) |
| C04 | Done | [Dashboard adapter](../../swarmflow/ui/dashboard.py) and [CLI parity test](../../tests/ui/test_dashboard_results.py) | — | — | [Service handoff](#c04-service-handoff) |
| C05 | Done | [Frozen panel](../../swarmflow/ui/benchmark_panel.py), [snapshot tests](../../tests/ui/test_heldout.py) and [Browser checks](../contributions/C-prototype.md#project-file-handoff) | — | — | [Reviewer guide](../submission/Reviewer-README.md) |
| C06 | Blocked | [Reviewer guide](../submission/Reviewer-README.md) | Use the project-file submission. A hosted claim would require deployment and signed-out execution. | No hosted app | [Browser checks](../contributions/C-prototype.md#project-file-handoff) |
| C07 | Verified | [Browser checks](../contributions/C-prototype.md#project-file-handoff) and [Recording cues](../submission/Demo-script.md) | Have another member independently open the packaged project. | Teammate check | [Reviewer guide](../submission/Reviewer-README.md) |
| C08 | Blocked | [Release checks](../submission/Release-checks.md) | Open all three shared items signed out. Check video playback and the source link. | Final folder link | [Reviewer guide](../submission/Reviewer-README.md) |

## Owned paths

- `app.py`
- `swarmflow/replay.py`
- `swarmflow/ui/**`
- `.streamlit/config.toml`
- `tests/ui/**`
- `docs/contributions/C-prototype.md`

## Work and acceptance by task

### C01 · Create Streamlit shell

- **Plan target** 3–4 Dec 2026, Sri Lanka team schedule.
- **Depends on** D01 bootstrap, fixture IDs from A.
- **Work** Add run form, scenario/seed/policy selection, baseline notes, failure state and empty state. Separate input form values from displayed result settings.
- **Relevant owned paths** `app.py`, `swarmflow/ui/**`, `tests/ui/**`.
- **Acceptance and handoff** A teammate sees the selected choices and clear synthetic data label. Preview data is confined to the development/test path.

#### C01 handoff

- Launch with `python -m streamlit run app.py`. The form opens on Routing fork at seed 101 and accepts whole-number seeds from 0 to 999,999. The policy list comes from the installed registry. Static, Live queue-aware and SwarmFlow are defaults as they become available.
- The dashboard labels the data as synthetic and identifies the static baseline. Each session retains its most recent valid submission. Draft edits and invalid policy selections leave that submission intact.
- The results view reports service availability. Submitted or draft settings are separate from the settings of the last displayed run.

### C02 · Build the map and playback projection

- **Plan target** 4–5 Dec 2026, Sri Lanka team schedule.
- **Depends on** A01 and early fork IDs.
- **Work** Use Plotly line edges, selectable markers and a simple picker/decision selector. Render directions, shared gates, closure, path and target. Implement frame reconstruction by event `seq`.
- **Relevant owned paths** `swarmflow/replay.py`, `swarmflow/ui/**`, `tests/ui/**`.
- **Acceptance and handoff** Step through a labelled test timeline with two equal timestamps. Verify map scale, keyboard-readable selection and explicit closure state.

#### C02 handoff

- Launch the [synthetic fork preview](../../tests/ui/replay_preview.py) with `python -m streamlit run tests/ui/replay_preview.py`. Event #12 accepts the route and event #15 admits the picker to the gate. Both occur at 0 ms. Event #16 marks both directed edges on the shared gate closed while the admitted picker is still traversing.
- The [replay panel](../../swarmflow/ui/replay_panel.py) accepts a map and an ordered event sequence. C04 can pass the service result's map and events with a run-specific widget key.
- Verified forward and backward playback, keyboard selection, picker marker selection, equal map scale, and the closure label in Chrome. The preview also fit a 390 px viewport.

### C03 · Build decision and trail panels

- **Plan target** 5–7 Dec 2026, Sri Lanka team schedule.
- **Depends on** A01, B01 trace examples.
- **Work** Candidate details, estimated walk/wait, chosen path, reason, observation age, used intents, trail reward and observed arrival if available. Handle free-flow and historical score as distinct labels.
- **Relevant owned paths** `swarmflow/ui/**`, `tests/ui/**`.
- **Acceptance and handoff** A/B can identify from the view which inputs changed a route. Empty and unavailable fields are handled without invented estimates.

#### C03 decision handoff

The inspector reads recommendation, candidate, response, gate exit and trail records through the current event sequence. It links candidates by request or decision ID and links an observed arrival only when a physical exit at the target matches the decision, an accepted move token or the same accepted picker, order, line and target after a replan. Candidate arrival, walk, wait and historical score have separate labels. Zero remains numeric when recorded and missing evidence is marked unavailable.

### C04 · Connect live service

- **Plan target** 6–8 Dec 2026, Sri Lanka team schedule.
- **Depends on** D03, integrated A04 + B02.
- **Work** Invoke D’s `run_wave`/`compare_wave` from form submit. Retain immutable results and replay cursor in session state. Point the actual app at the running engine.
- **Relevant owned paths** `app.py`, `swarmflow/ui/**`, `tests/ui/**`.
- **Acceptance and handoff** UI and CLI match canonical digest on one fixed configuration. Seeking events and switching policies reuse the completed run.

#### C04 service handoff

The dashboard resolves one workload and calls D03 on submission. A session retains the result, archive and each policy's replay position. The [live parity test](../../tests/ui/test_dashboard_results.py) uses the dashboard archive's exact map, manifest and configuration to run the CLI replay.

### C05 · Alerts, comparison and downloads

- **Plan target** 8–9 Dec 2026, Sri Lanka team schedule.
- **Depends on** D04, B07.
- **Work** Show hold, stale fallback, closure and invariant status. Connect D’s evidence archive. Distinguish metrics from live run and frozen held-out summary.
- **Relevant owned paths** `app.py`, `swarmflow/ui/**`, `tests/ui/**`.
- **Acceptance and handoff** Downloaded archive has the exact manifest, map and policy config. Precomputed results and current run are visibly labelled.

#### C05 evidence handoff

The current run table reads D02 metrics and keeps failed or incomplete waves visible. Playback shows closed directions, holds and recorded stale fallback. The ZIP button downloads D04's archive for the displayed run. Chrome downloaded the archive for an authored wave, and the map, workload, policy configuration and event digest matched its metadata. The frozen comparison view awaits D06 evidence.

### C06 · Deploy and smoke test

- **Plan target** 6 Dec preview, 10 Dec full 2026, Sri Lanka team schedule.
- **Depends on** D01 dependencies, C04 for live path.
- **Work** Deploy from GitHub to Streamlit Community Cloud with Python 3.12. Set dev preview and then the candidate branch. Record source revision and tested environment.
- **Relevant owned paths** `app.py`, `.streamlit/config.toml`, `docs/contributions/C-prototype.md`.
- **Acceptance and handoff** Signed-out preview opens early. Full candidate launches independently and runs normal, peak and an exception fixture without setup.

### C07 · Browser failure recovery and demo

- **Plan target** 11–13 Dec 2026, Sri Lanka team schedule.
- **Depends on** C05, C06, D06 traces.
- **Work** Test cold load, two concurrent sessions, selectors, ZIP and mobile-width readability. Prepare local fallback from the same commit. Write `C-prototype.md` and hand off recording cues.
- **Relevant owned paths** `tests/ui/**`, `docs/contributions/C-prototype.md`.
- **Acceptance and handoff** A teammate runs the candidate without help. D has the prototype write-up and verified trace IDs for the demo.

### C08 · Final viewer and link check

- **Plan target** 13–14 Dec 2026, Sri Lanka team schedule.
- **Depends on** C07, D07.
- **Work** Verify the prepared release link and commit, rehearse hosting explanation and independently check reviewer access.
- **Relevant owned paths** `docs/contributions/C-prototype.md`.
- **Acceptance and handoff** D includes the tested release link and short reviewer path in the submission. C independently opens the final folder.

## Interview evidence

Change the seed and run the real engine. Inspect a route and an exception, then download the matching ZIP and point to the shared CLI/service contract.

Before rehearsal, add the relevant PR or file, acceptance result and trace ID to the corresponding task. Use the final build's actual output when giving numbers or claiming that an exception is handled.

## Update log

| Date | Tasks | Review summary |
|---|---|---|
| 11 December 2026 | C01 | Streamlit interaction tests and desktop and mobile browser smoke checks passed. Member D’s review is pending. |
| 12 December 2026 | C02 | Replay and map acceptance passed. Ruff passed. The full suite passed with original Git line endings (89 passed, 2 D03 CLI skips). The Windows checkout converts A01's byte-checked fixture to CRLF. Member D's review is pending. |
| 13 December 2026 | C02–C05 | Carried forward the team’s map and replay work. Added the inspector, service connection and evidence download. Fixture tests verify event boundaries, per-policy replay positions and archive identity. Real engine parity awaits A04. |
| 13 December 2026 | C03–C07 | Verified the live fork, retry and replan displays, local Chrome sessions and CSV/ZIP parity. [Demo and open hosted checks](../contributions/C-prototype.md) |
| 13 December 2026 | C01–C08 | Verified simultaneous phone and laptop sessions, event focus, real downloads and the local demo. The brief permits project files. No cloud deployment is claimed. [Release checks](../submission/Release-checks.md) |
