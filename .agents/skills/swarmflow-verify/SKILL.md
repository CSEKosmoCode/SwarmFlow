---
name: swarmflow-verify
description: Verify integrated SwarmFlow prototype behaviour through the simulator, policies, CLI, dashboard and exported replay. Use for SwarmFlow smoke tests, regressions, event ordering, closure and telemetry fallback, trace invariants, digest parity and gate G1–G3 readiness.
---

# Verify SwarmFlow

## Resolve candidate and acceptance criteria

Find the active repository or supplied candidate, current build identity, Python environment and available entry points. Read the current acceptance criteria and relevant code/tests. Prefer the project's current documents and use these originals when the working copy is unavailable.

| Document and sections | Library file ID |
|---|---|
| Round 2 implementation architecture §§4–11 | `libfile_50c61aadaaa08191b3690866c5149b78` |
| Four-member implementation plan §§2–3 and §§8–9 | `libfile_0d2974dc0d908191ab7737c2864db372` |
| Technical stack and implementation guide §§7–9 | `libfile_79b2c327db048191b828b257749509e2` |

Match the verification to the task or release gate. Verify the smallest runnable slice first. Report separately on checks that passed, failed or could not run. Test fixtures can verify mechanisms when labelled; a mocked dashboard or an exported screenshot does not establish that the live Run action works.

## Integrated checks

Use the current architecture and any explicitly accepted revisions for expected values. Check the boundaries affected by the change and the full route-to-evidence path for a candidate.

| Boundary | Observable check |
|---|---|
| Map, dispatch and physical gates | Each dispatched order follows its fixed line sequence and has a completion or explicit terminal failure. Directed edges and closures are respected. Opposite-direction trolley requests sharing one physical gate respect FIFO and capacity |
| Same-timestamp phases | Control/expiry, state transitions and existing queue admissions, observation delivery, junction decisions, and new gate requests occur in the agreed order. A close at the same time as an exit prevents a new entry. An accepted intent is visible to later same-time decisions without granting capacity |
| Route choice | Run the controlled fork. Under the original fixture, 24 m direct beats a clear 36 m bypass. An observed 20 s wait gives 44 s direct versus 36 s bypass. Closing both routes yields a hold. Compare forecast and actual movement separately |
| Observations and commitments | Dropped telemetry and future manifest data stay outside policy input. Check the 1,499/1,500 ms freshness boundary under the original config, fresh-data recovery, de-duplication of already visible move tokens, expiry and decline |
| Trail and ablation | Only delivered completed passages update trail memory. Direction and target are separate trail keys. Under the same decision context the no-trail mode substitutes a constant lookup and retains the other search and forecast settings |
| Disruption | Test an already admitted trolley draining in simulation, queued cancellation with logged wait, no later admission to the closed edge, and reopen recovery from a disconnected hold |
| Replay and exports | Use the same manifest, resolved config, implementation and runtime for repeat runs. Compare canonical event SHA-256, not ZIP hashes or build timestamps. Join decision, gate, observation and order IDs back to the exported evidence |
| UI | Open the real app when available. Change scenario/seed, run, seek by ordered events, inspect a candidate, see the closure/stale state and download the evidence. Compare with the CLI using identical inputs and the same build. Distinguish a history-based score from a live ETA |

## Commands and diagnosis

Read the current CLI help or test configuration before executing. Use a fresh run directory so existing evidence stays identifiable. In the planned interface, a starting sequence is:

```bash
python -m pytest
ruff check .
python -m swarmflow.cli run --scenario fork_demo --seed 101 --policy static --out runs/verify-fork
python -m swarmflow.cli compare --scenario peak --seed 101 --out runs/verify-peak
```

Use the implemented `replay` command with the exported map, manifest and resolved config. Check terminal status and invariants before considering speed. For a mismatch, locate the earliest differing sequence or input, with task, gate or decision ID. Identify whether the divergence arises in fixture generation, physical state, public observation, policy choice, reducers, encoding or UI projection. Use the plan's A/B/C/D ownership in the handoff.

For a verification request, preserve the candidate and report defects. If the user asks to repair them, make the owning patch under `swarmflow-implement` and rerun the checks that establish the fix. Give the version, commands, observed outcomes, security/privacy exceptions found where relevant, and precise blockers. Use `swarmflow-benchmark` for performance claims over paired seeds and `swarmflow-submit` for external reviewer readiness.
