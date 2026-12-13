# Round 2 release checks

**13 December 2026 · CyberPirates · Local project-file candidate**

The [Round 2 plan](../SwarmFlow-Round-2-Four-Member-Implementation-Plan.md) assigns technical checks and independent approvals separately. The project uses roles A–D. There is no Streamlit deployment. The Round 2 brief, page 4, allows project files accompanied by a narrated demonstration. The [public source](https://github.com/CSEKosmoCode/SwarmFlow/tree/69e91a8d9910e3382d60edf4027c53b8d8d7ee19) returned HTTP 200 without a login. It is a source link. The complete local UI shown in the video is in the adjacent project ZIP.

## Candidate and handoff

| Item | Evidence | Status | Owner | Next action |
| --- | --- | --- | --- | --- |
| G1 · Static wave | [Fork setup](../contributions/A-simulation.md#reproduce-the-closure-case), seed 101, run `wave-fe64cda2b55b93def6ce` | Passed locally | A, D | A confirms the simulation assumptions |
| G2 · Adaptive decision | [Recommendation, acceptance, reward, arrival and adverse case](../contributions/B-routing.md#frozen-decisions-and-counterexamples) | Passed locally | B, A | B confirms the limits of the trail comparison |
| G3 · Reviewer access | [Two local Chrome profiles, ZIP and replay](../contributions/C-prototype.md#project-file-handoff) and [short README](Reviewer-README.md) | Local fallback tested, hosted run unavailable | C, D | C independently opens the shared files signed out |
| G4 · Experiment | [400/400 valid waves](heldout_v1/coverage.csv) and [paired analysis](../contributions/D-evaluation.md#held-out-results) | Passed on the frozen engine | D, A, B | Preserve inputs and raw evidence |
| G5 · Technical report | [PDF](SwarmFlow-Report.pdf) and [editable source](Technical-report.html) | Five A4 pages checked visually, six sections, two diagrams including architecture | D with A–C | Each member signs off their claims and tool disclosures |
| G5 · Working project | Public source plus packaged project and frozen summaries | Extracted copy verified | C, D | Identify the reviewed release revision after approval |
| G5 · Narrated video | [Transcript and timing](Demo-script.md), local MP4, 1440 × 980, 4 min 24 s | Decoded H.264 video, AAC narration and optional English captions | C, D | Check playback from the shared folder |
| D08 · Submission | Local three-item folder prepared | External verification pending | D, C | Share with permission, check access, submit through the official portal and retain confirmation |

### What changed after measurement

The study used clean revision `ab30ced9b610d2b38ea0a85f9665a16bc374f652`. The public UI at `69e91a8` contains the same measured engine and adds the results tab, replay controls and orange theme. The local project ZIP also includes junction selection and a matched decision audit. The recording uses this local version. No release tag or hosted deployment was created.

The archive includes dependency locks, tests, synthetic inputs, a complete fork example, the bypass screen and 80 per-run search audits. It excludes Git metadata, credentials, development environments and private team notes. A run outside a Git checkout may have a null source revision. Use the canonical event digest to verify replay. The ZIP digest below identifies this particular build.

## Round 1 commitments checked against Round 2

The specific Round 2 brief supplies the judging rubric and deliverables. The participant handbook also asks teams to justify intelligent decision-making and cover feasibility, privacy and responsible use. The implemented intelligence is bounded ant search using a measured feedback signal. The picker and the physical gate retain separate roles.

| Proposal | Final check | Limit or decision |
| --- | --- | --- |
| §§1–2 · One manual zone and a testable break-even wait | The 24 m and 36 m paths tie at 12 s of waiting. [Single-gate screening](../contributions/D-evaluation.md#how-often-could-a-bypass-help) checks the same question on 960 normal and peak orders. | Synthetic evidence. Actual bypass queues need site measurements. |
| §§3–5 · Learn from delivered passages and accepted plans | [Routing evidence](../contributions/B-routing.md) covers reward, decay, soft commitments and a held-out counterexample. [Matched replay](../contributions/Routing-research.md#held-out-decision-audit) separates search influence from wave performance. | Model estimates can miss a better path. Live queue routing also solves the worked fork. |
| §5 · Decline, timeout, closure, hold and stale readings | [Exception tests](../../tests/simulator/test_wave.py) and [trace IDs](../contributions/A-simulation.md#frozen-physical-checks) cover cancellation, recovery and fallback. | Scripted picker responses and a simulated supervisor alert. No production messaging or warehouse connection. |
| §6 · Run, click a junction, compare, export and replay | At event 66, clicking J, EAST and NORTH selected decisions 1, 2 and 3 for P01 while the cursor stayed at the same gate exit. The project includes headless replay, sample data and score exports. | The full UI is in the project ZIP. Hosted access remains unverified. |
| §§6–7 · Five policies, four workloads and 20 held-out seeds | [Coverage](heldout_v1/coverage.csv), [matched differences and ranges](heldout_v1/paired_summary.csv) and [all four targets](../contributions/D-evaluation.md#original-peak-thresholds) use the original thresholds. | Waiting and walking met target. Cycle time and throughput missed. Trail weighting tied on every peak median. |
| §§8–9 · Costs, responsibility and practical impact | Report pages 4–5 cover the five models, temporary IDs, human oversight, team roles, tool use and references. | A one-zone observation study is appropriate. No claim of labour savings, reduced emissions or readiness for deployment. |

## Local checks

- The [CI workflow](../../.github/workflows/ci.yml) passed on the benchmark commit and [merged PR #12](https://github.com/CSEKosmoCode/SwarmFlow/pull/12). No actionable review comments were present. The current working copy was tested locally. Ruff passed and all 206 tests passed both in the working tree and from the extracted project. Follow the [test instructions](../../README.md#run-the-checks). The tested runtime was CPython 3.12.16.
- A Streamlit test client ran all five policies on 10 fork cases at seed 101 and four full scenarios at seeds 101 and 1001. All 90 exported traces passed invariants. The 40 full-scenario streams matched their development or held-out counterparts byte for byte. The scripted disconnected case demonstrates a hold, with invalid comparisons excluded.
- The independent order and pair audit used the unmodified batch files. The raw evidence ZIP passed a CRC check and all 3,605 held-out hashes. It also includes two five-policy fork examples, the static queue screen and 80 search audits. Check the 81 additional CSVs against `audit.sha256` at the archive root. The six-file snapshot, including the subsequent decision audit, can be checked separately with `sha256sum --check checksums.sha256` from [heldout_v1](heldout_v1/).
- The report was printed in Chrome with A4 paper, backgrounds enabled, no margins and browser headers off. All five pages were rendered and inspected. Playwright operated the real local app for the recording. Piper generated the disclosed voice. FFmpeg decoded the full MP4 and sampled frames for a visual check.
- Follow [peak replay](../contributions/D-evaluation.md#reproduce-peak-1001) to verify an extracted project. In a clean temporary directory the bundled code reproduced the exact peak 1001 and fork 101 event bytes and all 312 rows of the peak 1001 decision audit.

## Local files

The assembled folder is `runs/round2-final/submission/`. These large working outputs are ignored by Git. Keep a copy with the team before deleting local runs. Only the three numbered items belong in the reviewer folder. The separate evidence archive is for reproducing and defending the results.

The optional local transfer copy `runs/round2-final/SwarmFlow-Reviewer-Folder.zip` contains those same items. Extract it before sharing so the PDF and MP4 can open directly. These SHA-256 values identify the checked files.

```text
cc06de4a7181fd95976b662677629716c76fdfa6229161e4422a536d91b92acb  01-SwarmFlow-Report.pdf
9f915e618806b68d6dbd9017315cdbec0a931385b4a3b139993968540e461f91  02-Prototype/README.md
df1d1016e23aa05ab7ebfc6eae80cb141ee06323da74cf53d942c4baa788fa05  02-Prototype/SwarmFlow.zip
96eea347ab8fb9bc2a388d6733682eef4b0692dc938e91f6cb01f367215cf56d  03-SwarmFlow-Demo.mp4
8e0fd4ff60b6bf6f451e5e9b1adc5c914b0f0760a3004c7037311d92d7284256  SwarmFlow-Evidence.zip
```

## Remaining release decisions

- A reviews gate behaviour and the model limits. B reviews the ablation and counterexample. C verifies the video, README, public source and project from a separate session. D reconciles the final files and hashes with the signed-off revision. Personal approvals are outstanding.
- Keep the [role assignments](../SwarmFlow-Round-2-Four-Member-Implementation-Plan.md) for manual review until the team confirms handles for automatic review routing. No repository settings have changed.
- On authorisation D places the three items in one Google Drive folder set to “Anyone with the link can view”. C independently verifies signed-out PDF access, project download and video playback. D submits the folder URL and keeps the official receipt. No folder URL, submission or receipt has been observed.
- The [organiser timeline](https://nexus.rotaractmora.org/ideathon) and Round 2 brief place the deadline on **14 December 2026**. The brief gives **11:59 p.m.** The team aims for **8 p.m. Sri Lanka time**. The live submission portal’s displayed cutoff still needs confirmation.
