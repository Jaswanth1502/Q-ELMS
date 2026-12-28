"""QUBO construction with one provably sufficient penalty weight.

Energy(b) = Objective(b) + P * Violation(b), in rupees.

* Objective is a sum of non-negative terms, so Objective(b) >= 0 for every bitstring.
* Violation is an integer, zero exactly when all encoded constraints hold.
* P = U + 1, where U is the objective of any known feasible point.

A point that breaks a constraint then has Energy >= P > U, so it can never be the minimum.
"""

import math
from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np

from optimisation.problem import PAISE, RESOURCES, Problem
from optimisation.subproblem import Subproblem, feasible_choices


@dataclass
class Quadratic:
    """offset + sum(linear[a] b_a) + sum(quadratic[a, c] b_a b_c) with a < c."""

    offset: float = 0.0
    linear: dict[int, float] = field(default_factory=lambda: defaultdict(float))
    quadratic: dict[tuple[int, int], float] = field(default_factory=lambda: defaultdict(float))

    def add_square(self, terms: list[tuple[int, float]], constant: float, weight: float = 1.0) -> None:
        """Add weight * (sum(coefficient * b) + constant)^2, using b*b = b."""
        self.offset += weight * constant**2
        for n, (a, ca) in enumerate(terms):
            self.linear[a] += weight * (ca * ca + 2 * constant * ca)
            for c, cc in terms[n + 1 :]:
                self.add_product(a, c, 2 * weight * ca * cc)

    def add_product(self, a: int, c: int, value: float) -> None:
        self.quadratic[min(a, c), max(a, c)] += value

    def energies(self, n: int) -> np.ndarray:
        """Value for all 2^n bitstrings; bit a of the index is variable a. Built by doubling."""
        values = np.full(1, self.offset)
        neighbours = defaultdict(list)
        for (a, c), q in self.quadratic.items():
            neighbours[c].append((a, q))
        for c in range(n):
            slope = np.full(1 << c, self.linear.get(c, 0.0))
            index = np.arange(1 << c)
            for a, q in neighbours[c]:
                slope += q * ((index >> a) & 1)
            values = np.concatenate([values, values + slope])
        return values

    def value(self, bits: int) -> float:
        def on(a):
            return (bits >> a) & 1

        return (
            self.offset
            + sum(v for a, v in self.linear.items() if on(a))
            + sum(v for (a, c), v in self.quadratic.items() if on(a) and on(c))
        )


@dataclass
class Qubo:
    names: list[str]
    x: dict[int, int]  # site -> variable, only for sites that are not already open
    y: dict[tuple[int, int], int]  # (zone, site) -> variable
    slack: list[tuple[str, list[tuple[int, int]]]]  # constraint -> (variable, weight)
    objective: Quadratic
    violation: Quadratic
    penalty: float
    capacity_mode: str  # "redundant", "pairwise", "slack" or "pairwise (partial)"

    @property
    def size(self) -> int:
        return len(self.names)

    def total(self) -> Quadratic:
        combined = Quadratic(self.objective.offset + self.penalty * self.violation.offset)
        for part, weight in ((self.objective, 1.0), (self.violation, self.penalty)):
            for a, v in part.linear.items():
                combined.linear[a] += weight * v
            for key, v in part.quadratic.items():
                combined.quadratic[key] += weight * v
        combined.linear = {a: v for a, v in combined.linear.items() if abs(v) > 1e-9}
        combined.quadratic = {k: v for k, v in combined.quadratic.items() if abs(v) > 1e-9}
        return combined


def slack_weights(limit: int) -> list[int]:
    """Binary weights whose subset sums are exactly 0..limit."""
    weights = []
    while limit > 0:
        weight = min(limit, 1 << len(weights))
        weights.append(weight)
        limit -= weight
    return weights


def _overfull_subsets(voters: list[int], room: int) -> tuple[bool, list[tuple[int, int]], bool]:
    """(capacity can be exceeded, conflicting pairs, do the pairs cover every overfull subset?)."""
    if sum(voters) <= room:
        return False, [], True
    n = len(voters)
    pairs = [(a, c) for a in range(n) for c in range(a + 1, n) if voters[a] + voters[c] > room]
    if n > 14:
        return True, pairs, False
    for mask in range(1 << n):
        members = [a for a in range(n) if mask >> a & 1]
        if sum(voters[a] for a in members) > room and not any(
            a in members and c in members for a, c in pairs
        ):
            return True, pairs, False
    return True, pairs, True


