"""Reconstruction, repair and the complete pipeline compared with CP-SAT."""

import pytest

from optimisation import classical, hybrid
from optimisation.benchmark import make_instance
from optimisation.problem import evaluate
from optimisation.quantum import QuantumConfig
from optimisation.reconstruct import repair
from optimisation.validator import validate
from tests.factories import make_problem

FAST = QuantumConfig(layers=1, shots=1024, iterations=15, max_qubits=12, refinement_rounds=1)
EXACT = classical.ClassicalConfig(time_limit_seconds=20)


@pytest.mark.parametrize("size,seed", [((5, 3), 2), ((10, 5), 7), ((20, 8), 7)])
def test_hybrid_plan_is_feasible_and_never_better_than_the_optimum(size, seed):
    problem = make_instance(*size, seed=seed)
    result = hybrid.solve(problem, FAST)
    baseline = classical.solve(problem, EXACT)
    assert baseline.status == "optimal" and result.status == "feasible"
    assert validate(problem, result.solution) == []
    assert evaluate(problem, result.solution).total == result.objective >= baseline.objective
    assert result.objective <= 1.25 * baseline.objective
    assert result.experiments and all(e.num_variables <= 12 for e in result.experiments)


def test_every_subproblem_uses_the_whole_pipeline_and_is_traceable():
    problem = make_instance(10, 5, seed=2)
    result = hybrid.solve(problem, FAST)
    built = [e for e in result.experiments if e.phase == "construction"]
    covered = [z for e in built for z in e.details["zones"]]
    assert sorted(covered) == [z.id for z in problem.zones]
    assert any(e.shots for e in result.experiments)


def test_refinement_never_makes_the_plan_worse():
    history = hybrid.solve(make_instance(20, 8, seed=2), FAST).details["history"]
    objectives = [h["objective"] for h in history]
    assert objectives == sorted(objectives, reverse=True)


@pytest.mark.parametrize("change", [
    {"supply": (2, 10, 20)}, {"max_distance_m": 900},
    {"voters": (400, 500, 300), "supply": (30, 2, 20), "capacities": (1000, 1000)},
    {"voters": (700, 700, 700), "capacities": (1200, 1200)},
])  # fmt: skip
def test_impossible_instances_are_reported_as_infeasible(change):
    problem = make_problem(**change)
    assert classical.solve(problem, EXACT).status == "infeasible"
    result = hybrid.solve(problem, FAST)
    assert result.status == "infeasible" and result.reasons


def test_cancellation():
    seen = []
    result = hybrid.solve(
        make_instance(20, 8, seed=7), FAST, on_experiment=lambda e, p, s: seen.append(p),
        should_stop=lambda: len(seen) >= 2,
    )  # fmt: skip
    assert result.status == "cancelled" and result.solution is None and len(seen) == 2


def test_station_limits_hold_after_reconstruction():
    for limits in ({"max_stations": 4}, {"min_stations": 5}):
        problem = make_instance(10, 5, seed=7, **limits)
        assert classical.solve(problem, EXACT).status == "optimal"
        result = hybrid.solve(problem, FAST)
        assert result.status == "feasible", result.reasons


# Repair ----------------------------------------------------------------------------------


def test_repair_leaves_a_feasible_plan_alone():
    problem = make_problem()
    solution, log = repair(problem, [0, 0, 1])
    assert solution.assignment == [0, 0, 1] and not log.used


def test_repair_counts_what_it_changes():
    problem = make_problem()
    solution, log = repair(problem, [0, None, None])
    assert validate(problem, solution) == []
    assert log.zones_placed == 2 and log.stations_opened >= 1


def test_repair_resolves_overload_and_station_limits():
    problem = make_instance(20, 8, seed=7)
    solution, log = repair(problem, [options[0] for options in problem.reachable])
    assert validate(problem, solution) == [] and log.used
    roomy = make_problem(capacities=(2000, 2000), max_stations=1)
    solution, log = repair(roomy, [0, 0, 1])
    assert validate(roomy, solution) == [] and log.stations_closed == 1


def test_failed_repair_still_shows_violations():
    problem = make_problem(voters=(700, 700, 700), capacities=(1200, 1200))
    solution, _ = repair(problem, [0, 1, None])
    assert validate(problem, solution)
