# SwarmFlow evaluation

## Scope and reproduction

These results describe synthetic **development** workloads on the local build based on `9dcd424` with uncommitted review changes. The runtime was CPython 3.12.16 with the locked development dependencies. The separate [held-out results](#held-out-results) use clean revision `ab30ced`. The dirty revision marker identifies the base commit only.

```bash
python -m swarmflow.cli batch --suite development_v1 --workers 4 --out runs/development-v1
python -m swarmflow.cli batch --suite heldout_v1 --plan-only --out runs/heldout-plan
```

Use fresh output paths. The [release command](../../README.md#evaluate-the-routing-policies) records the actual Git revision, runtime, dependency lock hashes, map and manifest digests, realised hot-pick proportions and resolved policy configurations in `plan.json`. A preview enumerates inputs without running policies. Freeze the build before executing the reserved seeds. Re-run the complete matrix after correctness changes. If held-out outcomes guide tuning, reserve a fresh block for confirmation.

Every policy gets a new session and the same order assignments, line sequence, service durations, releases, closures and observation schedule for a given scenario and seed. The routing seed equals the workload seed. Sampling uses the workload digest and separate policy-side random draws. Both swarm modes use identical parameters. Only the full mode weights its search with learned trails.

## Reading the evidence

| File | Check |
| --- | --- |
| `coverage.csv` | Planned runs, emitted traces, terminal statuses, invariant failures and valid counts per scenario and policy. A completed trace can still fail an invariant. |
| `metrics.csv` | Per-run measurements, workload bounds, diagnostics, run ID, event digest and path to the raw export. For a crash before a trace exists, inspect the reason and empty evidence field. |
| `pairs.csv` | Baseline and candidate run IDs, original values, candidate minus baseline, ratio and target for each applicable seed. |
| `paired_summary.csv` | Minimum, median and maximum of the raw values and paired changes, with separate valid-pair and ratio counts. |
| `checksums.sha256` | File hashes for the plan, reports and individual exports. Run the check from the batch directory. |

Only fully completed, invariant-passing waves enter a comparison. A zero baseline keeps its absolute difference and leaves the ratio blank. Peak targets apply to the median of per-seed ratios for SwarmFlow against static. Report how many seeds meet each target alongside that median. A missing value never counts as a measured zero.

Queue time includes waiting until admission or cancellation. Holds are separate. Cycle time runs from dispatch to return. Throughput includes time from first release through the last return. Walking counts exited edges in both directions. The [metric reducer](../../swarmflow/metrics.py) uses the same trace as the dashboard.

## Development results

Seeds 101–106 produced 24 distinct manifests, 120 completed waves and 2,880 order returns. Every wave passed its invariants. The six peak workloads placed 257 of 432 pick lines at the four hot bays. The table shows the median paired percentage change for SwarmFlow against static, with six valid pairs in every cell.

| Scenario | Cycle time | Queue wait | Throughput | Walking |
| --- | ---: | ---: | ---: | ---: |
| Normal | −3.59% | −72.45% | +4.08% | +0.41% |
| Peak | −6.22% | −71.30% | +8.56% | +1.66% |
| Closure | −5.52% | −72.78% | +7.67% | +2.04% |
| Sparse | −5.16% | −59.16% | +4.71% | +1.24% |

| Peak metric | Median paired ratio and range | Proposed target | Seeds meeting it |
| --- | ---: | ---: | ---: |
| Cycle time | 0.938 (0.894–0.958) | ≤ 0.85 | 0/6 |
| Queue wait | 0.287 (0.182–0.369) | ≤ 0.80 | 6/6 |
| Throughput | 1.086 (1.055–1.154) | ≥ 1.10 | 2/6 |
| Walking | 1.017 (1.000–1.024) | ≤ 1.05 | 6/6 |

For context, here are the peak medians in operational units. The change column is the median of six within-seed differences. Computing the difference between the two separate medians can give another value.

| Peak metric | Static | SwarmFlow | Paired change |
| --- | ---: | ---: | ---: |
| Cycle seconds/order | 157.270 | 148.148 | −9.772 |
| Queue seconds/order | 15.615 | 4.732 | −10.596 |
| Orders/hour | 85.911 | 93.252 | +7.341 |
| Metres/order | 120.50 | 123.25 | +2.00 |

Against live queue routing, peak median cycle time fell 1.65% and throughput rose 3.17%. The peak median ratio against `swarm_no_trail` was 1.000 on every KPI. The development results support a queueing benefit over static. They do not establish an independent median benefit from trail weighting or savings at a real warehouse.

## Can routing alone reach the peak targets?

**The 15% cycle-time target is unreachable on these six fixed peak workloads.** With every gate open and every queue removed, the median paired cycle ratio is still at least 0.8974. This limits the possible reduction to 10.26%. Only seed 101 has enough theoretical room for a 15% reduction. The measured reduction is 6.22%. We kept the original targets, order sequence and workloads.

The [batch calculation](../../benchmarks/batch.py) finds the fastest directed travel time from packing through the assigned pick points in order and back to packing. It adds every required service duration. Averaging these minimum durations gives `cycle_floor_s`. As an independent check, each of the 144 peak static order cycles minus its actual queue time equaled this calculation for that order.

For `throughput_ceiling_orders_per_hour`, each picker can start the next assigned order only after its release and the previous return. The earliest possible last return across all pickers sets the minimum wave duration from first release. Both bounds deliberately ignore contention and closures. Neither is an observed KPI or a guarantee that all pickers could realize the bound simultaneously.

| Peak seed | Minimum s/order | Floor ÷ static cycle | Maximum orders/h | Ceiling ÷ static throughput |
| --- | ---: | ---: | ---: | ---: |
| 101 | 142.580 | 0.8485 | 96.367 | 1.2155 |
| 102 | 146.939 | 0.9181 | 94.848 | 1.1294 |
| 103 | 148.128 | 0.8591 | 90.878 | 1.1751 |
| 104 | 138.715 | 0.8979 | 100.860 | 1.1099 |
| 105 | 134.380 | 0.8969 | 102.900 | 1.1215 |
| 106 | 138.341 | 0.9067 | 97.732 | 1.1126 |

To reproduce the ratios, filter the batch `metrics.csv` to valid `peak` rows with `policy_id=static`. Divide each row's bounds by its measured `pick_cycle_time_s` and `throughput_orders_per_hour`, respectively. Take the median of each ratio column. The throughput ceiling ratio is 1.1254. A 10% throughput improvement remains possible under this bound. It was achieved on two seeds. The held-out bounds below use their own 20 workloads.

## Verification record

The [boundary tests](../../tests/evaluation/test_batch.py) check the inclusive walking ceiling at 1.05× and above it. The development `paired_summary.csv` matches the corrected earlier report byte for byte, with SHA-256 `96e3bf80f2bfee7df7493ceaa7d3ea4f865dc34dd99cfaa1dbce074848d8bd61`.

The latest development batch passed all 1,085 file checksums. Two runs of the default configuration reproduced all 120 event digests. Relative to the earlier build, recommendations from ant sampling now include an optional `sampling` object. Removing only that object for the regression check recovered every earlier event digest. Keep the original files intact and use the recorded digest from the build being replayed. A run ID alone does not identify the source revision.

Independent calculations from the order CSVs matched all four KPIs for every wave. The local Streamlit test client displayed the same rounded KPIs and downloaded matching files for all five policies on peak seed 101 and for SwarmFlow on closure and sparse seed 101. Signed-out testing of the deployed build remains with C.

## Decisions to inspect

- **Peak 101.** In `wave-da75fb5cb078d1fa341b`, event 13 publishes P01's accepted route. Decision `decision:P02:d1` at event 15 forecasts arrival at 54 s via A3 and 72 s via the shortest-distance seed. P02 begins service at 54 s in event 225. Static run `wave-e17be2990adba38495de` reaches the same bay at 72 s in event 222. The no-trail variant also reaches it at 54 s.
- **Peak 103.** Live queue routing averaged 154.820 s per order against SwarmFlow's 155.202 s. In `wave-e828138e9bd0634ef439`, decision `decision:P02:d25` at event 1211 predicts an 18.085 s wait at the A3 middle gate. Event 1280 records that wait. The alternate via A2 had a later forecast with P04's commitment. Even an accurate local estimate can accompany a slower wave.
- **Sparse 101.** In `wave-763bdaebb50211f0b3f1`, event 249 records static fallback at `decision:P02:d5` with observation age 1,739 ms. Across the six sparse runs SwarmFlow recorded 378 stale fallbacks.

To check the first example, use the saved map, manifest and configuration from the same build.

```bash
run=runs/development-v1/peak/101/swarm
python -m swarmflow.cli replay --map "$run/zone_map.json" \
  --manifest "$run/manifest.json" --config "$run/config.json" \
  --expect-events-sha256 64c4501e5bb8fef007dbd2a2e2d202b89fe28d1b5ea14a9914f5184827605015 \
  --out runs/peak-101-replay
```

A detour in the diagnostics means the chosen route differs from the permitted shortest-distance candidate. Distinct alternatives count the additional paths in each recommendation. The batch sums `ant_attempts`, `completed_ant_walks` and `new_ant_paths` separately. The first two include duplicate walks. The third counts unique additions beyond the deterministic candidates at each decision. The [routing study](Routing-research.md) compares these candidates with constant weights and the earliest FIFO arrival.

## Held-out results

The clean [engine revision](https://github.com/CSEKosmoCode/SwarmFlow/tree/ab30ced9b610d2b38ea0a85f9665a16bc374f652) ran the [frozen plan](../submission/heldout_v1/plan.json) on CPython 3.12.16. The preview matched the execution plan. Four scenarios × 20 seeds × five policies yielded [400 valid waves](../submission/heldout_v1/coverage.csv), no failures, no incomplete runs and no invariant issues. Each group shared a manifest. The 9,600 order completions include repetitions across policies.

All 3,605 batch file digests passed. An independent reduction checked per-order dispatch, return, wait, distance and hold, recomputed throughput from release to last return, and checked 2,240 [matched rows](../submission/heldout_v1/pairs.csv) and 112 [summaries](../submission/heldout_v1/paired_summary.csv) against the [metrics](../submission/heldout_v1/metrics.csv). The published directory contains five compact batch files, a separate matched search audit and their checksums. The raw event logs remain in the local evidence archive. Paths in the metrics CSV resolve from its `heldout/` directory.

Each figure below is the median of 20 per-seed ratios, minus one. Lower is better except for throughput. An improvement against static can come from current queues, forecasts or candidate search. Only the constant-trail comparison removes just the trail weights.

| Scenario | Baseline | Cycle | Queue wait | Orders/hour | Walk |
| --- | --- | ---: | ---: | ---: | ---: |
| Normal | Static | −3.88% | −82.79% | +4.08% | +0.79% |
| Peak | Static | −4.81% | −69.24% | +6.79% | +1.34% |
| Closure | Static | −4.71% | −69.26% | +6.18% | +1.55% |
| Sparse | Static | −4.10% | −60.22% | +4.69% | +1.22% |
| Peak | Live queue | −0.98% | −12.02% | +0.98% | −0.40% |
| Peak | Historical ant trails | −7.43% | −71.74% | +9.26% | +1.06% |
| Peak | SwarmFlow without trails | 0.00% | 0.00% | 0.00% | 0.00% |

### Original peak thresholds

The first two columns of measurements are separate medians. Differences use candidate minus static within each seed. The median difference can differ from subtracting the first two columns.

| Measure | Static | SwarmFlow | Median difference [min, max] | Target | Seeds meeting it |
| --- | ---: | ---: | ---: | ---: | ---: |
| Cycle s/order | 154.64 | 146.57 | −7.45 [−15.10, −2.50] | ≤0.85× | 0/20 |
| Queue s/order | 14.07 | 4.38 | −9.20 [−18.10, −4.30] | ≤0.80× | 20/20 |
| Orders/hour | 86.40 | 90.94 | +5.74 [+0.74, +10.31] | ≥1.10× | 2/20 |
| Walk m/order | 119.25 | 120.50 | +1.50 [+0.50, +3.00] | ≤1.05× | 20/20 |

For each peak seed, divide the static row’s free-flow cycle floor and throughput ceiling by their corresponding measured values. The medians are 0.9111× and 1.1060× respectively. The 15% cycle reduction exceeds the best possible routing-only median reduction of 8.9%. The throughput target remained possible under the optimistic bound. Both original targets were missed.

Compared with live queue routing, peak cycle improved on 14 seeds, tied on three and worsened on three. Against the constant-trail variant the counts were one, 17 and two. The [two trace examples](B-routing.md#frozen-decisions-and-counterexamples) show both a successful forecast and a worse wave. The data justify measuring queue delays and bypass feasibility at a site before proposing operational use. They give no measured financial benefit or evidence that a warehouse should deploy trail weighting.

### Reproduce peak 1001

Use a fresh directory. The CLI run and replay below reproduce exactly the event bytes for `wave-968acb0d87426984f899` on the measured build. Build metadata can differ in a working copy or extracted ZIP.

```bash
run=runs/check-peak-1001
python -m swarmflow.cli run --scenario peak --seed 1001 --policy swarm --out "$run"
python -m swarmflow.cli replay --map "$run/zone_map.json" \
  --manifest "$run/manifest.json" --config "$run/config.json" \
  --expect-events-sha256 5d0e470f72e5764e5f7fefd11d4408d40142705e3b6d394263dc40ef3ed19be8 \
  --out runs/check-peak-1001-replay
```

### How often could a bypass help?

The proposal asks whether delays exceed the added walk. In the 20 normal and 20 peak static waves, inspect each queued admission. Remove **all directions of that physical gate**, find the shortest remaining directed path between the two endpoints and subtract the original segment length. At 1 m/s each extra millimetre costs one millisecond. Require the recorded queue wait to exceed that time strictly. A tie or an unreachable bypass does not qualify.

| Static workload | Queued admissions | Wait exceeded extra walk | Distinct orders with at least one such wait |
| --- | ---: | ---: | ---: |
| Normal | 365 | 131 | 113 of 480 |
| Peak | 527 | 195 | 163 of 480 |

In the project ZIP, filter `examples/static-bypass.csv` to `exceeds_threshold=True`. Count rows for admissions and distinct (scenario, seed, order ID) combinations for orders. Each sequence number points to a `GATE_ADMIT` in the corresponding static trace. We cross-checked each wait against the queue event with the same move token and independently computed the bypass costs by edge relaxation. Available alternatives cost an extra 12 or 24 seconds on this map.

This screen assumes an empty bypass. The alternative could have a queue and sending more pickers there would change it. Use the paired wave measurements for impact.
