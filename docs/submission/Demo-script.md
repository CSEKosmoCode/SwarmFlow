# SwarmFlow demo transcript

The recording shows the local Streamlit project. Synthetic narration uses [Piper LJ Speech](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_US/ljspeech/medium/MODEL_CARD). Times mark the beginning of each spoken segment.

**00:00**  Two pickers leave packing. The shortest route sends both trolleys into the same narrow aisle. One waits while a parallel passage stays empty. How long should the second picker wait before walking farther?

**00:12**  Swarm Flow answers at each junction. Here is a synthetic fork with twenty seconds of waiting on the direct aisle. We will run three policies on the same order.

**00:22**  The static route takes seventy two seconds, including the return to packing. Both queue aware policies finish in sixty four. The extra twelve metres of walking avoid twenty seconds of waiting.

**00:34**  Follow the orange route. At one metre per second the direct walk takes twenty four seconds. Add twenty seconds in the queue and the forecast is forty four. The open bypass takes thirty six. That is an eight second advantage.

**00:48**  At the next event, the picker accepts. This publishes an expected arrival for the next picker. Only the physical gate can grant entry. Opposing directions can share that same gate.

**00:59**  At six seconds the first passage has been observed. Walking time divided by total passage time gives a reward of one. Inspired by Argentine ants, virtual agents favour stronger trails when searching for routes. Old rewards fade. We still rank the alternatives by arrival time.

**01:18**  At thirty six seconds the picker reaches the shelf. Click the starting junction to see the original recommendation and the alternative. The observed arrival now confirms the forecast, even after two more junctions.

**01:30**  Now watch what happens when an aisle closes during a traversal. We will keep the same seed and follow the static picker.

**01:38**  At ten seconds the direct aisle closes. The queued request is cancelled. Nobody new can enter. The trolley already inside is allowed to finish in this simulation.

**01:48**  The next permitted route goes around the closure. The bypass is orange and the closed directions are dashed.

**01:55**  At thirty seconds the aisle reopens. The picker can use it again at a later junction. If all paths were blocked, the picker would hold.

**02:03**  A single fork explains the mechanism. To test performance, we move to a larger zone. Here is a normal workload with four pickers and twenty four orders. We will use seed one thousand and one.

**02:22**  For this normal wave, average cycle time falls from about a hundred and sixty two seconds to a hundred and fifty five. Now we will concentrate demand at four busy bays.

**02:33**  The same orders, stops and service times go to all three policies. Each run starts with fresh queues, forecasts and trail memory.

**02:47**  This peak wave cuts waiting from ten point two seconds per order to three. Swarm Flow walks two and a half extra metres per order. The evidence download contains the actual observations, routes and event log.

**03:01**  Here are all four hundred held out runs, with twenty seeds per scenario and five policies. Every wave passed the checks. Against static routing, median queue wait fell by about eighty three percent in normal conditions, and sixty nine percent at peak.

**03:18**  At peak, throughput rose by six point eight percent. Cycle time fell by four point eight percent. We met the wait and walking targets, and missed the cycle and throughput targets.

**03:30**  Against a stronger live queue baseline, the median peak cycle advantage shrinks to about one percent.

**03:37**  Now remove only trail weighting. Peak medians tie on all four measures. We have evidence for avoiding congestion, but we cannot credit the overall gain to ant memory.

**03:49**  We also replayed over twenty two thousand decisions with the same observations. Trail weights changed the winning route eighty two times. This is a real search effect with little impact on these workloads.

**04:02**  These are synthetic results. A shift lead would validate permitted routes and anonymous queue timings in one zone before scaling. Compare advice offline first. Allow workers to decline, keep the existing safety rules and delete trip logs after review. Our project and replay steps are in the reviewer guide.