def build_qubo(problem: Problem, sub: Subproblem, max_variables: int = 20, slack_bits: int = 3) -> Qubo:
    names: list[str] = []

    def new(name: str) -> int:
        names.append(name)
        return len(names) - 1

    x = {j: new(f"x[{problem.sites[j].id}]") for j in sub.sites if j not in sub.base_load}
    y = {
        (i, j): new(f"y[{problem.zones[i].id},{problem.sites[j].id}]")
        for i, options in zip(sub.zones, sub.options, strict=True)
        for j in options
    }
    objective, violation, slack = Quadratic(), Quadratic(), []

    # Objective ----------------------------------------------------------------------------
    for (i, j), var in y.items():
        objective.linear[var] += problem.pair_cost[i][j] / PAISE
    for j in sub.sites:
        target, base = problem.target_load[j], sub.base_load.get(j, 0)
        if j in x:
            # Resource cost grows almost linearly with load, and total load is constant, so only
            # the part above that line (rounding and minimum staffing) depends on opening a site.
            surplus = sum(
                problem.unit_cost[r]
                * (problem.required_units(r, j, target) - target / problem.resources[r].voters_per_unit)
                for r in RESOURCES
            )
            objective.linear[x[j]] += (problem.open_cost[j] + surplus) / PAISE
        # |load - target| is replaced by (load - target)^2 / target, which is quadratic.
        terms = [(var, problem.zones[i].voters) for (i, s), var in y.items() if s == j]
        if j in x:
            terms.append((x[j], -target))
            constant = 0
        else:
            constant = base - target
        objective.add_square(terms, constant, problem.imbalance_cost / PAISE / target)

    # Constraints --------------------------------------------------------------------------
    for i, options in zip(sub.zones, sub.options, strict=True):
        violation.add_square([(y[i, j], 1) for j in options], -1)  # C1
    for (_, j), var in y.items():
        if j in x:  # C2: y (1 - x)
            violation.linear[var] += 1
            violation.add_product(var, x[j], -1)

    modes = set()
    for j in sub.sites:  # C3
        members = [(i, var) for (i, s), var in y.items() if s == j]
        voters = [problem.zones[i].voters for i, _ in members]
        room = problem.sites[j].capacity - sub.base_load.get(j, 0)
        binding, pairs, exact = _overfull_subsets(voters, room)
        if not binding:
            modes.add("redundant")
            continue
        if not exact and slack_bits and len(names) + slack_bits <= max_variables:
            # Voters are counted in coarse units, rounded so that a feasible encoding is always
            # feasible in reality.
            unit = max(1, math.ceil(room / ((1 << slack_bits) - 1)))
            limit = room // unit
            weights = slack_weights(limit)
            encoded = [(new(f"slack[{problem.sites[j].id},{k}]"), w) for k, w in enumerate(weights)]
            slack.append((f"capacity of site {problem.sites[j].id}", encoded))
            load = [(var, -(-v // unit)) for (_, var), v in zip(members, voters, strict=True)]
            violation.add_square(load + encoded, -limit)
            modes.add("slack")
            continue
        for a, c in pairs:
            violation.add_product(members[a][1], members[c][1], 1)
        modes.add("pairwise" if exact else "pairwise (partial)")

    if sub.station_range:  # C5
        low, high = sub.station_range
        if low > 1 or high < len(x):
            encoded = [(new(f"slack[count,{k}]"), w) for k, w in enumerate(slack_weights(high - low))]
            slack.append(("station count", encoded))
            violation.add_square([(var, 1) for var in x.values()] + encoded, -high)

    qubo = Qubo(
        names, x, y, slack, objective, violation, 0.0,
        next((m for m in ("pairwise (partial)", "slack", "pairwise") if m in modes), "redundant"),
    )  # fmt: skip
    qubo.penalty = _penalty(problem, sub, qubo)
    return qubo


def encode(qubo: Qubo, choice: dict[int, int]) -> int:
    """Bitstring of an assignment, with the slack bits that make its constraints tightest."""
    bits = 0
    for i, j in choice.items():
        bits |= 1 << qubo.y[i, j]
        if j in qubo.x:
            bits |= 1 << qubo.x[j]
    for _, encoded in qubo.slack:
        options = [
            bits | sum(1 << var for k, (var, _) in enumerate(encoded) if mask >> k & 1)
            for mask in range(1 << len(encoded))
        ]
        bits = min(options, key=qubo.violation.value)
    return bits


def _penalty(problem: Problem, sub: Subproblem, qubo: Qubo) -> float:
    known = [
        qubo.objective.value(bits)
        for choice in feasible_choices(problem, sub)
        if qubo.violation.value(bits := encode(qubo, choice)) < 1e-9
    ]
    if known:
        return min(known) + 1
    # No feasible point is known: use a bound on the largest possible objective instead.
    parts = [*qubo.objective.linear.values(), *qubo.objective.quadratic.values()]
    return max(0.0, qubo.objective.offset) + sum(v for v in parts if v > 0) + 1
