---
name: swarmflow-benchmark
description: Tune SwarmFlow routing on development cases and run or audit fair paired policy benchmarks. Use for parameter adjustments, performance profiling, live-queue and no-trail ablations, the held-out suite, KPI calculation and evidence-backed claims about synthetic workloads.
---

# Benchmark and tune SwarmFlow

## Resolve the experiment

Read the actual CLI, suite definition, policy defaults and metric reducers. Read current project copies of the following sources when available. Use the Library originals when needed.

| Document and sections | Library file ID |
|---|---|
| Round 2 implementation architecture §§6–8 and §11 | `libfile_50c61aadaaa08191b3690866c5149b78` |
| Four-member implementation plan §§5, 7–9 | `libfile_0d2974dc0d908191ab7737c2864db372` |
| Technical stack and implementation guide §§7–8 | `libfile_79b2c327db048191b828b257749509e2` |

First verify a real static run and one adaptive fork or exception. Use `swarmflow-verify` when the invariant or deterministic replay gates are not established. A runnable code candidate, matching inputs and a measured export are prerequisites for a claimed result. If any are missing, supply the precise verification or run needed and distinguish illustrative fixture arithmetic from observations.

## Tune on development workloads

1. Identify the requested objective and preserve the paired static and live-queue comparators. Pick operational metrics and the walking guardrail before trying a variant. Use declared development seeds (originally 101–106). Use the fork for a mechanistic check and full waves to measure a change.
2. Establish baseline with the same map, workload, routing randomisation and runtime. If improving speed, time generation, decisions, trace/export and UI separately. Replace a measured hot spot and check that supposedly behaviour-preserving changes retain the expected canonical event digest.
3. Test a small and justified change to the relevant parameter or algorithm. Typical tuning knobs are the bounded candidate count, trail decay, score bounds or commitment horizon. Log the reason, configs, workload digests, directional outcome and invariant check for each trial. Keep clear, busy and sparse scenarios visible. Prefer the simpler configuration if improvement is negligible or the walking/fallback cost is unacceptable.
4. Freeze a candidate before using a held-out workload. If held-out findings inform tuning, label that block exploratory and choose a new independent seed block for confirmatory claims. If fixing a correctness defect without tuning from outcomes, disclose the fix and rerun the full paired suite under one new frozen revision.

## Hold conditions constant

Use one immutable manifest per scenario/seed across every policy. Freeze release times, order assignments, service durations, target order, map, closures and observation schedule. Use separate workload and policy RNG. Reset trails, queues and commitments per run. Confirm same version of simulator, reducers and environment. Compare `static`, `live_queue`, `ant_trails`, `swarm` and `swarm_no_trail`. The no-trail run changes only trail weighting, with matched random draws where contexts match and otherwise the same eligible graph, candidate budget and forecast.

The original planned suite `heldout_v1` is normal, peak, closure and sparse × seeds 1001–1020 × five policies, for 80 manifests and 400 planned runs. Read the current suite and distinguish planned, executed, completed and valid comparison counts. Run the implemented batch command into a fresh evidence directory. Record exact revision, Python/dependencies, manifest hashes, routing seeds, resolved defaults and command. If the suite fails partway, preserve completed records, diagnose and resume compatible work or rerun with a new clearly identified output set.

## Audit metrics before writing claims

| KPI | Measure on a completed wave | Original peak target versus paired static |
|---|---|---|
| Pick cycle time | Mean of return time minus dispatch time per completed order | ≤ 0.85× |
| Congestion wait | Gate-queue interval sum divided by completed orders. Include the queued part before cancellation and keep closure hold separate | ≤ 0.80× |
| Throughput | Completed orders divided by elapsed hours from first release to final return, including drain time | ≥ 1.10× |
| Walking distance | Actual metres travelled per completed order | ≤ 1.05× |

Treat targets as hypotheses. Retain invalid and unfinished runs with the reason and seed. Exclude those runs from valid full-wave ratios and disclose missing pairs. For zero baseline, report the absolute difference and leave the ratio undefined. Publish raw baseline and candidate figures, paired differences, scenario-wise median and range, and valid denominator. State which comparator each number uses. For a causal claim about trail weighting, check the matched no-trail comparison. A larger observed gain over static by itself only supports that comparison.

Deliver the config and revision, suite coverage, measured tables, export/reproduction command, at least one linked decision or event trace explaining a finding, and limitations. Describe the synthetic experiment as such. State where a live-queue policy or simpler router performed similarly or better. Hand frozen results to the report without converting simulation outcomes into warehouse savings.
