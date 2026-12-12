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

[GitHub Actions](.github/workflows/ci.yml) runs the same checks on pull requests and pushes to `main`. The full-wave CLI acceptance cases activate when Member A's A04 simulator entry point lands.

## Run and reproduce a wave

The CLI calls the shared service for dashboard integration. Live execution requires A04. The current policy registry offers `static`.

```bash
python -m swarmflow.cli run --scenario fork_demo --seed 101 --policy static --out runs/fork-101
python -m swarmflow.cli compare --scenario peak --seed 101 --policies static --out runs/peak-101
python -m swarmflow.cli replay \
  --map runs/fork-101/zone_map.json \
  --manifest runs/fork-101/manifest.json \
  --config runs/fork-101/config.json \
  --out runs/fork-101-replayed
```

Each command writes to a fresh directory. A comparison writes one folder per selected policy and a shared `metrics.csv`. Use the same build and runtime for replay. Pass the original `events_sha256` from `run_metadata.json` as `--expect-events-sha256` to check that the event log reproduced.

An incomplete or failed wave, an invariant violation, or a replay digest mismatch returns exit code `1` and retains the evidence. An input, simulator availability, or output error returns exit code `2`.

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
