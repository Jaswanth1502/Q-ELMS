"""QUBO exactness, Ising conversion, QAOA execution and decoding."""

import itertools

import numpy as np
import pytest
from qiskit.quantum_info import Statevector
from qiskit_optimization import QuadraticProgram

from optimisation.benchmark import make_instance
from optimisation.decoder import decode
from optimisation.ising import to_ising
from optimisation.qaoa import QaoaConfig, build_circuit, cvar, run_qaoa
from optimisation.quantum import (
    QuantumConfig,
    presolve,
    random_feasible_fraction,
    run_experiment,
    whole_problem,
)
from optimisation.qubo import Quadratic, build_qubo, encode, slack_weights
from optimisation.subproblem import Subproblem, exhaustive_optimum
from tests.factories import make_problem

FAST = QuantumConfig(layers=1, shots=1024, iterations=15, max_qubits=14)

# One case for each way capacity and station counts can be encoded.
CASES = {
    "redundant": make_problem(capacities=(2000, 2000)),
    "pairwise": make_problem(voters=(600, 600, 600), capacities=(1000, 1900)),
    "slack": make_problem(voters=(400, 400, 400), capacities=(1000, 1000)),
    "count": make_problem(
        voters=(400, 400), capacities=(1000,) * 3, fixed=(1, 1, 90_000), high_risk=(False,) * 3,
        accessible=(True,) * 3, distances=((100, 900, 300), (100, 900, 300)), min_stations=2, max_stations=2),
}  # fmt: skip


@pytest.mark.parametrize("name", CASES)
def test_ground_state_is_feasible_and_minimises_the_objective(name):
    """Exhaustive proof on small cases that the penalty weight is large enough."""
    problem = CASES[name]
    sub = whole_problem(problem)
    qubo = build_qubo(problem, sub)
    if name != "count":
        assert qubo.capacity_mode == name
    total = qubo.total().energies(qubo.size)
    objective = qubo.objective.energies(qubo.size)
    feasible = qubo.violation.energies(qubo.size) < 1e-6
    assert feasible.any() and objective.min() >= -1e-6
    ground = int(total.argmin())
    assert feasible[ground]
    assert total[ground] == pytest.approx(objective[feasible].min())
    assert total[~feasible].min() > total[ground]
    assert decode(problem, sub, qubo, ground) is not None


@pytest.mark.parametrize("name", CASES)
def test_encoded_feasible_states_decode_to_feasible_candidates(name):
    problem = CASES[name]
    sub = whole_problem(problem)
    qubo = build_qubo(problem, sub)
    violation = qubo.violation.energies(qubo.size)
    decodable = [decode(problem, sub, qubo, b) is not None for b in range(1 << qubo.size)]
    assert all(decodable[b] for b in np.flatnonzero(violation < 1e-6))
    assert random_feasible_fraction(problem, sub, qubo) == pytest.approx(np.mean(decodable))


def test_violation_counts_each_broken_constraint():
    problem = CASES["redundant"]
    qubo = build_qubo(problem, whole_problem(problem))
    good = encode(qubo, {0: 0, 1: 0, 2: 1})
    assert qubo.violation.value(good) == 0
    assert qubo.violation.value(good ^ 1 << qubo.y[0, 0]) == 1  # zone without a station
    assert qubo.violation.value(good | 1 << qubo.y[0, 1]) == 1  # zone with two stations
    assert qubo.violation.value(good ^ 1 << qubo.x[1]) == 1  # closed station in use


def test_quadratic_table_matches_direct_evaluation():
    rng = np.random.default_rng(3)
    q = Quadratic(2.5)
    for a in range(6):
        q.linear[a] = rng.normal()
    for a, c in itertools.combinations(range(6), 2):
        q.add_product(c, a, rng.normal())
    assert q.energies(6) == pytest.approx([q.value(b) for b in range(64)])


@pytest.mark.parametrize("limit", range(20))
def test_slack_reaches_every_value_and_no_more(limit):
    weights = slack_weights(limit)
    sums = {sum(c) for n in range(len(weights) + 1) for c in itertools.combinations(weights, n)}
    assert sums == set(range(limit + 1))


@pytest.mark.parametrize("name", ["pairwise", "slack"])
def test_ising_matches_qubo_and_qiskit_optimization(name):
    problem = CASES[name]
    qubo = build_qubo(problem, whole_problem(problem))
    total, n = qubo.total(), qubo.size
    ising = to_ising(total, n)
    diagonal = ising.operator().to_matrix(sparse=True).diagonal().real + ising.offset
    assert diagonal == pytest.approx(total.energies(n))

    program = QuadraticProgram()
    for name_ in qubo.names:
        program.binary_var(name_)
    program.minimize(total.offset, dict(total.linear), dict(total.quadratic))
    operator, offset = program.to_ising()
    assert operator.to_matrix(sparse=True).diagonal().real + offset == pytest.approx(diagonal)


