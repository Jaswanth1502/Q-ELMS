"""One QAOA experiment on one subproblem, with honest reference values."""

import itertools
import math
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace

import numpy as np

from optimisation.decoder import Candidate, decode
from optimisation.ising import to_ising
from optimisation.problem import PAISE, Problem
from optimisation.qaoa import BACKEND_NAME, Cancelled, QaoaConfig, run_qaoa
from optimisation.qubo import Qubo, build_qubo
from optimisation.subproblem import Subproblem, exhaustive_optimum, is_locally_feasible, local_cost


@dataclass(frozen=True)
class QuantumConfig:
    layers: int = 2
    shots: int = 2048
    iterations: int = 60
    cvar_alpha: float = 0.25
    max_qubits: int = 14
    candidates_per_zone: int = 3
    refinement_rounds: int = 2
    seed: int = 42
    # "uniform" replaces QAOA samples with random bitstrings. Benchmarks use it as a control.
    sampler: str = "qaoa"


@dataclass
class Experiment:
    phase: str
    num_variables: int = 0
    num_interactions: int = 0
    circuit_depth: int = 0
    two_qubit_gates: int = 0
    qaoa_layers: int = 0
    shots: int = 0
    circuit_evaluations: int = 0
    best_energy: float = 0.0
    expected_energy: float = 0.0
    ground_state_energy: float | None = None
    feasible_candidates: int = 0
    distinct_samples: int = 0
    feasible_shot_fraction: float = 0.0
    random_feasible_fraction: float = 0.0
    duration_seconds: float = 0.0
    seed: int = 0
    outcome: str = ""
    backend_name: str = BACKEND_NAME
    is_hardware: bool = False
    details: dict = field(default_factory=dict)


def random_feasible_fraction(problem: Problem, sub: Subproblem, qubo: Qubo) -> float:
    """Exact probability that a uniformly random bitstring decodes to a feasible candidate."""
    total = 0
    slack_bits = qubo.size - len(qubo.x) - len(qubo.y)
    unrestricted = replace(sub, station_range=None)
    for picks in itertools.product(*sub.options):
        choice = dict(zip(sub.zones, picks, strict=True))
        if not is_locally_feasible(problem, unrestricted, choice, set()):
            continue
        used = len(set(picks) & set(qubo.x))
        free = len(qubo.x) - used
        low, high = sub.station_range or (0, len(qubo.x))
        total += sum(math.comb(free, k) for k in range(free + 1) if low <= used + k <= high)
    return total * 2**slack_bits / 2**qubo.size


def presolve(problem: Problem, sub: Subproblem) -> tuple[Subproblem, dict[int, int]] | None:
    """Fix zones that have one possible site. Returns None when some zone has no site left."""
    fixed: dict[int, int] = {}
    if sub.station_range:
        return sub, fixed
    options, loads = dict(zip(sub.zones, sub.options, strict=True)), dict(sub.base_load)
    while True:
        for i in options:
            options[i] = tuple(
                j for j in options[i]
                if loads.get(j, 0) + problem.zones[i].voters <= problem.sites[j].capacity
            )  # fmt: skip
            if not options[i]:
                return None
        single = next((i for i, sites in options.items() if len(sites) == 1), None)
        if single is None:
            return Subproblem(tuple(options), tuple(options.values()), loads), fixed
        site = options.pop(single)[0]
        fixed[single] = site
        loads[site] = loads.get(site, 0) + problem.zones[single].voters


