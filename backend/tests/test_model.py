"""The mathematical model: objective arithmetic and one test per mandatory constraint."""

import dataclasses

import pytest

from optimisation.problem import evaluate, with_minimal_resources
from optimisation.validator import CONSTRAINTS, necessary_conditions, validate
from tests.factories import make_problem


@pytest.fixture
def problem():
    return make_problem()


@pytest.fixture
def valid(problem):
    solution = with_minimal_resources(problem, [0, 0, 1])
    assert validate(problem, solution) == []
    return solution


def broken(problem, solution) -> set[str]:
    return {v.constraint for v in validate(problem, solution)}


def test_objective_matches_a_hand_calculation(problem, valid):
    # Travel: (400*1 + 500*2 + 600*1.5) voter-km * 6 rupees = 13,800.
    # Loads 900 and 600 against targets 750 and 900: deviation 150 + 300 = 450.
    # Staff 5 + 3, EVM 2 + 1, security 2 + 3 (high-risk site).
    assert evaluate(problem, valid).rupees() == {
        "distance": 13_800, "station": 22_000, "staff": 8_000, "evm": 6_000, "security": 4_500,
        "imbalance": 450, "total": 54_750,
    }  # fmt: skip


def test_objective_weights_scale_only_their_own_component(problem, valid):
    base = evaluate(problem, valid)
    for name in ("distance", "station", "staff", "evm", "security", "imbalance"):
        weighted = evaluate(make_problem(**{f"weight_{name}": 3.0}), valid)
        expected = dataclasses.replace(base, **{name: 3 * getattr(base, name)})
        assert weighted == expected


def test_objective_equals_pair_costs_plus_station_costs(problem, valid):
    separable = sum(problem.pair_cost[i][j] for i, j in enumerate(valid.assignment))
    separable += problem.station_cost(0, 900) + problem.station_cost(1, 600)
    assert evaluate(problem, valid).total == separable


def test_c1_every_zone_needs_a_station(problem, valid):
    valid.assignment[2] = None
    assert "C1" in broken(problem, valid)


def test_c2_assignment_only_to_open_stations(problem, valid):
    valid.open_sites.remove(1)
    for r in ("staff", "evm", "security"):
        valid.units(r).pop(1)
    assert broken(problem, valid) == {"C2"}


def test_c3_station_capacity():
    tight = make_problem(capacities=(899, 1200))
    assert broken(tight, with_minimal_resources(tight, [0, 0, 1])) == {"C3"}
    exact = make_problem(capacities=(900, 1200))
    assert broken(exact, with_minimal_resources(exact, [0, 0, 1])) == set()


def test_c4_maximum_distance(valid):
    assert broken(make_problem(max_distance_m=2000), valid) == set()
    assert broken(make_problem(max_distance_m=1999), valid) == {"C4"}


def test_c5_station_count(valid):
    three = {
        "capacities": (1000, 1200, 1000),
        "fixed": (1, 1, 1),
        "high_risk": (False, True, False),
        "accessible": (True, True, True),
        "distances": ((1000, 3000, 1), (2000, 1000, 1), (3000, 1500, 1)),
    }
    assert broken(make_problem(**three, min_stations=3), valid) == {"C5"}
    assert broken(make_problem(**three, max_stations=1), valid) == {"C5"}
    assert broken(make_problem(**three, min_stations=2, max_stations=2), valid) == set()


@pytest.mark.parametrize("resource", ["staff", "evm", "security"])
def test_c6_minimum_resources(problem, valid, resource):
    valid.units(resource)[0] -= 1
    assert broken(problem, valid) == {"C6"}


def test_c6_applies_to_an_open_station_without_voters(problem):
    solution = with_minimal_resources(problem, [1, 1, None], also_open=[0])
    assert (solution.staff[0], solution.evm[0], solution.security[0]) == (3, 1, 1)
    assert solution.security[1] == 3  # base 1 plus 2 for high risk


def test_c7_maximum_resources_per_station(valid):
    assert broken(make_problem(max_units=(4, 5, 10)), valid) == {"C7"}


@pytest.mark.parametrize("supply", [(7, 10, 20), (30, 2, 20), (30, 10, 4)])
def test_c8_global_supply(valid, supply):
    assert broken(make_problem(supply=supply), valid) == {"C8"}
    assert broken(make_problem(supply=(8, 3, 5)), valid) == set()


@pytest.mark.parametrize("units", [-1, 2.5, True, "3"])
def test_c9_resources_are_non_negative_integers(problem, valid, units):
    valid.staff[0] = units
    assert broken(problem, valid) == {"C9"}


def test_c9_unknown_site_length_and_closed_site(problem, valid):
    assert broken(problem, dataclasses.replace(valid, assignment=[0, 0, 7])) == {"C9"}
    assert broken(problem, dataclasses.replace(valid, assignment=[0, 0])) == {"C9"}
    closed = with_minimal_resources(make_problem(capacities=(1500, 1200)), [0, 0, 0])
    closed.staff[1] = 2
    assert broken(make_problem(capacities=(1500, 1200)), closed) == {"C9"}


def test_c10_accessibility(valid):
    strict = make_problem(accessible=(True, False), require_accessible=True)
    assert broken(strict, valid) == {"C10"}
    assert all(1 not in options for options in strict.reachable)


def test_every_constraint_has_a_test():
    source = open(__file__).read().lower()
    assert all(f"def test_{c.lower()}_" in source for c in CONSTRAINTS)


@pytest.mark.parametrize("change", [
    {"max_distance_m": 900}, {"capacities": (500, 800)}, {"supply": (7, 10, 20)}, {"supply": (30, 2, 20)},
    {"max_stations": 1}, {"voters": (400, 500, 1300)}, {"min_stations": 3},
])  # fmt: skip
def test_necessary_conditions_detect_impossible_instances(change):
    assert necessary_conditions(make_problem(**change))


def test_checksum_changes_with_any_input(problem):
    assert problem.checksum == make_problem().checksum
    assert problem.checksum != make_problem(voters=(401, 500, 600)).checksum
    assert problem.checksum != make_problem(weight_staff=1.1).checksum
    assert problem.checksum != make_problem(supply=(31, 10, 20)).checksum


@pytest.mark.parametrize("change", [
    {"voters": (0, 1, 1)}, {"distances": ((1, 2),)}, {"weight_distance": -1}, {"target_utilisation": 0},
    {"min_stations": 0}, {"min_stations": 2, "max_stations": 1}, {"supply": (-1, 1, 1)},
])  # fmt: skip
def test_invalid_data_is_rejected(change):
    with pytest.raises(ValueError):
        make_problem(**change)


def test_messages_use_codes_and_codes_do_not_change_the_instance(problem):
    named = dataclasses.replace(
        problem, zones=tuple(dataclasses.replace(z, code=f"Z{z.id:03}") for z in problem.zones)
    )
    assert named.checksum == problem.checksum
    unserved = with_minimal_resources(named, [0, 0, None])
    assert [v.message for v in validate(named, unserved)] == ["Zone Z003 has no station"]
