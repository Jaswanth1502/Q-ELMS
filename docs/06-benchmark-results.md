# Benchmark results

Run on 2026-12-28 in a 4-core container, two processes at a time, one thread per simulator, so times are indicative.
Raw rows: [`results/benchmark.jsonl`](results/benchmark.jsonl). Reproduce with
`cd backend && python -m optimisation.benchmark`.

All solvers get the identical instance (same checksum) and every plan is validated by the same code.
The *control* is the hybrid pipeline with QAOA samples replaced by uniformly random bitstrings.
Cost is relative to CP-SAT.

| Instance | Zones × sites | CP-SAT status | CP-SAT time | Hybrid cost | Hybrid time | Control cost | Feasible shots, QAOA | Feasible shots, random |
|---|---|---|---|---|---|---|---|---|
| tiny, seed 2 | 5 × 3 | optimal | 0.01 s | +0.0% | 4.2 s | +0.0% | 10.9% | 5.3% |
| tiny, seed 7 | 5 × 3 | optimal | 0.00 s | +0.0% | 0.4 s | +0.0% | 52.2% | 50.8% |
| small, seed 2 | 10 × 5 | optimal | 0.02 s | +0.0% | 3.9 s | +0.0% | 32.7% | 4.3% |
| small, seed 7 | 10 × 5 | optimal | 0.02 s | +0.0% | 3.0 s | +0.0% | 28.2% | 1.3% |
| medium, seed 2 | 20 × 8 | optimal | 0.07 s | +0.7% | 9.7 s | +4.6% | 26.4% | 1.2% |
| medium, seed 7 | 20 × 8 | optimal | 0.26 s | +1.1% | 9.3 s | +0.6% | 26.3% | 1.7% |
| district, seed 2 | 40 × 20 | optimal | 0.82 s | +1.4% | 22.9 s | +7.9% | 30.7% | 1.4% |
| district, seed 7 | 40 × 20 | optimal | 0.48 s | +2.4% | 11.7 s | +2.9% | 26.8% | 1.9% |
| large, seed 2 | 80 × 30 | optimal | 28.36 s | +4.0% | 30.6 s | +7.6% | 21.3% | 1.5% |
| large, seed 7 | 80 × 30 | optimal | 12.40 s | +5.6% | 29.8 s | +5.1% | 23.7% | 1.2% |

## Reading the results

* **CP-SAT was never beaten on cost.** It proved the optimum of all ten instances and was faster in every
  one. There is no quantum advantage here, and none is claimed.
* Every hybrid plan satisfied all constraints and none needed classical repair. The extra cost is 0% up to
  10 zones, about 1% at 20, 1.4 to 2.4% at 40 and 4.0 to 5.6% at 80 zones.
* QAOA samples feasible states about 14 to 22 times as often as random guessing on instances of 20 zones
  and more. On the smallest instances the difference is small, because few states are infeasible.
* More feasible samples do not always give a better plan. From 20 zones up, the hybrid was cheaper than the
  control on four of six instances. On `medium, seed 7` and `large, seed 7` the control was slightly cheaper.
  With two seeds per size this is an observation, not a statistical result.
* At larger sizes the decomposition, not the sampler, limits quality: each area is solved while the rest of
  the plan stays fixed.
