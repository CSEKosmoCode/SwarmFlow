# Round 2 release checks

**13 December 2026 · CyberPirates · Local project-file candidate**

The [Round 2 plan](../SwarmFlow-Round-2-Four-Member-Implementation-Plan.md) assigns technical checks and independent approvals separately. The project uses roles A–D. There is no Streamlit deployment. The Round 2 brief, page 4, allows project files accompanied by a narrated demonstration. The [public source](https://github.com/CSEKosmoCode/SwarmFlow/tree/ab30ced9b610d2b38ea0a85f9665a16bc374f652) returned HTTP 200 without a login. It is a source link. The complete local UI shown in the video is in the adjacent project ZIP.

## Candidate and handoff

| Item | Evidence | Status | Owner | Next action |
| --- | --- | --- | --- | --- |
| G1 · Static wave | [Fork setup](../contributions/A-simulation.md#reproduce-the-closure-case), seed 101, run `wave-fe64cda2b55b93def6ce` | Passed locally | A, D | A confirms the simulation assumptions |
| G2 · Adaptive decision | [Recommendation, acceptance, reward, arrival and adverse case](../contributions/B-routing.md#frozen-decisions-and-counterexamples) | Passed locally | B, A | B confirms the limits of the trail comparison |
| G3 · Reviewer access | [Two local Chrome profiles, ZIP and replay](../contributions/C-prototype.md#project-file-handoff) and [short README](Reviewer-README.md) | Local fallback tested, hosted run unavailable | C, D | C independently opens the shared files signed out |
| G4 · Experiment | [400/400 valid waves](heldout_v1/coverage.csv) and [paired analysis](../contributions/D-evaluation.md#held-out-results) | Passed on the frozen engine | D, A, B | Preserve inputs and raw evidence |
| G5 · Technical report | [PDF](SwarmFlow-Report.pdf) and [editable source](Technical-report.html) | Five A4 pages checked visually, six sections, two diagrams including architecture | D with A–C | Each member signs off their claims and tool disclosures |
| G5 · Working project | Public source plus packaged project and frozen summaries | Extracted copy verified | C, D | Identify the reviewed release revision after approval |
| G5 · Narrated video | [Transcript and timing](Demo-script.md), local MP4, 1440 × 980, 4 min 05 s | Decoded H.264 video, AAC narration and optional English captions | C, D | Check playback from the shared folder |
| D08 · Submission | Local three-item folder prepared | External verification pending | D, C | Share with permission, check access, submit through the official portal and retain confirmation |

### What changed after measurement

The clean benchmark revision was `ab30ced9b610d2b38ea0a85f9665a16bc374f652`. The local branch adds reviewer controls, an inspector comparison, a read-only benchmark view, tests and documentation. No changes to simulation, map, inputs, policy choices, timing, random streams, metric reduction or the evidence codec were made for presentation. The recording used this UI before adding checksum validation and filtering the comparison controls to the frozen plan. Those guards leave the displayed study and the simulation unchanged. The uncommitted project is identified by its ZIP digest below. No release tag or remote deployment has been created.

The archive contains the project files, dependency locks, tests, synthetic inputs and compact study. It excludes repository metadata, credentials, development environments, raw runs and private team notes. On a machine with no Git checkout the runtime may report a null source revision. Compare the canonical event digest to the frozen results. ZIP bytes and build metadata may differ.

## Local checks

- The [CI workflow](../../.github/workflows/ci.yml) passed on the clean benchmark commit. Ruff passed and all 205 tests passed both in the working tree and from the extracted project. Follow the [test instructions](../../README.md#run-the-checks). The tested runtime was CPython 3.12.16.
- A Streamlit test client ran all five policies on 10 fork cases at seed 101 and four full scenarios at seeds 101 and 1001. All 90 exported traces passed invariants. The 40 full-scenario streams matched their development or held-out counterparts byte for byte. The scripted disconnected case demonstrates a hold, with invalid comparisons excluded.
- The independent order and pair audit used the unmodified batch files. The raw evidence ZIP passed a CRC check and all 3,605 held-out hashes. It also includes the two five-policy fork examples. The five-file snapshot can be checked separately with `sha256sum --check checksums.sha256` from [heldout_v1](heldout_v1/).
- The report was printed in Chrome with A4 paper, backgrounds enabled, no margins and browser headers off. All five pages were rendered and inspected. Playwright operated the real local app for the recording. Piper generated the disclosed voice. FFmpeg decoded the full MP4 and sampled frames for a visual check.
- Follow [peak replay](../contributions/D-evaluation.md#reproduce-peak-1001) to verify an extracted project. The bundled code reproduced the exact peak 1001 SwarmFlow event bytes from a clean temporary directory using the project’s locked environment.

## Local files

The assembled folder is `runs/rc-ab30ced/submission/`. These large working outputs are ignored by Git. Keep a copy with the team before deleting local runs. Only the three numbered items belong in the reviewer folder. The separate evidence archive is for reproducing and defending the results.

The optional local transfer copy `runs/rc-ab30ced/SwarmFlow-Reviewer-Folder.zip` contains those same items. Extract it before sharing so the PDF and MP4 can open directly. These SHA-256 values identify the checked files.

```text
2804f910181ed8d551c06df03b2f076f74fd1cccbcab80e7f2761edafca9807c  01-SwarmFlow-Report.pdf
23d5de67e140d27f0fabbf103ab1d2f491a670e47c5798ba032399698a654e55  02-Prototype/README.md
079316d970ae5e8d30ad103c2c11c73485b968619244986b5f042df67e3c75b8  02-Prototype/SwarmFlow.zip
65e4286678e7140c8597fd0e9fcb7e491e4f2934fb8d217ab5d84a2ea70bc2c0  03-SwarmFlow-Demo.mp4
22db633c5933e8b43d8e6a3baa34fa71b54b510327c9802a41f25d9c5552654a  SwarmFlow-Evidence.zip
```

## Remaining release decisions

- A reviews gate behaviour and the model limits. B reviews the ablation and counterexample. C verifies the video, README, public source and project from a separate session. D reconciles the final files and hashes with the signed-off revision. Personal approvals are outstanding.
- Keep the [role assignments](../SwarmFlow-Round-2-Four-Member-Implementation-Plan.md) for manual review until the team confirms handles for automatic review routing. No repository settings have changed.
- On authorisation D places the three items in one Google Drive folder set to “Anyone with the link can view”. C independently verifies signed-out PDF access, project download and video playback. D submits the folder URL and keeps the official receipt. No folder URL, submission or receipt has been observed.
- The [organiser timeline](https://nexus.rotaractmora.org/ideathon) and Round 2 brief place the deadline on **14 December 2026**. The brief gives **11:59 p.m.** The team aims for **8 p.m. Sri Lanka time**. The live submission portal’s displayed cutoff still needs confirmation.
