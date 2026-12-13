# Adaptive routing handoff

SwarmFlow uses observed gate queues and forecasts from accepted routes to rank permitted paths by expected arrival. Trail scores influence which paths its virtual ants discover. The simulator remains responsible for physical gate admission, capacity, FIFO order, and the effect of closures and picker responses.

## Policy definitions

| Policy | Information used | Selection |
| --- | --- | --- |
| `static` | Permitted directed edges | Shortest distance |
| `live_queue` | Last delivered gate snapshot | Earliest estimated arrival among deterministic candidates |
| `ant_trails` | Delivered completed passages and the permitted graph | Lowest historical route score among bounded candidates |
| `swarm` | Delivered queues, accepted commitments and trail scores | Earliest estimated arrival among deterministic and sampled candidates |
| `swarm_no_trail` | Delivered queues and accepted commitments | Same candidate search and arrival ranking as SwarmFlow with a constant trail lookup |

Fresh adaptive decisions use the public context's permitted graph. A snapshot aged 1,500 ms or more, or a missing snapshot, triggers the static route or a hold. An exact arrival tie preserves a viable current suffix. Without one, distance and then edge IDs settle the tie.

## Defaults for the integration candidate

| Parameter | Value |
| --- | ---: |
| Snapshot freshness threshold | 1,500 ms |
| Accepted projection horizon | 60,000 ms |
| Exclusive grace after expected queue arrival | 8,000 ms |
| Ant attempts per decision | 24 |
| Maximum hops per attempt | 24, capped at one less than the node count |
| Trail initial score, floor, and maximum | 1.0, 0.2, 4.0 |
| Trail half-life and reward scale | 60,000 ms and 1.0 |

The [service](../../swarmflow/service.py) resolves [policy defaults](../../swarmflow/policy_defaults.py) and supplies the manifest digest to both SwarmFlow variants. They share routing seeds and settings. Standalone policy calls without a manifest digest use the public graph digest as the sampling key. The [development trial](Routing-research.md#development-trial-with-a-shorter-commitment-horizon) retained the 60 s horizon.

## Controlled proof

- A fresh snapshot showing 20 s of direct waiting yields 44 s for direct and 36 s for the bypass. [Fork cases](../../tests/routing/test_fork_reference.py)
- A picker who accepted the direct aisle earlier in the same A03 decision phase adds 24 s to the next picker's direct forecast. Once a snapshot shows that move token, it is counted through the observation. [Commitment and movement checks](../../tests/routing/test_forecast.py)
- A delivered 24 s movement with 20 s waiting has a reward of 24/44. A delivered 24 s movement without waiting has a reward of 1. The scores decay toward 0.2 and remain separate for opposite directions and different targets. [Trail and sampling checks](../../tests/routing/test_trails.py)

When a directed edge closes after the last observation, the forecast drops waiters for that direction. Already occupied slots still drain, including on a shared gate. The [FIFO tests](../../tests/routing/test_forecast.py) also cover a downstream gate that clears while the picker walks toward it.

The [routing study](Routing-research.md) connects the ant-inspired mechanism to the literature and measures its influence at identical decisions. Use the [paired development runs](D-evaluation.md#development-results) to assess movement, waiting and throughput. The five policy definitions and the tie rules are unchanged.
