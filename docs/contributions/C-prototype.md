# Reviewer walkthrough

Run `python -m streamlit run app.py` from the [project environment](../../README.md#run-the-checks). The order data are synthetic. Each submission simulates one shared workload for the selected policies. Changing a selector during playback reuses the recorded events. A new comparison starts when you press **Run comparison**.

## Show why a longer route can win

1. Select **Routing fork**, **Bypass opportunity · 20 s wait** and seed **101**. Keep the three default policies and run the comparison.
2. In **Policy to replay**, choose **SwarmFlow**. The first recommendation shows a 36 s bypass and a 44 s direct forecast. Direct requires 24 s of walking plus 20 s of predicted waiting.
3. Use **Next decision** to follow the route through later junctions. At 36 s select the gate exit into T, then choose `decision:P01:d1`. The inspector now shows a measured arrival of 36 s. Before that exit the arrival remains unavailable. Each new junction can replace the move tokens, so playback follows the same accepted order line and target.
4. Compare the full return to packing. On this scripted case the SwarmFlow cycle takes 64 s against 72 s for static. It avoids 20 s of queueing and adds 12 m of walking. The live queue policy also finds this bypass. This example shows queue-aware routing. It provides no evidence of a separate benefit from trail weighting.

## Show what changes in a multi-picker wave

Select **Peak congestion**, seed **101**, and choose **SwarmFlow** in the replay. At event 15, P02's first decision shows how P01's accepted plan affects the forecast. Inspect the candidate table's intent tokens and estimated wait. Event 223 is the arrival and event 225 starts service. The [evaluation notes](D-evaluation.md#decisions-to-inspect) give the matching run IDs and a case where a simpler policy performed better.

For an exception, choose **Routing fork** and **Closure during traversal**. With static routing, the queue cancels at 10 s, the admitted traversal exits at 24 s and both directions reopen at 30 s. **Picker declines and retries** and **Response timeout and retry** preserve the first forecast without crediting it for the later accepted trip.

## Keep the evidence

The table shows the current local wave. The four cards show the selected policy's measured values and any nonzero differences from a valid static result, in the same units. An incomplete or invalid wave retains the status, reason and evidence. It receives no comparison cards.

**Download metrics CSV** provides the full-precision table from **Download run evidence**. The ZIP also contains the workload, map, configuration, event log, decisions, order measurements, metadata and invariant report. In a comparison, select the policy subdirectory for [replay](../../README.md#run-and-reproduce-a-wave). The [dashboard tests](../../tests/ui/test_dashboard_results.py) check seeking, retries, KPI values and replay. The [CLI parity tests](../../tests/evaluation/test_fork_cli.py) compare every exported file for static and SwarmFlow.

## Local verification and release checks

On 13 December 2026, two isolated local Chrome sessions opened the dashboard at 1366 × 900 and 390 × 844. Both ran the clear fork, rendered a map and advanced to the second decision. The mobile session downloaded the ZIP and CSV. Their metrics bytes matched. The comparison table can scroll horizontally on a phone. The cards wrap into two rows.

A signed-out hosted test on the frozen release is still pending. Check the public link from a fresh browser, run normal and peak waves plus an exception, compare a downloaded hash with that build's CLI, and keep the same revision available locally for the demo. Record the deployment revision and URL with the result before sharing it.

## Project-file handoff

The team selected the brief’s source-sharing option. Use the [reviewer guide](../submission/Reviewer-README.md) and [timed demo transcript](../submission/Demo-script.md). The public link opens the measured revision. The packaged project adds the screen layout, event shortcuts and frozen study used in the recording. This package runs locally.

- **Next closure** and **Next reopening** seek actual control events. **Next hold** and **Next stale reading** focus the affected picker. For sparse seed 1001 choose SwarmFlow, then the first stale shortcut to show P04's recommendation at event 281.
- **Held-out results** reads the checked study independently of the live controls. Each median change uses matched seed ratios. Targets apply only to the peak comparison with static routing. If the study is absent or its checksums fail, the live service remains usable.
- In two concurrent signed-out local Chrome profiles, the 1366 × 900 session stayed on closure event 18 while the 390 × 844 session replayed the bypass at event 5. The phone ZIP and CSV agreed and its SwarmFlow event stream matched the CLI. During recording, all three default policies on peak 1001 exported the same event bytes as the frozen batch.
