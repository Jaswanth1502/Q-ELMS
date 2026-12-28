"""The hybrid pipeline for instances that are too large to encode at once.

1. Classical preprocessing: impossible pairs are removed, impossible instances rejected.
2. Decomposition: nearby zones are grouped until the qubit limit is reached.
3. Per group: QUBO, QAOA on Aer, decoding. Groups are solved in turn, each seeing the capacity
   left by the previous ones.
4. Refinement: zones around one station are released and solved again. A new assignment is kept
   only if the complete plan improves.
5. Classical reconstruction of resources, with counted repair.
6. Validation of the complete original problem.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass, field

from optimisation.problem import Problem, Solution, evaluate, with_minimal_resources
from optimisation.quantum import (
    Cancelled,
    Experiment,
    QuantumConfig,
    grow_subproblem,
    run_experiment,
    with_seed,
)
from optimisation.reconstruct import RepairLog, repair, score
from optimisation.validator import Violation, necessary_conditions, validate


@dataclass
class HybridResult:
    status: str  # feasible, infeasible or cancelled
    solution: Solution | None = None
    objective: int | None = None  # paise
    violations: list[Violation] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    experiments: list[Experiment] = field(default_factory=list)
    repair: RepairLog = field(default_factory=RepairLog)
    seconds: float = 0.0
    details: dict = field(default_factory=dict)


def _loads(problem: Problem, assignment: list[int | None]) -> dict[int, int]:
    loads: dict[int, int] = {}
    for i, j in enumerate(assignment):
        if j is not None:
            loads[j] = loads.get(j, 0) + problem.zones[i].voters
    return loads


def _separation(problem: Problem, a: int, b: int) -> float:
    """How differently two zones see the candidate sites. Small for zones that are close together."""
    pairs = zip(problem.distance_m[a], problem.distance_m[b], strict=True)
    return max(abs(x - y) for x, y in pairs)


def solve(
    problem: Problem,
    config: QuantumConfig = QuantumConfig(),
    on_experiment: Callable[[Experiment, int, str], None] | None = None,
    should_stop: Callable[[], bool] = lambda: False,
) -> HybridResult:
    started = time.perf_counter()
    result = HybridResult("infeasible")
    impossible = necessary_conditions(problem)
    if impossible:
        result.violations = impossible
        result.reasons = [v.message for v in impossible]
        result.seconds = time.perf_counter() - started
        return result
    try:
        _pipeline(problem, config, result, on_experiment, should_stop)
    except Cancelled:
        result = HybridResult("cancelled", experiments=result.experiments)
    result.seconds = time.perf_counter() - started
    return result


def _pipeline(problem, config, result: HybridResult, on_experiment, should_stop) -> None:
    zones = range(len(problem.zones))
    assignment: list[int | None] = [None] * len(zones)
    history: list[dict] = []

    def experiment(sub, phase: str, percent: int):
        sequence = len(result.experiments) + 1
        candidate, record = run_experiment(problem, sub, with_seed(config, sequence), phase, should_stop)
        result.experiments.append(record)
        if on_experiment:
            on_experiment(record, percent, f"{phase.capitalize()}: subproblem {sequence}")
        return candidate, record

    # Construction -------------------------------------------------------------------------
    waiting, unsolved = set(zones), []
    while waiting:
        loads = _loads(problem, assignment)
        # Start where the choice is narrowest, so scarce capacity is used first.
        start = min(waiting, key=lambda i: (len(problem.reachable[i]), -problem.zones[i].voters, i))
        order = sorted(waiting, key=lambda i: (i != start, _separation(problem, start, i), i))
        sub = grow_subproblem(problem, order, loads, config)
        if sub is None:
            unsolved += sorted(waiting)
            break
        candidate, _ = experiment(sub, "construction", 5 + round(50 * (1 - len(waiting) / len(zones))))
        if candidate:
            for i, j in candidate.choice.items():
                assignment[i] = j
        else:
            unsolved += sub.zones
        waiting -= set(sub.zones)

    placed_by_quantum = sum(j is not None for j in assignment)
    current, result.repair = repair(problem, assignment)
    current_score = score(problem, current)
    history.append(
        {"step": "construction", "violation": current_score[0], "objective": current_score[1] / 100}
    )

    # Refinement ---------------------------------------------------------------------------
    accepted = 0
    for round_number in range(config.refinement_rounds):
        improved = False
        base = _loads(problem, current.assignment)
        stations = sorted(base, key=lambda j: problem.station_cost(j, base[j]) / base[j], reverse=True)
        for position, j in enumerate(stations):
            members = [i for i, s in enumerate(current.assignment) if s == j]
            if not members:
                continue
            order = sorted(members, key=lambda i: problem.distance_m[i][j])
            order += sorted(
                (i for i in zones if i not in members), key=lambda i: (problem.distance_m[i][j], i)
            )
            # Zones are released one by one until the subproblem reaches the qubit limit.
            sub = _release(problem, order, current.assignment, config)
            if sub is None:
                continue
            done = (round_number + position / len(stations)) / config.refinement_rounds
            candidate, record = experiment(sub, "refinement", 55 + round(40 * done))
            if candidate is None:
                continue
            trial = list(current.assignment)
            for i, s in candidate.choice.items():
                trial[i] = s
            plan = with_minimal_resources(problem, trial)
            if len(plan.open_sites) < problem.params.min_stations:
                plan = repair(problem, trial)[0]
            if score(problem, plan) < current_score:
                current, current_score = plan, score(problem, plan)
                record.details["accepted"] = True
                accepted += 1
                improved = True
                history.append(
                    {"step": f"refinement {len(result.experiments)}", "violation": current_score[0],
                     "objective": current_score[1] / 100}
                )  # fmt: skip
        if not improved:
            break

    # Final validation of the complete original problem --------------------------------------
    result.violations = validate(problem, current)
    result.solution = current
    result.objective = evaluate(problem, current).total
    result.status = "infeasible" if result.violations else "feasible"
    result.reasons = [v.message for v in result.violations]
    result.details = {
        "subproblems": len(result.experiments),
        "zones_placed_by_quantum": placed_by_quantum,
        "zones_without_quantum_candidate": len(unsolved),
        "refinements_accepted": accepted,
        "repair": result.repair.as_dict(),
        "history": history,
    }


def _release(problem, order, assignment, config: QuantumConfig):
    """The largest subproblem made of the first zones in `order`, with all other zones fixed."""
    best = None
    for count in range(1, 9):
        chosen = order[:count]
        remaining = [None if i in chosen else j for i, j in enumerate(assignment)]
        loads = _loads(problem, remaining)
        sub = grow_subproblem(problem, chosen, loads, config)
        if sub is None or len(sub.zones) < len(chosen):
            break
        best = sub
    return best
