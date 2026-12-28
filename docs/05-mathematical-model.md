# Mathematical model

Code: `backend/optimisation/problem.py` (data and objective), `validator.py` (constraints),
`classical.py` (CP-SAT), `qubo.py` (binary subproblem).

## Sets and data

| Symbol | Meaning |
|---|---|
| I | voter-demand zones, with `v_i` voters |
| J | candidate polling locations, with capacity `K_j`, operating cost `F_j`, risk level, accessibility |
| R | resource types: staff, EVM, security |
| `d_ij` | geodesic distance from zone i to site j (PostGIS `ST_Distance` on geography) |
| `D` | maximum travel distance |
| `c_r`, `A_r` | unit cost and usable supply of resource r |
| `m_rj`, `M_r`, `ρ_r` | minimum and maximum units at a station, voters served per unit. A high-risk site adds an extra to `m_rj` |
| `λ` | cost of one voter travelling one kilometre |
| `κ`, `T_j` | cost per voter of load deviation; target load `T_j = τ K_j`, target utilisation `τ` |

## Decision variables

`x_j ∈ {0,1}` station j opens. `y_ij ∈ {0,1}` zone i votes at j. `s_j, e_j, g_j ∈ ℤ≥0` staff, EVM and
security units at j. `L_j = Σ_i v_i y_ij` is the load. `δ_j ≥ 0` is the load deviation.

## Objective

Every term is a cost in rupees, so terms are comparable without arbitrary scaling. The weights `w`
default to 1 and let a planner stress one term.

```
min  w_d λ Σ_ij v_i d_ij y_ij  +  w_o Σ_j F_j x_j
   + w_s c_s Σ_j s_j  +  w_e c_e Σ_j e_j  +  w_g c_g Σ_j g_j
   + w_b κ Σ_j δ_j
```

Coefficients are rounded once to whole paise. CP-SAT, the validator and the quantum code share them.

## Constraints

| Id | Constraint | Formula |
|---|---|---|
| C1 | One station per zone | `Σ_j y_ij = 1` |
| C2 | Open stations only | `y_ij ≤ x_j` |
| C3 | Capacity | `L_j ≤ K_j x_j` |
| C4 | Travel distance | `y_ij = 0` if `d_ij > D` |
| C5 | Station count | `P_min ≤ Σ_j x_j ≤ P_max` |
| C6 | Minimum resources | `r_j ≥ m_rj x_j` and `ρ_r r_j ≥ L_j` |
| C7 | Station resource limit | `r_j ≤ M_r x_j` |
| C8 | Supply | `Σ_j r_j ≤ A_r` |
| C9 | Domains | binary and non-negative integer values, no resources at closed sites |
| C10 | Accessibility (optional) | `x_j = 0` if the site is not accessible and access is required |

Deviation: `δ_j ≥ L_j − T_j x_j` and `δ_j ≥ T_j x_j − L_j`, which gives zero for a closed site.

**Resources given an assignment.** Costs are non-negative, so the cheapest feasible quantity is
`r_j = max(m_rj, ⌈L_j / ρ_r⌉)`. This makes the objective separable into pair costs plus one cost per
station that depends only on its load, which the decomposition relies on.

`tests/test_model.py` breaks each constraint on purpose and checks that only that constraint is reported.
`tests/test_classical.py` compares CP-SAT with exhaustive search.

## Quantum subproblem

A subproblem assigns a few zones while the rest of the plan is fixed. Sites that are already open keep
their load `B_j`. Variables: `y_ij` for a few promising sites per zone and `x_j` for sites that are not
open yet.

**Objective.** Two terms are not quadratic and are approximated:

* `κ |L_j − T_j|` becomes `κ (L_j − T_j x_j)² / T_j`. They agree at the target and at zero load.
* Resource rounding is linearised at the target load: opening j costs
  `F_j + Σ_r c_r (units_rj(T_j) − T_j / ρ_r)`. The part proportional to load has the same total for every
  assignment, so it is left out.

Decoded candidates are always ranked by the exact cost, never by the approximation.

**Constraints as an integer violation count `W(b)`**, zero exactly when all encoded constraints hold:

| Constraint | Term |
|---|---|
| C1 | `(1 − Σ_j y_ij)²` |
| C2 | `y_ij (1 − x_j)` |
| C3, cannot be exceeded | no term |
| C3, exceeded only by conflicting pairs | `y_ij y_kj` for every pair with `v_i + v_k > K_j − B_j` (exact, no extra qubits) |
| C3, otherwise | `(Σ u_i y_ij + slack − U_j)²` in coarse units, zones rounded up and room rounded down, so an accepted state always fits |
| C3, no qubits left for slack | the pair terms alone; marked `pairwise (partial)` and caught when decoding |
| C5, whole-instance runs | `(Σ x_j + slack − P_max)²` with slack from 0 to `P_max − P_min` |

C4 and C10 hold because forbidden pairs have no variable. C6, C7 and C8 follow from classical
reconstruction and are checked on the full plan.

**Penalty weight.** Energy is `f(b) + P·W(b)`. Every term of `f` is non-negative, so `f ≥ 0`. Let `U` be
the value of `f` at any known feasible point (found by a short depth-first search) and `P = U + 1`. A
state that breaks a constraint has energy at least `P > U`, so the ground state is always feasible and
minimises `f`. If no feasible point is found, an upper bound of `f` over all states replaces `U`.
`tests/test_quantum.py` confirms this by enumerating all states of small cases.

**Ising form.** `b = (1 − z)/2` gives fields `h` and couplings `J`. The conversion is checked against
Qiskit Optimization.

**QAOA.** Uniform start, `p` layers of `RZ`/`RZZ` cost and `RX` mixer, angles tuned by COBYLA on the
CVaR of sampled energies, executed on the noiseless Aer statevector simulator. Depth and CNOT counts
are reported for the basis `rz, sx, x, cx` with all-to-all connectivity; real devices need more.

## Hybrid pipeline

Preprocessing, spatial decomposition, QUBO, QAOA, decoding, reconstruction, counted repair and
validation of the complete original problem, as described in `backend/optimisation/hybrid.py`. A plan
with any violation is stored as infeasible.

## Assumptions

* Distances are straight lines, not road distances.
* All voters of a zone go to the same station.
* Categories inside a resource (for example presiding and polling officers) share one variable; their cost
  is the supply-weighted mean.
* Default norms (300 voters per staff member, 1,200 per EVM set, 1,500 per security person) are planning
  assumptions for synthetic data, not official rules. They are editable per scenario.
* The synthetic generator sizes every site for at least 1.05 times the demand of the zones nearest to it,
  so generated districts are usually feasible. Imported data has no such guarantee.

## Known limitation of the slack encoding

When capacity must be encoded with slack qubits, QAOA at the default depth samples feasible states about
as rarely as random guessing. The large squared terms dominate the energy, so few angles suit both the
penalty and the cost. The pipeline therefore prefers the redundant and pairwise encodings, which need no
extra qubits, and falls back to the pair terms when slack does not fit. Exactness is not affected: the
ground state is still the best feasible state, and everything decoded is validated.
