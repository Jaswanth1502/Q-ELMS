"""QAOA on the Qiskit Aer statevector simulator."""

import time
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
from qiskit import QuantumCircuit, transpile
from qiskit.circuit import ParameterVector
from qiskit_aer import AerSimulator
from scipy.optimize import minimize

from optimisation.ising import Ising

BACKEND_NAME = "Qiskit Aer statevector simulator (noiseless)"
# Basis used to report depth and gate counts, typical of superconducting devices.
HARDWARE_BASIS = ["rz", "sx", "x", "cx"]


class Cancelled(Exception):
    """Raised between circuit executions when the user cancels a run."""


@dataclass(frozen=True)
class QaoaConfig:
    layers: int = 2
    shots: int = 2048
    iterations: int = 60
    cvar_alpha: float = 0.25
    seed: int = 42


@dataclass
class QaoaResult:
    counts: dict[int, int]  # basis state (qubit a = bit a) -> shots
    depth: int
    two_qubit_gates: int
    evaluations: int
    gammas: list[float]
    betas: list[float]
    convergence: list[float] = field(default_factory=list)
    seconds: float = 0.0


def build_circuit(ising: Ising, layers: int) -> tuple[QuantumCircuit, ParameterVector]:
    """Uniform superposition, then alternating cost (RZ, RZZ) and mixer (RX) layers.

    Parameters are ordered gamma_1..gamma_p, beta_1..beta_p. Couplings are divided by the largest
    one, so angles have the same meaning for every instance.
    """
    theta = ParameterVector("theta", 2 * layers)
    circuit = QuantumCircuit(ising.size)
    circuit.h(range(ising.size))
    for p in range(layers):
        gamma, beta = theta[p], theta[layers + p]
        for a, v in ising.h.items():
            circuit.rz(2 * gamma * v / ising.scale, a)
        for (a, c), v in ising.j.items():
            circuit.rzz(2 * gamma * v / ising.scale, a, c)
        circuit.rx(2 * beta, range(ising.size))
    return circuit, theta


def cvar(energies: np.ndarray, weights: np.ndarray, alpha: float) -> float:
    """Mean energy of the best alpha fraction of the shots."""
    order = np.argsort(energies)
    energies, weights = energies[order], weights[order].astype(float)
    budget = alpha * weights.sum()
    used = np.minimum(weights, np.maximum(0, budget - (np.cumsum(weights) - weights)))
    return float((energies * used).sum() / budget)


def run_qaoa(
    ising: Ising,
    energy_of: Callable[[np.ndarray], np.ndarray],
    config: QaoaConfig,
    should_stop: Callable[[], bool] = lambda: False,
) -> QaoaResult:
    """Tune the angles with COBYLA on sampled energies, then sample the tuned circuit once more."""
    started = time.perf_counter()
    circuit, theta = build_circuit(ising, config.layers)
    reference = transpile(
        circuit, basis_gates=HARDWARE_BASIS, optimization_level=1, seed_transpiler=config.seed
    )
    measured = circuit.copy()
    measured.measure_all()
    backend = AerSimulator(method="statevector")
    measured = transpile(measured, backend, optimization_level=0)
    evaluations = 0

    def sample(values: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        nonlocal evaluations
        if should_stop():
            raise Cancelled
        evaluations += 1
        job = backend.run(
            measured.assign_parameters(dict(zip(theta, values, strict=True))),
            shots=config.shots,
            seed_simulator=config.seed + evaluations,
        )
        counts = job.result().get_counts().int_outcomes()
        return np.fromiter(counts, dtype=np.int64), np.fromiter(counts.values(), dtype=np.int64)

    convergence: list[float] = []

    def loss(values: np.ndarray) -> float:
        states, shots = sample(values)
        value = cvar(energy_of(states), shots, config.cvar_alpha)
        convergence.append(value)
        return value / ising.scale

    # A linear ramp from mixer to cost, the discretised annealing schedule.
    ramp = (np.arange(config.layers) + 0.5) / config.layers
    start = np.concatenate([0.7 * ramp, 0.7 * (1 - ramp)])
    best = start
    if config.iterations > 0:
        best = minimize(loss, start, method="COBYLA", options={"maxiter": config.iterations, "rhobeg": 0.3}).x
    states, shots = sample(best)
    return QaoaResult(
        counts={int(s): int(c) for s, c in zip(states, shots, strict=True)},
        depth=reference.depth(),
        two_qubit_gates=reference.count_ops().get("cx", 0),
        evaluations=evaluations,
        gammas=[float(v) for v in best[: config.layers]],
        betas=[float(v) for v in best[config.layers :]],
        convergence=convergence,
        seconds=time.perf_counter() - started,
    )