def test_circuit_applies_the_cost_and_mixer_unitaries():
    """Compare the circuit with exp(-i beta X) exp(-i gamma H) computed directly."""
    total = Quadratic(0.0, {0: 1.0, 1: -2.0, 2: 0.5}, {(0, 1): 1.5, (1, 2): -0.7})
    ising = to_ising(total, 3)
    circuit, theta = build_circuit(ising, 1)
    gamma, beta = 0.37, 0.61
    state = Statevector(circuit.assign_parameters(dict(zip(theta, [gamma, beta], strict=True)))).data
    phases = np.exp(-1j * gamma * ising.operator().to_matrix().diagonal() / ising.scale)
    mixer = np.array([[np.cos(beta), -1j * np.sin(beta)], [-1j * np.sin(beta), np.cos(beta)]])
    expected = np.kron(np.kron(mixer, mixer), mixer) @ (phases / np.sqrt(8))
    assert abs(np.vdot(expected, state)) == pytest.approx(1)


def test_cvar_is_the_mean_of_the_best_shots():
    energies, shots = np.array([5.0, 1.0, 3.0]), np.array([5, 2, 3])
    assert cvar(energies, shots, 1.0) == pytest.approx(3.6)
    assert cvar(energies, shots, 0.2) == pytest.approx(1.0)
    assert cvar(energies, shots, 0.4) == pytest.approx(2.0)


def test_qaoa_reports_what_it_ran():
    problem = CASES["pairwise"]
    qubo = build_qubo(problem, whole_problem(problem))
    energies = qubo.total().energies(qubo.size)
    result = run_qaoa(to_ising(qubo.total(), qubo.size), lambda s: energies[s], QaoaConfig(2, 2000, 40))
    assert sum(result.counts.values()) == 2000
    assert result.evaluations == len(result.convergence) + 1
    assert min(result.convergence) <= result.convergence[0]
    assert result.depth > 0 and result.two_qubit_gates == 2 * 2 * len(qubo.total().quadratic)


@pytest.mark.parametrize("name", ["redundant", "pairwise"])
def test_qaoa_samples_feasible_states_more_often_than_random_guessing(name):
    # Not claimed for the slack encoding, where QAOA is close to random; see the known limitations.
    problem = CASES[name]
    rates = [
        run_experiment(problem, whole_problem(problem), QuantumConfig(seed=s))[1].feasible_shot_fraction
        for s in (1, 2, 3)
    ]
    qubo = build_qubo(problem, whole_problem(problem))
    assert np.mean(rates) > 3 * random_feasible_fraction(problem, whole_problem(problem), qubo)


@pytest.mark.parametrize("name", CASES)
def test_experiment_finds_the_optimum_of_small_cases(name):
    problem = CASES[name]
    sub = whole_problem(problem)
    candidate, record = run_experiment(problem, sub, QuantumConfig(iterations=30))
    assert candidate is not None and set(candidate.choice) == set(sub.zones)
    assert record.is_hardware is False and "simulator" in record.backend_name
    assert record.num_variables == len(record.details["variables"])
    assert record.num_interactions == len(record.details["quadratic"])
    assert record.ground_state_energy <= record.best_energy <= record.expected_energy
    assert 0 < record.feasible_shot_fraction <= 1
    reference = exhaustive_optimum(problem, sub)
    if reference is not None:
        assert candidate.cost == reference


def test_experiment_is_reproducible():
    problem = CASES["slack"]
    runs = [run_experiment(problem, whole_problem(problem), FAST) for _ in range(2)]
    assert runs[0][0] == runs[1][0]
    assert runs[0][1].details["top_samples"] == runs[1][1].details["top_samples"]


def test_an_unsatisfiable_subproblem_is_reported_not_hidden():
    problem = make_problem(voters=(900, 900, 900), capacities=(1000, 1000))
    candidate, record = run_experiment(problem, whole_problem(problem), FAST)
    assert candidate is None and record.outcome == "no feasible sample"
    assert record.feasible_candidates == 0


def test_presolve_fixes_forced_zones_and_detects_dead_ends():
    problem = make_problem(voters=(400, 500, 600), capacities=(1000, 1200))
    sub = Subproblem((0, 1, 2), ((0,), (0, 1), (0, 1)), {})
    small, fixed = presolve(problem, sub)
    assert fixed[0] == 0 and small.base_load[0] >= 400
    assert presolve(problem, Subproblem((0, 1), ((0,), (0,)), {0: 500})) is None


def test_too_many_qubits_is_an_error():
    problem = make_instance(10, 5, seed=7)
    with pytest.raises(ValueError, match="qubits"):
        run_experiment(problem, whole_problem(problem), FAST)
