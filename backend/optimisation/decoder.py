"""Bitstrings back to station choices, checked against the real constraints."""

from dataclasses import dataclass

from optimisation.problem import Problem
from optimisation.qubo import Qubo
from optimisation.subproblem import Subproblem, is_locally_feasible, local_cost


@dataclass(frozen=True)
class Candidate:
    choice: dict[int, int]  # zone -> site
    opened: frozenset[int]  # sites whose x variable is 1
    cost: int  # exact local cost in paise


def decode(problem: Problem, sub: Subproblem, qubo: Qubo, bits: int) -> Candidate | None:
    """The candidate a measured state stands for, or None if it breaks any constraint.

    Penalties are not trusted: the check uses exact voters and capacities.
    """
    opened = frozenset(j for j, var in qubo.x.items() if bits >> var & 1)
    choice: dict[int, int] = {}
    for (i, j), var in qubo.y.items():
        if bits >> var & 1:
            if i in choice or (j in qubo.x and j not in opened):
                return None
            choice[i] = j
    if not is_locally_feasible(problem, sub, choice, set(opened)):
        return None
    if not sub.station_range or sub.station_range[0] <= 1:
        # A station opened for nobody only adds cost, so it is left closed.
        opened = frozenset(opened & set(choice.values()))
    return Candidate(choice, opened, local_cost(problem, sub, choice, set(opened)))
