---
name: swarmflow-submit
description: Review and prepare the SwarmFlow NEXUS Round 2 submission against the official brief, frozen prototype, verified benchmark and rubric. Use for submission readiness, report claims, demo rehearsal, access checks and release gates G3–G5.
---

# Prepare the SwarmFlow submission

## Verify the brief and candidate

Read the official Round 2 brief, shortlisted proposal, current release plan and actual candidate materials. Prefer supplied current versions or the active project copies. Use the originals below when required.

| Source | Library file ID |
|---|---|
| NEXUS 2026 Ideathon Round 2 Brief, pp. 2–9 | `libfile_a7fe908dc9588191815f9349ea2939d8` |
| CyberPirates shortlisted Round 1 proposal | `libfile_ed595e19bb80819196539a55755524c8` |
| Four-member implementation plan §§8–10 | `libfile_0d2974dc0d908191ab7737c2864db372` |
| Round 2 implementation architecture §§11, 13–15 | `libfile_50c61aadaaa08191b3690866c5149b78` |
| Technical stack and implementation guide §§8–9 | `libfile_79b2c327db048191b828b257749509e2` |

Identify the deployed or recorded build, benchmark revision, linked evidence, report, video and README. Tie claims to the candidate and benchmark. Document or justify any release-only change between revisions and verify that it does not change the measured behaviour. A change to the engine, fixtures, routing or metric definitions needs fresh valid comparisons.

## Review what judges will see

| Area | Required proof or check |
|---|---|
| Working prototype | A signed-out reviewer can open the prototype, run a seeded scenario, inspect a real decision and observe a stress or exception. Check access, basic usability and that export matches the run. Include the one prototype link and a brief README with any required login details |
| Local fallback | If a hosted link is unavailable, follow the brief's source or project sharing route and show the local app running fully in the video. Clearly document the actual access path |
| Technical report | One PDF, up to five pages excluding references. Check the six required sections and read the rendered output. Include one architecture diagram, two to four KPIs, baseline/targets/assumptions, a short five-model snapshot and honest limitations |
| Demo video | Screen recording with voice, up to five minutes, uploaded as a video file. Show the warehouse problem, the actual engine running, measured baseline comparison in normal and stress/exception conditions, and limits/deployment needs |
| Testing evidence | Check same-input paired results, coverage, invalid runs, comparison choices, traceable metrics and provenance. Use `swarmflow-benchmark` when the numbers or fair pairing are in doubt |
| Submission folder | All three required artefacts in one Google Drive folder. Verify “Anyone with the link can view” by opening signed out or through an independent permitted session. Check any links inside the README and state which access surfaces could not be verified |

The six report sections are Problem and validation, Solution and architecture, Nature lens, Prototype and testing, Feasibility and impact, and Disclosures and references. Declare datasets, libraries, APIs and AI assistance actually used, member roles and the privacy approach. Distinguish the working synthetic prototype from proposed pilot infrastructure.

## Use the rubric to prioritise fixes

1. Address missing functionality or inaccessible proof first. The working core mechanism is 30 marks and testing results versus baseline are 20. Show the actual CLI/UI decision and a genuine exception. Use the team plan's G3 and G4 checks rather than relying on a slide or preview-only fixture.
2. Check architecture and nature claims against what ran. Connect Argentine ant trail reinforcement and evaporation to observed passage data and bounded path search. Explain which controls the simulator enforces outside the analogy, such as directed closures and real gate capacity. Show why a simpler live comparator is a meaningful baseline.
3. Tie each headline number to a run or summary row, comparator, scenario and sample count. Leave uncertain claims labelled and show any failed or incomplete waves. Describe potential pilot impact as a hypothesis unless field evidence supports it.
4. Assign corrections to their owners. D assembles report and evidence, C verifies reviewer access and video, A verifies model and physical rules, and B verifies forecasts, trails and baseline explanations. Recheck the exact candidate after fixes.
5. Produce a readiness table with item, evidence, status, owner and next action. Check the portal's current displayed deadline and the team's internal cutoff when accessible. Check recording length and PDF layout from actual files. Prepare the handoff to the nominated owner, and upload, share or submit externally only when authorised. Record the receipt only after it is observed.
