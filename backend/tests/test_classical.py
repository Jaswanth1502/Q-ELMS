"""CP-SAT against exhaustive search, and its handling of limits and infeasibility."""

import itertools
import threading

import pytest

from optimisation.benchmark import make_instance
from optimisation.classical import ClassicalConfig, solve
from optimisation.problem import evaluate, with_minimal_resources
from optimisation.validator import validate
from tests.factories import make_problem

ONE_WORKER = ClassicalConfig(time_limit_seconds=20, workers=1)


def exhaustive_optimum(problem) -> int | None:
    best = None
    sites = range(len(problem.sites))
    for assignment in itertools.product(sites, repeat=len(problem.zones)):
        unused = [j for j in sites if j not in assignment]
        for extra in range(len(unused) + 1):
            for also_open in itertools.combinations(unused, extra):
                solution = with_minimal_resources(problem, list(assignment), also_open)
                if not validate(problem, solution):
                    cost = evaluate(problem, solution).total
                    best = cost if best is None else min(best, cost)
    return best


@pytest.mark.parametrize("problem", [
    make_problem(),
    make_problem(min_stations=2),
    make_problem(capacities=(2000, 2000), max_stations=1),
    make_problem(capacities=(2000, 2000), weight_imbalance=20),
    make_problem(capacities=(2000, 2000), weight_station=0, weight_distance=5),
    make_problem(capacities=(2000, 2000), supply=(8, 3, 3)),
    make_problem(capacities=(2000, 2000), accessible=(True, False), require_accessible=True),
    *[make_instance(5, 4, seed=s) for s in range(1, 5)],
    make_instance(5, 4, seed=2, min_stations=3),
])  # fmt: skip
def test_optimum_equals_exhaustive_search(problem):
    result, expected = solve(problem, ONE_WORKER), exhaustive_optimum(problem)
    if expected is None:
        assert result.status == "infeasible"
    else:
        assert (result.status, result.objective) == ("optimal", expected)
        assert result.violations == []


@pytest.mark.parametrize("size", [(10, 5), (20, 8), (40, 20)])
def test_district_solutions_satisfy_every_constraint(size):
    problem = make_instance(*size, seed=3)
    result = solve(problem, ONE_WORKER)
    assert result.status in ("optimal", "feasible"), result.reasons
    assert validate(problem, result.solution) == []
    assert result.best_bound <= result.objective + 1
    assert result.history


def test_same_input_gives_the_same_solution():
    problem = make_instance(20, 8, seed=4)
    first, second = solve(problem, ONE_WORKER), solve(problem, ONE_WORKER)
    assert first.solution == second.solution


@pytest.mark.parametrize("change,word", [
    ({"max_distance_m": 900}, "within 900 m"),
    ({"supply": (2, 10, 20)}, "staff"),
    # Passes the quick checks: 2 EVMs suffice by voters, but both sites must open and need 3.
    ({"voters": (400, 500, 300), "supply": (30, 2, 20), "capacities": (1000, 1000)}, "EVM"),
])  # fmt: skip
def test_infeasible_instances_are_explained(change, word):
    result = solve(make_problem(**change), ONE_WORKER)
    assert result.status == "infeasible" and result.solution is None
    assert word in " ".join(result.reasons)


def test_time_limit_never_yields_an_unvalidated_answer():
    problem = make_instance(80, 30, seed=1)
    result = solve(problem, ClassicalConfig(time_limit_seconds=1, workers=2))
    assert result.seconds < 5
    assert result.status in ("feasible", "unknown")
    if result.solution:
        assert validate(problem, result.solution) == []
        assert result.gap >= 0


def test_cancellation_stops_the_solver():
    cancelled = threading.Event()
    threading.Timer(0.5, cancelled.set).start()
    result = solve(
        make_instance(80, 30), ClassicalConfig(time_limit_seconds=30, workers=2), cancelled=cancelled
    )
    assert result.status == "cancelled" and result.seconds < 5


def test_generated_districts_are_feasible_when_every_zone_has_a_site_in_range():
    for seed in range(8):
        problem = make_instance(30, 12, seed=seed, max_distance_m=30_000)
        assert solve(problem, ClassicalConfig(time_limit_seconds=2)).solution is not None, seed
