"""Checks a solution against every mandatory constraint of the original problem.

This module is deliberately independent of all solvers. Nothing is reported as feasible
unless `validate` returns an empty list.
"""

from dataclasses import asdict, dataclass

from optimisation.problem import RESOURCES, Problem, Solution

CONSTRAINTS = {
    "C1": "Every zone is assigned to exactly one station",
    "C2": "Zones are assigned only to open stations",
    "C3": "Station capacity",
    "C4": "Maximum travel distance",
    "C5": "Number of stations",
    "C6": "Minimum resources per station",
    "C7": "Maximum resources per station",
    "C8": "Total resources available",
    "C9": "Valid variable domains",
    "C10": "Accessible stations only",
}


@dataclass(frozen=True)
class Violation:
    constraint: str
    message: str
    amount: float = 1

    def as_dict(self) -> dict:
        return {**asdict(self), "name": CONSTRAINTS[self.constraint]}


def validate(problem: Problem, solution: Solution) -> list[Violation]:
    found: list[Violation] = []
    sites, p = range(len(problem.sites)), problem.params

    def is_count(value) -> bool:
        return isinstance(value, int) and not isinstance(value, bool) and value >= 0

    # Domains come first: later checks index into the data.
    if len(solution.assignment) != len(problem.zones):
        return [Violation("C9", "The assignment does not cover the list of zones")]
    bad_sites = {j for j in solution.assignment if j is not None and j not in sites}
    bad_sites |= {j for j in solution.open_sites if j not in sites}
    if bad_sites:
        return [Violation("C9", f"Unknown site positions {sorted(bad_sites, key=str)}", len(bad_sites))]
    for r in RESOURCES:
        for j, units in solution.units(r).items():
            if j not in sites or not is_count(units):
                return [Violation("C9", f"Invalid {r} quantity {units!r} at position {j}")]
            if units and j not in solution.open_sites:
                found.append(
                    Violation("C9", f"{units} {r} units at closed site {problem.sites[j].label}", units)
                )

    for i, j in enumerate(solution.assignment):
        zone = problem.zones[i]
        if j is None:
            found.append(Violation("C1", f"Zone {zone.label} has no station"))
            continue
        if j not in solution.open_sites:
            found.append(Violation("C2", f"Zone {zone.label} uses closed site {problem.sites[j].label}"))
        excess = problem.distance_m[i][j] - p.max_distance_m
        if excess > 0:
            found.append(Violation("C4", f"Zone {zone.label} is {excess} m beyond the travel limit", excess))

    loads = solution.loads(problem)
    for j in sorted(solution.open_sites):
        site = problem.sites[j]
        if loads[j] > site.capacity:
            found.append(
                Violation(
                    "C3",
                    f"Site {site.label} serves {loads[j]} voters, capacity {site.capacity}",
                    loads[j] - site.capacity,
                )
            )
        if p.require_accessible and not site.accessible:
            found.append(Violation("C10", f"Site {site.label} is not accessible"))
        for r in RESOURCES:
            units, needed = solution.units(r).get(j, 0), problem.required_units(r, j, loads[j])
            limit = problem.resources[r].max_per_station
            if units < needed:
                found.append(
                    Violation(
                        "C6", f"Site {site.label} has {units} {r} units, needs {needed}", needed - units
                    )
                )
            if units > limit:
                found.append(
                    Violation("C7", f"Site {site.label} has {units} {r} units, limit {limit}", units - limit)
                )

    count = len(solution.open_sites)
    if count < p.min_stations:
        found.append(
            Violation("C5", f"{count} stations open, minimum {p.min_stations}", p.min_stations - count)
        )
    if count > problem.max_stations:
        found.append(
            Violation(
                "C5", f"{count} stations open, maximum {problem.max_stations}", count - problem.max_stations
            )
        )
    for r in RESOURCES:
        used, available = sum(solution.units(r).values()), problem.resources[r].available
        if used > available:
            found.append(Violation("C8", f"{used} {r} units used, {available} available", used - available))
    return found


def necessary_conditions(problem: Problem) -> list[Violation]:
    """Fast checks. Any entry proves that no feasible solution exists; an empty list proves nothing."""
    found = []
    p = problem.params
    for i, zone in enumerate(problem.zones):
        if not problem.reachable[i]:
            found.append(
                Violation(
                    "C4",
                    f"Zone {zone.label} has no permitted site within {p.max_distance_m} m "
                    f"that can hold its {zone.voters} voters",
                )
            )
    usable = sorted(
        (s.capacity for s in problem.sites if s.accessible or not p.require_accessible), reverse=True
    )
    best_capacity = sum(usable[: problem.max_stations])
    if best_capacity < problem.total_voters:
        found.append(
            Violation(
                "C3",
                f"The largest permitted sites hold {best_capacity} voters, {problem.total_voters} needed",
                problem.total_voters - best_capacity,
            )
        )
    if p.min_stations > len(usable):
        found.append(Violation("C5", f"{p.min_stations} stations required, {len(usable)} permitted sites"))
    for r in RESOURCES:
        res = problem.resources[r]
        needed = max(-(-problem.total_voters // res.voters_per_unit), p.min_stations * res.min_per_station)
        if needed > res.available:
            found.append(
                Violation(
                    "C8",
                    f"At least {needed} {r} units needed, {res.available} available",
                    needed - res.available,
                )
            )
    return found
