"""Classical reconstruction: turns zone assignments into a complete plan and repairs it if possible.

Every change is counted, so a result can state how much of it came from repair.
"""

from dataclasses import asdict, dataclass

from optimisation.problem import Problem, Solution, evaluate, with_minimal_resources
from optimisation.validator import validate


@dataclass
class RepairLog:
    zones_placed: int = 0  # zones that arrived without a station
    zones_moved: int = 0
    stations_opened: int = 0
    stations_closed: int = 0

    as_dict = asdict

    @property
    def used(self) -> bool:
        return any(asdict(self).values())


def score(problem: Problem, solution: Solution) -> tuple[float, int]:
    """Order plans by total violation first and by cost second."""
    return sum(v.amount for v in validate(problem, solution)), evaluate(problem, solution).total


def _loads(problem: Problem, assignment: list[int | None]) -> dict[int, int]:
    loads: dict[int, int] = {}
    for i, j in enumerate(assignment):
        if j is not None:
            loads[j] = loads.get(j, 0) + problem.zones[i].voters
    return loads


def _fix_capacity(problem: Problem, assignment: list[int | None], max_steps: int, frozen: set[int]) -> None:
    """Tabu search over single moves and swaps until no zone is unplaced and no site is overfull."""
    capacity = [s.capacity for s in problem.sites]
    voters = [z.voters for z in problem.zones]
    loads = _loads(problem, assignment)
    tabu: dict[tuple[int, int], int] = {}

    def over(j: int, load: int) -> int:
        return max(0, load - capacity[j])

    def station(j: int, load: int) -> int:
        return problem.station_cost(j, load) if load else 0

    def place(i: int, j: int, step: int) -> None:
        old = assignment[i]
        if old is not None:
            loads[old] -= voters[i]
            tabu[i, old] = step + 12
        loads[j] = loads.get(j, 0) + voters[i]
        assignment[i] = j

    for step in range(max_steps):
        unplaced = [i for i, j in enumerate(assignment) if j is None]
        if unplaced:
            i = max(unplaced, key=lambda k: voters[k])
            options = [j for j in problem.reachable[i] if j not in frozen]
            if not options:
                return
            place(
                i,
                min(
                    options,
                    key=lambda j: (
                        over(j, loads.get(j, 0) + voters[i]),
                        problem.pair_cost[i][j]
                        + station(j, loads.get(j, 0) + voters[i])
                        - station(j, loads.get(j, 0)),
                    ),
                ),
                step,
            )
            continue
        overfull = [j for j, load in loads.items() if load > capacity[j]]
        if not overfull:
            return
        source = max(overfull, key=lambda j: over(j, loads[j]))
        moves = []
        for i in (k for k, j in enumerate(assignment) if j == source):
            for j in problem.reachable[i]:
                if j == source or j in frozen or tabu.get((i, j), 0) > step:
                    continue
                target_load = loads.get(j, 0)
                excess = over(source, loads[source] - voters[i]) + over(j, target_load + voters[i])
                cost = (
                    problem.pair_cost[i][j]
                    - problem.pair_cost[i][source]
                    + station(j, target_load + voters[i])
                    - station(j, target_load)
                )
                moves.append((excess - over(j, target_load), cost, i, j, None))
                for k in (k for k, s in enumerate(assignment) if s == j):
                    if voters[k] < voters[i] and source in problem.reachable[k]:
                        delta = voters[i] - voters[k]
                        excess = over(source, loads[source] - delta) + over(j, target_load + delta)
                        cost = (
                            problem.pair_cost[i][j]
                            - problem.pair_cost[i][source]
                            + problem.pair_cost[k][source]
                            - problem.pair_cost[k][j]
                        )
                        moves.append((excess - over(j, target_load), cost, i, j, k))
        if not moves:
            return
        _, _, i, j, swapped = min(moves, key=lambda m: m[:4])
        place(i, j, step)
        if swapped is not None:
            place(swapped, source, step)


def repair(
    problem: Problem, assignment: list[int | None], max_steps: int = 400
) -> tuple[Solution, RepairLog]:
    """Try to turn an assignment into a feasible plan. The caller must still validate the result."""
    before = list(assignment)
    current = list(assignment)
    extra_open: set[int] = set()
    _fix_capacity(problem, current, max_steps, frozen=set())
    best = with_minimal_resources(problem, current)

    def close_one(solution: Solution) -> Solution | None:
        """The best plan after closing one open station and re-placing its zones."""
        options = []
        for j in sorted(solution.open_sites):
            trial = [None if s == j else s for s in solution.assignment]
            closed = {s for s in range(len(problem.sites)) if s not in solution.open_sites} | {j}
            _fix_capacity(problem, trial, max_steps // 4, frozen=closed)
            options.append(with_minimal_resources(problem, trial))
        return min(options, key=lambda s: score(problem, s), default=None)

    # Too many stations, or too few staff, EVMs or security: fewer stations need fewer minimum units.
    while any(v.constraint in ("C5", "C8") for v in validate(problem, best)):
        if len(best.open_sites) < problem.params.min_stations:
            closed = [
                j
                for j, s in enumerate(problem.sites)
                if j not in best.open_sites and (s.accessible or not problem.params.require_accessible)
            ]
            if not closed:
                break
            extra_open.add(min(closed, key=lambda j: problem.station_cost(j, 0)))
            candidate = with_minimal_resources(problem, best.assignment, extra_open)
        else:
            candidate = close_one(best)
        if candidate is None or score(problem, candidate) >= score(problem, best):
            break
        best = candidate

    log = RepairLog(
        zones_placed=sum(a is None and b is not None for a, b in zip(before, best.assignment, strict=True)),
        zones_moved=sum(
            a is not None and a != b for a, b in zip(before, best.assignment, strict=True)
        ),
        stations_opened=len(best.open_sites - set(before)),
        stations_closed=len({j for j in before if j is not None} - best.open_sites),
    )  # fmt: skip
    return best, log
