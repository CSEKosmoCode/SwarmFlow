# What does trail weighting change?

On 24 synthetic development waves, trail weighting changed the set of candidate routes at **4,457 of 6,726** sampled decisions. It changed the selected route 25 times. Three changes improved the estimated arrival, five delayed it and 17 tied. The [paired wave results](D-evaluation.md#development-results) show a peak queueing advantage over static routing. They give no independent median advantage to the trail weights on those six peak workloads.

## Why measure these effects separately?

- **Picker blocking.** Van Gils, Caris and Ramaekers [study narrow-aisle order picking](https://www.msc-les.org/proceedings/hms/2017/HMS2017_53.pdf) with storage and routing decisions that affect both travel and waiting. We freeze item locations, picker assignments and pick order. This isolates routing and lets us measure the extra metres walked to avoid a queue. Real warehouse dimensions, human behavior and storage changes would need separate validation.
- **Ant-inspired exploration.** Dorigo and Gambardella's [Ant Colony System](https://doi.org/10.1109/4235.585892) combines probabilistic choices, local information and learned trail strength. Di Caro and Dorigo's [AntNet](https://arxiv.org/abs/1105.5449) uses traffic feedback for adaptive routing in a communications network. In SwarmFlow, only delivered physical passages reinforce the directed edge and target. The reward is walking time divided by walking plus queue time. A virtual walk can propose a path but never earns a reward. The full policy ranks candidates by forecast arrival. The historical-only comparator uses a unitless score.
- **Matched randomness.** Following the synchronization principle in Glasserman and Yao's [guidelines for common random numbers](https://business.columbia.edu/sites/default/files-efs/pubfiles/4261/glasserman_yao_guidelines.pdf), the sampler keys each walk by workload digest, routing seed, picker, decision ordinal and attempt. Independent runs can still reach different junctions. The diagnostic reuses the exact state that the full policy faced. It measures local influence without assuming a variance reduction or an identical later trajectory.

## How the audit works

The [search audit](../../benchmarks/search_audit.py) runs from exported inputs. The full policy drives the simulator. A second policy sees the same public context, accepted movements, replacements, cancellations and expiries. It uses constant trail weights. The audit compares distinct paths and winners before any movement resulting from that recommendation. It skips holds and fallback decisions. A failed evaluation, mismatched run ID or different event digest stops publication.

A third calculation uses the FIFO time-dependent shortest-path method described in Brian Dean's [survey](https://people.csail.mit.edu/bdean/tdsp.pdf). The search starts at the decision time. For each outgoing edge, it evaluates queue wait at the earliest forecast arrival at the current junction and adds traversal time. The priority queue keeps the earliest arrival per node.

For a fixed [queue forecast](../../swarmflow/forecast.py), a later arrival considers the same or more accepted intents. Each additional job replaces the earliest available gate slot with a finish time at least as late. A picker arriving later therefore cannot exit that edge earlier. This FIFO property permits one earliest label per junction. A new closure, fresh snapshot or another picker's later decision can change the forecast. The calculation bounds the local search error within this model. It cannot establish the best realized wave.

## Reproduce the checks

Use Python 3.12 with the [locked dependencies](../../README.md#run-the-checks) and a fresh directory for each command. Use the same code for recording and auditing.

```bash
python -m swarmflow.cli batch --suite development_v1 --workers 4 --out runs/development-v1
(cd runs/development-v1 && sha256sum --check --quiet checksums.sha256)
for scenario in normal peak closure sparse; do
  for seed in 101 102 103 104 105 106; do
    python -m benchmarks.search_audit --run "runs/development-v1/$scenario/$seed/swarm" \
      --out "runs/search-audit/$scenario-$seed.csv" || exit 1
  done
done
```

The CSV times are absolute simulation milliseconds. `trail_delta_ms` is the full policy's forecast minus the no-trail forecast on this same decision. A negative value favors the full policy. `search_gap_ms` is its forecast minus the earliest FIFO forecast. All 24 replays matched the original event hashes and reproduced the same diagnostic rows on repeat.

| Scenario | Sampled decisions | Different sets | Different winners | Earlier ETA | Later ETA | Positive search gaps | Largest gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Normal | 1,960 | 1,351 | 11 | 1 | 4 | 5 | 11.092 s |
| Peak | 1,716 | 1,190 | 8 | 0 | 1 | 1 | 6.085 s |
| Closure | 1,726 | 1,201 | 4 | 2 | 0 | 0 | 0 s |
| Sparse | 1,324 | 715 | 2 | 0 | 0 | 1 | 3.536 s |
| Total | 6,726 | 4,457 | 25 | 3 | 5 | 7 | 11.092 s |

These are decisions within 24 waves. Neighboring decisions for the same stop are correlated. A tie in predicted arrival can still change which gate is used.

- **Closure 101**, `wave-3a988aa528b7eeca941e`, `decision:P04:d21`. Heading for packing, the trail-weighted search found an arrival at 306.074 s. Constant weights gave 306.957 s. The FIFO calculation agreed with the earlier arrival.
- **Peak 103**, `wave-e828138e9bd0634ef439`, `decision:P02:d25`. SwarmFlow forecast 320.689 s at A3-P36. The control found 314.604 s, which matched the FIFO calculation. The 6.085 s gap concerns one forecast. Adding it to the measured cycle time would double count the movement.

Across the 24 full-policy waves, 161,424 virtual walks were attempted and 135,123 reached their targets. They added 47,609 distinct paths beyond the deterministic seeds, counted separately at each decision. The [sampling tests](../../tests/routing/test_trails.py) include attempts that exhaust their hop limit. The [audit tests](../../tests/evaluation/test_search_audit.py) cover damaged evidence and duplicate learning. The [fork checks](../../tests/routing/test_forecast.py) cover downstream queues and unreachable targets.

## Development trial with a shorter commitment horizon

A 24 s forecast horizon covers one direct fork crossing. The hypothesis was that ignoring more distant projections could reduce stale detours. We looked for shorter cycles and higher throughput with walking at or below 1.05 times paired static. Both swarm variants used the same horizon, 8 s expiry grace and 24 attempts. The other three comparators and all 24 workload digests matched the default run.

```bash
python -m swarmflow.cli batch --suite development_v1 --workers 4 \
  --commitment-horizon-ms 24000 --out runs/development-24s
(cd runs/development-24s && sha256sum --check --quiet checksums.sha256)
```

Both configurations passed 120 of 120 waves. Compare by scenario, workload digest and policy. For each scenario, the median paired change from 60 s to 24 s was zero on all four KPIs for both swarm variants. SwarmFlow changed on two workloads. Normal 104 improved by 1.180 s per order, while peak 101 slowed by 1.051 s per order and lost 0.764 orders/hour. Sparse fallback counts remained 378. The peak walking ratio against static stayed at 1.017. We retained the 60 s default. The CLI rejects horizon overrides on the held-out suite.

For the local development build based on `9dcd424` with uncommitted changes, the default and trial `paired_summary.csv` hashes were `96e3bf80f2bfee7df7493ceaa7d3ea4f865dc34dd99cfaa1dbce074848d8bd61` and `7c49c7900ac06bbd7f3dd57a5c719ef23c030af87bea2b1b303c2a71fe0fd9ca`. The per-wave configurations and manifest digests are in each batch's `plan.json`. No held-out wave contributed to this choice.

## Held-out decision audit

After the study we replayed all 80 SwarmFlow runs and verified their original event hashes. At every sampled decision, we used the same permitted graph, queues, accepted plans, draw keys and search budget for a second search with constant trail scores. Only the full policy controlled the simulation. Holds and fallbacks have no sampled alternatives. The [per-run audit](../submission/heldout_v1/search_audit.csv) is separate from the measured wave outcomes.

| Scenario | Decisions | Different candidate set | Different winner | Earlier forecast | Later forecast | Earliest forecast found |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Normal | 6,449 | 4,598 | 24 | 7 | 4 | 6,438 |
| Peak | 5,788 | 4,017 | 24 | 1 | 6 | 5,777 |
| Closure | 5,809 | 3,996 | 22 | 2 | 5 | 5,798 |
| Sparse | 4,418 | 2,434 | 12 | 0 | 1 | 4,415 |
| All | 22,464 | 15,045 | 82 | 10 | 16 | 22,428 |

For the 82 changes of winner, 56 arrival forecasts tied. The final column checks the selected arrival against time-dependent Dijkstra under the same FIFO forecast. It measures local search accuracy. Real gate queues evolve after each choice.

For example, on peak 1009, `decision:P03:d39` predicted 612.258 s with trail weighting and 614.776 s with constant weights. The latter route was hypothetical. SwarmFlow still lost that wave to live queue routing. See the [order-level counterexample](B-routing.md#frozen-decisions-and-counterexamples).

To reproduce, use the [development audit loop](#reproduce-the-checks) with seeds 1001–1020 and the corresponding held-out run folders. The project ZIP includes the resulting CSVs in `examples/search/`. Group by run ID, count true values in `candidate_set_changed` and `winner_changed`, then count negative and positive `trail_delta_ms` values and zero `search_gap_ms` values. These decisions share simulated histories and are not independent trials.
