# SwarmFlow

CyberPirates’ NEXUS 2026 Ideathon Round 2 project for congestion-aware routing in manual warehouse picking.

Start with the [reviewer guide](docs/submission/Reviewer-README.md), [five-page report](docs/submission/SwarmFlow-Report.pdf) and [release checks](docs/submission/Release-checks.md). The prototype runs locally. All data and measured results are synthetic.

Across 20 peak workloads, SwarmFlow reduced queue waiting by **69.24%** and cycle time by **4.81%** against static shortest distance, with **1.34%** more walking. These are median paired changes. Removing trail weighting tied on all four peak medians. [See the comparison and its limits](docs/contributions/D-evaluation.md#held-out-results).

## Start here

| If you need to… | Open |
| --- | --- |
| Pick up a task, check its owner or see what ships first | [Four-member implementation plan](docs/SwarmFlow-Round-2-Four-Member-Implementation-Plan.md) |
| Check simulation rules, routing behavior or shared interfaces | [Round 2 implementation architecture](docs/SwarmFlow-Round-2-Implementation-Architecture.md) |
| Set up the development environment or check tooling and hosting decisions | [Technical stack and implementation guide](docs/SwarmFlow-Technical-Stack-and-Implementation-Guide.md) |
| Review the implementation workflow, CI, and first acceptance cases | [Implementation and acceptance](docs/acceptance-tests.md) |

## Run the checks

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --require-hashes -r requirements-dev.txt
python -m ruff check .
python -m pytest
```

[GitHub Actions](.github/workflows/ci.yml) runs the same checks on pull requests and pushes to `main`. The fork tests compare repeat runs, replay and Streamlit downloads for both static and SwarmFlow routing.

## Open the dashboard

```bash
python -m streamlit run app.py
```

Select **Routing fork**, **Bypass opportunity · 20 s wait** and **Run comparison**. In the SwarmFlow replay, compare the 36 s bypass with the 44 s direct forecast. At event 66 click junction **J** to inspect the original choice alongside the measured arrival. **Next decision** follows the recorded choices. Use the event shortcuts to inspect a closure, reopening, hold or stale fallback when present. **Held-out results** compares the frozen experiment with each baseline separately from the current live run. Download the ZIP for the inputs and events or the CSV for measured results. The [reviewer walkthrough](docs/contributions/C-prototype.md) includes the peak and closure examples.

## Run and reproduce a wave

The CLI and dashboard share the same simulator, routing policies and evidence encoder. A comparison runs `static`, `live_queue`, `ant_trails`, `swarm` and `swarm_no_trail` on one workload. Use `--policies static swarm` to select a subset.

```bash
python -m swarmflow.cli run --scenario fork_demo --seed 101 --policy static --out runs/fork-101
python -m swarmflow.cli compare --scenario peak --seed 101 --out runs/peak-101
python -m swarmflow.cli replay \
  --map runs/fork-101/zone_map.json \
  --manifest runs/fork-101/manifest.json \
  --config runs/fork-101/config.json \
  --out runs/fork-101-replayed
```

Each command writes to a fresh directory. A comparison writes one folder per selected policy and a shared `metrics.csv`. Use the same build and runtime for replay. Pass the original `events_sha256` from `run_metadata.json` as `--expect-events-sha256` to check that the event log reproduced.

An incomplete or failed wave, an invariant violation, or a replay digest mismatch returns exit code `1` and retains the evidence. An input, simulator availability, or output error returns exit code `2`.

## Evaluate the routing policies

Inspect the [recorded inputs](docs/submission/heldout_v1/plan.json) and [paired results](docs/submission/heldout_v1/paired_summary.csv) without running a batch. To check the snapshot, run the first command below. The other two run development and preview the evaluation plan.

```bash
(cd docs/submission/heldout_v1 && sha256sum --check checksums.sha256)
python -m swarmflow.cli batch --suite development_v1 --workers 4 --out runs/development-v1
python -m swarmflow.cli batch --suite heldout_v1 --plan-only --out runs/heldout-plan
```

The development suite uses seeds 101–106. The held-out study used seeds 1001–1020 on normal, peak, closure and sparse workloads. To reproduce all 400 waves outside CI, use the clean [measured revision](https://github.com/CSEKosmoCode/SwarmFlow/tree/ab30ced9b610d2b38ea0a85f9665a16bc374f652) and locked Python 3.12 environment. Reserve new seeds for confirmation if these results inform further tuning.

```bash
python -m swarmflow.cli batch --suite heldout_v1 --workers 4 --out runs/heldout-v1
(cd runs/heldout-v1 && sha256sum --check --quiet checksums.sha256)
```

Use fresh output directories. Omit `--workers` for sequential execution. Start with `coverage.csv`, then read `paired_summary.csv` alongside `pairs.csv` and `metrics.csv`. The [evaluation notes](docs/contributions/D-evaluation.md) explain the targets, missing values and trace IDs. The [cycle and throughput bounds](docs/contributions/D-evaluation.md#can-routing-alone-reach-the-peak-targets) show what the fixed workloads allow even with zero queueing.

To check how often trail weighting changed a decision, audit one saved SwarmFlow run on the same build.

```bash
python -m benchmarks.search_audit --run runs/development-v1/peak/101/swarm --out runs/peak-101-search.csv
```

The [routing study](docs/contributions/Routing-research.md) explains the time-dependent shortest-path check, matched no-trail comparison and development-only forecast trial. The [held-out audit](docs/contributions/Routing-research.md#held-out-decision-audit) compares predicted arrivals on the same 22,464 decisions. Use the paired waves for operational results.

## Member progress

| Member | Responsibility | Tracker |
| --- | --- | --- |
| A | Simulator and warehouse domain | [Member A progress](docs/progress/SwarmFlow-Member-A-Progress.md) |
| B | Routing and ant-inspired mechanism | [Member B progress](docs/progress/SwarmFlow-Member-B-Progress.md) |
| C | Reviewer experience and hosting | [Member C progress](docs/progress/SwarmFlow-Member-C-Progress.md) |
| D | Evaluation and release | [Member D progress](docs/progress/SwarmFlow-Member-D-Progress.md) |

## Codex skills

- [swarmflow-implement](.agents/skills/swarmflow-implement/SKILL.md) for implementing or repairing an assigned task.
- [swarmflow-verify](.agents/skills/swarmflow-verify/SKILL.md) for checking the simulator, policies, CLI, dashboard and replay together.
- [swarmflow-benchmark](.agents/skills/swarmflow-benchmark/SKILL.md) for tuning on development workloads and auditing held-out comparisons.
- [swarmflow-submit](.agents/skills/swarmflow-submit/SKILL.md) for reviewing the prototype, evidence, report and video before submission.
