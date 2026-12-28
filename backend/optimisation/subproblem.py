"""Binary subproblems: a few zones to assign while the rest of the plan stays fixed."""

import itertools
from collections.abc import Iterator
from dataclasses import dataclass

from optimisation.problem import Problem


@dataclass(frozen=True)
class Subproblem:
    zones: tuple[int, ...]
    options: tuple[tuple[int, ...], ...]  # permitted sites of each zone
    base_load: dict[int, int]  # voters already served at each open site by zones outside
    # Station-count range, only for a subproblem that covers the whole instance.
    station_range: tuple[int, int] | None = None

    @property
    def sites(self) -> tuple[int, ...]:
        return tuple(sorted({j for sites in self.options for j in sites}))


def local_cost(problem: Problem, sub: Subproblem, choice: dict[int, int], opened: set[int]) -> int:
    """Exact cost in paise of the travel and stations this subproblem affects."""
    loads = {j: sub.base_load.get(j, 0) for j in sub.sites if j in sub.base_load or j in opened}
    for i, j in choice.items():
        loads[j] = loads.get(j, 0) + problem.zones[i].voters
    return sum(problem.pair_cost[i][j] for i, j in choice.items()) + sum(
        problem.station_cost(j, load) for j, load in loads.items()
    )


def is_locally_feasible(problem: Problem, sub: Subproblem, choice: dict[int, int], opened: set[int]) -> bool:
    if set(choice) != set(sub.zones):
        return False
    loads = dict(sub.base_load)
    for i, options in zip(sub.zones, sub.options, strict=True):
        if choice[i] not in options:
            return False
        loads[choice[i]] = loads.get(choice[i], 0) + problem.zones[i].voters
    if sub.station_range:
        low, high = sub.station_range
        if not low <= len(opened | set(choice.values())) <= high:
            return False
    return all(loads[j] <= problem.sites[j].capacity for j in choice.values())


def exhaustive_optimum(problem: Problem, sub: Subproblem, limit: int = 200_000) -> int | None:
    """Reference value from trying every assignment. Used to judge quantum results, never to make them."""
    size = 1
    for options in sub.options:
        size *= len(options)
    if size > limit or (sub.station_range and sub.station_range[0] > 1):
        return None
    costs = (
        local_cost(problem, sub, choice, set())
        for picks in itertools.product(*sub.options)
        if is_locally_feasible(problem, sub, choice := dict(zip(sub.zones, picks, strict=True)), set())
    )
    return min(costs, default=None)


def feasible_choices(problem: Problem, sub: Subproblem, limit: int = 5) -> Iterator[dict[int, int]]:
    """Depth-first search for a few feasible assignments, cheap sites first."""
    order = sorted(
        range(len(sub.zones)), key=lambda k: (len(sub.options[k]), -problem.zones[sub.zones[k]].voters)
    )
    loads, choice = dict(sub.base_load), {}
    budget = itertools.count()

    def search(depth: int) -> Iterator[dict[int, int]]:
        if next(budget) > 2000:
            return
        if depth == len(order):
            yield dict(choice)
            return
        i = sub.zones[order[depth]]
        voters = problem.zones[i].voters

        def added(j: int) -> int:
            return problem.pair_cost[i][j] + (
                0 if j in loads else problem.station_cost(j, problem.target_load[j])
            )

        for j in sorted(sub.options[order[depth]], key=added):
            before = loads.get(j)
            if (before or 0) + voters > problem.sites[j].capacity:
                continue
            loads[j], choice[i] = (before or 0) + voters, j
            yield from search(depth + 1)
            del choice[i]
            if before is None:
                del loads[j]
            else:
                loads[j] = before

    yield from itertools.islice(search(0), limit)
