---
name: swarmflow-implement
description: Implement or repair a SwarmFlow Round 2 feature in its assigned repository area using the current member plan, architecture, tech stack and acceptance criteria. Use for SwarmFlow task IDs, contract changes, code review for plan drift, and scoped fixes across the simulator, routing, dashboard, or application service.
---

# Implement SwarmFlow

## Resolve the task against current project sources

Read the active repository instructions, status, affected code, tests and normal entry point. Match the request to the current task or issue and its owner, paths, prerequisites, observable acceptance criterion and affected consumers. Use the plan for assignments and dependency order, the architecture for behaviour and the tech stack for runtime and tooling. Use copies explicitly named by the user or present in the active project as the current working documents. Otherwise resolve these Library originals.

| Document and sections | Library file ID |
|---|---|
| Four-member implementation plan §§2–8, then requested task | `libfile_0d2974dc0d908191ab7737c2864db372` |
| Round 2 implementation architecture §§3–11 as applicable | `libfile_50c61aadaaa08191b3690866c5149b78` |
| Technical stack and implementation guide §§1–9 as applicable | `libfile_79b2c327db048191b828b257749509e2` |

If the current plan and code disagree, inspect the relevant issue, merged contract and tests before deciding which is stale. Record a deliberate contract revision and its consumer compatibility when the change is in scope. Surface unresolved changes of ownership, behaviour or output schema. Keep the plan or stack unchanged during an ordinary implementation task.

## Preserve ownership and contracts

| Owner | Boundary to preserve |
|---|---|
| A · Simulator | Own the hidden physical state, deterministic clock, directed admission, shared-gate capacity, closures, observation delivery and canonical physical trace |
| B · Routing | Consume read-only public decision contexts and authorised policy notices. Keep each policy's forecasts, commitments and trails local to that run. Emit a decision, reason and trace evidence |
| C · Dashboard | Use the same service that the CLI uses. Render a projection of the canonical trace. Keep UI selection and playback state out of the routing and metric computations |
| D · Service and evidence | Compose isolated runs, validate results, derive KPIs from the event trace and use one evidence codec for the CLI and dashboard ZIP |

Use the current plan's exact path assignments, including per-owner tests. Implement in the requested task's assigned area. If another owner must change an interface, state the smallest contract delta and handoff. Work against an agreed fixture or adapter in your area while the upstream change is pending. For an authorised cross-owner change, make the shared path ownership explicit and land the interface before its consumers.

Keep stable IDs, integer milliseconds and millimetres, gate-versus-edge identity, and deterministic ordering. Check existing fixture and export compatibility when adding fields, using sensible defaults where previous records are supported. Coordinate a version change for incompatible meanings or required fields. Preserve the prototype stack and focus on one live reviewer workflow. Use the planned pilot services only if the task explicitly concerns later integration.

## Build, verify and hand off

1. Establish the current behaviour through the real entry point or closest runnable slice. For a fix, reproduce the failing condition and locate the first owner boundary where the result diverges. For a feature, agree one discriminating acceptance check before changing files.
2. Make the smallest coherent patch that delivers the user-requested behaviour in the normal path. Reuse existing DTOs, serializers, scenarios and tests. Keep examples, fixtures and preview data separate from the real reviewer run.
3. Run the applicable owner tests, lint and affected CLI or UI smoke using commands actually implemented in the checkout. For changes crossing a boundary, exercise both producer and consumer. Use `swarmflow-verify` when the work changes simulator-to-policy order, CLI/dashboard parity, recovery or exports. State any check blocked by missing code, dependencies or a peer handoff.
4. Review the diff for unrelated paths and for interface drift. Handoff the task ID, revision or exact changed files, reproduction command, observed result, follow-on owner and pending verification. If a member role is confirmed and tracker updates are requested, use `swarmflow-progress` on its scoped tracker.

Useful distinctions: accepting a route publishes intent and still requires physical gate admission. Delivered telemetry can influence learning; suppressed outcomes remain hidden. A dashboard chart can explain a decision only through shared decision and event records.