def run_experiment(
    problem: Problem,
    sub: Subproblem,
    config: QuantumConfig,
    phase: str = "single",
    should_stop: Callable[[], bool] = lambda: False,
) -> tuple[Candidate | None, Experiment]:
    """Encode, run QAOA, decode. The candidate covers every zone of `sub`, or is None."""
    started = time.perf_counter()
    record = Experiment(phase=phase, seed=config.seed)
    record.details = {
        "zones": [problem.zones[i].id for i in sub.zones],
        "sites": [problem.sites[j].id for j in sub.sites],
        "sampler": config.sampler,
    }
    reduced = presolve(problem, sub)
    if reduced is None:
        record.outcome = "no feasible assignment"
        record.duration_seconds = time.perf_counter() - started
        return None, record
    small, fixed = reduced
    record.details["zones_fixed_by_presolve"] = [problem.zones[i].id for i in fixed]

    def complete(candidate: Candidate) -> Candidate:
        # Costs are recomputed on the subproblem as given, including zones fixed by presolve.
        choice = {**candidate.choice, **fixed}
        opened = candidate.opened | {j for j in fixed.values() if j not in sub.base_load}
        return Candidate(choice, frozenset(opened), local_cost(problem, sub, choice, set(opened)))

    if not small.zones:
        record.outcome = "solved by presolve"
        record.duration_seconds = time.perf_counter() - started
        return complete(Candidate({}, frozenset(), 0)), record

    qubo = build_qubo(problem, small, config.max_qubits)
    if qubo.size > config.max_qubits:
        raise ValueError(f"The subproblem needs {qubo.size} qubits, limit {config.max_qubits}")
    total = qubo.total()
    ising = to_ising(total, qubo.size)
    # Energies of all states are tabulated. The optimiser only reads entries it has measured; the
    # full table is used for the reference values below.
    energies = total.energies(qubo.size)

    if config.sampler == "uniform":
        rng = np.random.default_rng(config.seed)
        states, shots = np.unique(rng.integers(0, 1 << qubo.size, config.shots), return_counts=True)
        counts = {int(s): int(c) for s, c in zip(states, shots, strict=True)}
        record.backend_name = "Uniform random sampler (control)"
    else:
        result = run_qaoa(
            ising,
            lambda s: energies[s],
            QaoaConfig(config.layers, config.shots, config.iterations, config.cvar_alpha, config.seed),
            should_stop,
        )
        counts = result.counts
        record.circuit_depth = result.depth
        record.two_qubit_gates = result.two_qubit_gates
        record.qaoa_layers = config.layers
        record.circuit_evaluations = result.evaluations
        record.details |= {
            "gammas": result.gammas,
            "betas": result.betas,
            "convergence": [round(v, 2) for v in result.convergence],
        }

    decoded = {bits: decode(problem, small, qubo, bits) for bits in counts}
    candidates = {bits: c for bits, c in decoded.items() if c is not None}
    measured = np.fromiter(counts, dtype=np.int64)
    record.num_variables = qubo.size
    record.num_interactions = len(total.quadratic)
    record.shots = sum(counts.values())
    record.best_energy = float(energies[measured].min())
    record.expected_energy = float(sum(energies[b] * c for b, c in counts.items()) / record.shots)
    record.ground_state_energy = float(energies.min())
    record.distinct_samples = len(counts)
    record.feasible_candidates = len(candidates)
    record.feasible_shot_fraction = sum(counts[b] for b in candidates) / record.shots
    record.random_feasible_fraction = random_feasible_fraction(problem, small, qubo)

    best = min(candidates.values(), key=lambda c: c.cost, default=None)
    best = complete(best) if best else None
    reference = exhaustive_optimum(problem, sub)
    top = sorted(counts, key=lambda b: (-counts[b], energies[b]))[:12]
    record.details |= {
        "variables": qubo.names,
        "penalty": round(qubo.penalty, 2),
        "capacity_encoding": qubo.capacity_mode,
        "linear": {qubo.names[a]: round(v, 2) for a, v in total.linear.items()},
        "quadratic": [[qubo.names[a], qubo.names[c], round(v, 2)] for (a, c), v in total.quadratic.items()],
        "ising_offset": round(ising.offset, 2),
        "ising_scale": round(ising.scale, 2),
        "top_samples": [
            {
                "bits": format(b, f"0{qubo.size}b")[::-1],
                "shots": counts[b],
                "energy": round(float(energies[b]), 2),
                "feasible": b in candidates,
            }
            for b in top
        ],
        "best_candidate_cost": best.cost / PAISE if best else None,
        "exhaustive_optimum_cost": reference / PAISE if reference is not None else None,
    }
    if best is None:
        record.outcome = "no feasible sample"
    elif reference is not None and best.cost <= reference:
        record.outcome = "subproblem optimum found"
    else:
        record.outcome = "feasible candidate found"
    record.duration_seconds = time.perf_counter() - started
    return best, record


def zone_options(problem: Problem, i: int, loads: dict[int, int], limit: int) -> tuple[int, ...]:
    """The most promising sites for a zone, given the current load of the open sites."""
    voters = problem.zones[i].voters

    def score(j: int) -> float:
        opening = (
            0 if j in loads else problem.station_cost(j, problem.target_load[j]) / problem.target_load[j]
        )
        return problem.pair_cost[i][j] + opening * voters

    fits = [j for j in problem.reachable[i] if loads.get(j, 0) + voters <= problem.sites[j].capacity]
    return tuple(sorted(fits, key=score)[:limit])


def grow_subproblem(
    problem: Problem, ordered_zones: Iterable[int], loads: dict[int, int], config: QuantumConfig
) -> Subproblem | None:
    """Add zones in the given order while the encoded subproblem fits the qubit limit."""
    chosen: list[int] = []
    options: list[tuple[int, ...]] = []
    accepted = None
    for i in ordered_zones:
        sites = zone_options(problem, i, loads, config.candidates_per_zone)
        if not sites:
            continue
        trial = Subproblem((*chosen, i), (*options, sites), dict(loads))
        reduced = presolve(problem, trial)
        if reduced is None:
            continue
        if reduced[0].zones and build_qubo(problem, reduced[0], config.max_qubits).size > config.max_qubits:
            break
        accepted = trial
        chosen.append(i)
        options.append(sites)
        if len(chosen) >= 8:
            break
    return accepted


def whole_problem(problem: Problem) -> Subproblem:
    return Subproblem(
        tuple(range(len(problem.zones))), problem.reachable, {},
        station_range=(problem.params.min_stations, problem.max_stations),
    )  # fmt: skip


def with_seed(config: QuantumConfig, sequence: int) -> QuantumConfig:
    return replace(config, seed=config.seed + 1000 * sequence)


__all__ = ["Cancelled", "Experiment", "QuantumConfig", "grow_subproblem", "run_experiment", "whole_problem"]
