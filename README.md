# SwarmFlow

CyberPirates’ NEXUS 2026 Ideathon Round 2 project for congestion-aware routing in manual warehouse picking.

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

Select **Routing fork** and **Run comparison** for a quick replay. For a congestion example, choose **Peak congestion**, seed **101**, and inspect picker **P02** at its first decision. Download the ZIP to keep the exact inputs, events and measured results.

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

Run the development suite and preview the held-out inputs without executing them.

```bash
python -m swarmflow.cli batch --suite development_v1 --workers 4 --out runs/development-v1
python -m swarmflow.cli batch --suite heldout_v1 --plan-only --out runs/heldout-plan
```

The development suite uses seeds 101–106. The held-out suite reserves 1001–1020 for normal, peak, closure and sparse observations. After reviewing the development results and freezing a clean Python 3.12 release candidate, run the 400 waves outside CI.

```bash
python -m swarmflow.cli batch --suite heldout_v1 --workers 4 --out runs/heldout-v1
(cd runs/heldout-v1 && sha256sum --check --quiet checksums.sha256)
```

Use fresh output directories. Omit `--workers` for sequential execution. Start with `coverage.csv`, then read `paired_summary.csv` alongside `pairs.csv` and `metrics.csv`. The [evaluation notes](docs/contributions/D-evaluation.md) explain the targets, missing values and trace IDs.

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
