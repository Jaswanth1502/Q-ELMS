# Benchmark results

Run on 2026-12-28 in a 4-core container, several processes at a time, so times are indicative.
Raw rows: [`results/benchmark.jsonl`](results/benchmark.jsonl). Reproduce with
`cd backend && python -m optimisation.benchmark`.

All solvers get the identical instance (same checksum) and every plan is validated by the same code.
The *control* is the hybrid pipeline with QAOA samples replaced by uniformly random bitstrings.
Cost is relative to CP-SAT.

| Instance | Zones × sites | CP-SAT status | CP-SAT time | Hybrid cost | Hybrid time | Control cost | Feasible shots, QAOA | Feasible shots, random |
|---|---|---|---|---|---|---|---|---|
| tiny, seed 2 | 5 × 3 | optimal | 0.02 s | +0.0% | 8.2 s | +0.0% | 31.6% | 5.2% |
| tiny, seed 7 | 5 × 3 | optimal | 0.01 s | +0.0% | 0.0 s | +0.0% | n/a | n/a |
| small, seed 2 | 10 × 5 | optimal | 0.04 s | +0.0% | 9.5 s | +0.0% | 27.6% | 0.7% |
| small, seed 7 | 10 × 5 | optimal | 0.05 s | +0.0% | 6.3 s | +0.0% | 37.3% | 1.2% |
| medium, seed 2 | 20 × 8 | optimal | 0.28 s | +0.6% | 12.1 s | +5.3% | 23.8% | 1.1% |
| medium, seed 7 | 20 × 8 | optimal | 0.14 s | +0.8% | 10.1 s | +3.7% | 24.8% | 2.2% |
| district, seed 2 | 40 × 20 | optimal | 6.48 s | +4.6% | 33.1 s | +15.3% | 21.8% | 0.8% |
| district, seed 7 | 40 × 20 | optimal | 1.04 s | +2.5% | 18.6 s | +4.2% | 23.5% | 1.8% |
| large, seed 7 | 80 × 30 | feasible (gap 1.3%) | 30.02 s | +13.7% | 34.5 s | +12.5% | 22.0% | 1.4% |

## Reading the results

* **CP-SAT was never beaten on cost** and was faster in every case that needed a circuit. There is no
  quantum advantage here, and none is claimed.
* Every hybrid plan was feasible. One (large) needed classical repair.
* QAOA samples feasible states about 6 to 40 times as often as random guessing. On the 20 and 40-zone
  instances this gives cheaper plans than the control.
* On the 80-zone instance the control was slightly cheaper than QAOA. At this size the decomposition,
  not the sampler, limits quality.
* On `tiny, seed 7` presolve fixed every zone, so no circuit was run.
