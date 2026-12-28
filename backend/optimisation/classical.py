"""The complete district model solved with OR-Tools CP-SAT."""

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from ortools.sat.python import cp_model

from optimisation.problem import PAISE, RESOURCES, Problem, Solution, evaluate, with_minimal_resources
from optimisation.validator import Violation, necessary_conditions, validate

GROUPS = {
    "C3": "Station capacity",
    "C5": "Number of stations",
    "staff": "Staff supply and per-station limits",
    "evm": "EVM supply and per-station limits",
    "security": "Security supply and per-station limits",
}


@dataclass(frozen=True)
class ClassicalConfig:
    time_limit_seconds: float = 30.0
    relative_gap: float = 0.0
    random_seed: int = 42
    # One worker is fully deterministic. Several workers reach the same optimum, but may return
    # a different solution among equally good ones.
    workers: int = 4


@dataclass
class ClassicalResult:
    status: str  # optimal, feasible, infeasible, unknown or cancelled
    solution: Solution | None
    objective: int | None = None  # paise
    best_bound: float | None = None  # paise
    gap: float | None = None
    violations: list[Violation] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    seconds: float = 0.0
    history: list[dict] = field(default_factory=list)
    statistics: dict = field(default_factory=dict)


@dataclass
class _Variables:
    x: list
    y: dict
    units: dict[str, list]


def build_model(problem: Problem, diagnose: bool = False) -> tuple[cp_model.CpModel, _Variables, dict]:
    """Build the model. With `diagnose`, each constraint group can be switched off by an assumption."""
    model = cp_model.CpModel()
    sites, zones, p = range(len(problem.sites)), range(len(problem.zones)), problem.params
    switches = {g: model.new_bool_var(f"use_{g}") for g in GROUPS} if diagnose else {}

    def add(group: str | None, constraint) -> None:
        added = model.add(constraint)
        if group in switches:
            added.only_enforce_if(switches[group])

    x = [model.new_bool_var(f"x_{j}") for j in sites]
    # Pairs that break C4, C10 or single-zone capacity get no variable at all.
    y = {(i, j): model.new_bool_var(f"y_{i}_{j}") for i in zones for j in problem.reachable[i]}

    for i in zones:
        model.add_exactly_one(y[i, j] for j in problem.reachable[i])  # C1
    for (_, j), var in y.items():
        model.add_implication(var, x[j])  # C2

    units: dict[str, list] = {r: [] for r in RESOURCES}
    cost = [problem.pair_cost[i][j] * var for (i, j), var in y.items()]
    for j in sites:
        load = sum(problem.zones[i].voters * y[i, j] for i in zones if (i, j) in y)
        add("C3", load <= problem.sites[j].capacity * x[j])
        if p.require_accessible and not problem.sites[j].accessible:
            model.add(x[j] == 0)  # C10
        for r in RESOURCES:
            res = problem.resources[r]
            var = model.new_int_var(0, max(res.max_per_station, 0), f"{r}_{j}")
            units[r].append(var)
            add(r, var >= problem.minimum_units(r, j) * x[j])  # C6
            add(r, var * res.voters_per_unit >= load)  # C6
            add(r, var <= res.max_per_station * x[j])  # C7
            cost.append(problem.unit_cost[r] * var)
        target = problem.target_load[j]
        deviation = model.new_int_var(0, max(target, problem.total_voters), f"dev_{j}")
        # Zero for a closed site, because then both the load and the target term vanish.
        model.add(deviation >= load - target * x[j])
        model.add(deviation >= target * x[j] - load)
        cost += [problem.imbalance_cost * deviation, problem.open_cost[j] * x[j]]

    add("C5", sum(x) >= p.min_stations)
    add("C5", sum(x) <= problem.max_stations)
    for r in RESOURCES:
        add(r, sum(units[r]) <= problem.resources[r].available)  # C8
    if diagnose:
        model.add_assumptions(list(switches.values()))
    else:
        model.minimize(sum(cost))
    return model, _Variables(x, y, units), switches


class _Progress(cp_model.CpSolverSolutionCallback):
    def __init__(self, report):
        super().__init__()
        self.report, self.history = report, []

    def on_solution_callback(self):
        entry = {
            "seconds": round(self.wall_time, 3),
            "objective": self.objective_value / PAISE,
            "bound": self.best_objective_bound / PAISE,
        }
        self.history.append(entry)
        if self.report:
            self.report(entry)


def explain_infeasibility(problem: Problem, time_limit: float = 10.0) -> list[str]:
    """A set of constraint groups that cannot hold together (sufficient, not always minimal)."""
    model, _, switches = build_model(problem, diagnose=True)
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit
    solver.parameters.num_workers = 1
    if solver.solve(model) != cp_model.INFEASIBLE:
        return ["The conflict could not be isolated within the diagnosis time limit"]
    core = set(solver.sufficient_assumptions_for_infeasibility())
    names = [GROUPS[g] for g, var in switches.items() if var.index in core]
    if not names:
        return ["Assignment within the travel distance limit is impossible"]
    return [f"These limits conflict with each other or with the travel distance: {'; '.join(names)}"]


def solve(
    problem: Problem,
    config: ClassicalConfig = ClassicalConfig(),
    on_solution: Callable[[dict], None] | None = None,
    cancelled: threading.Event | None = None,
) -> ClassicalResult:
    started = time.perf_counter()
    impossible = necessary_conditions(problem)
    if impossible:
        return ClassicalResult(
            "infeasible",
            None,
            violations=impossible,
            reasons=[v.message for v in impossible],
            seconds=time.perf_counter() - started,
        )

    model, variables, _ = build_model(problem)
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = config.time_limit_seconds
    solver.parameters.relative_gap_limit = config.relative_gap
    solver.parameters.random_seed = config.random_seed
    solver.parameters.num_workers = config.workers
    callback = _Progress(on_solution)

    done = threading.Event()
    if cancelled is not None:

        def watch():
            while not done.wait(0.2):
                if cancelled.is_set():
                    solver.stop_search()
                    return

        threading.Thread(target=watch, daemon=True).start()
    try:
        status = solver.solve(model, callback)
    finally:
        done.set()

    result = ClassicalResult(
        "unknown",
        None,
        seconds=time.perf_counter() - started,
        history=callback.history,
        statistics={
            "boolean_variables": len(variables.x) + len(variables.y),
            "integer_variables": 4 * len(variables.x),
            "constraints": len(model.proto.constraints),
            "branches": solver.num_branches,
            "conflicts": solver.num_conflicts,
            "workers": config.workers,
        },
    )
    if cancelled is not None and cancelled.is_set():
        result.status = "cancelled"
        return result
    if status == cp_model.INFEASIBLE:
        result.status = "infeasible"
        result.reasons = explain_infeasibility(problem)
        result.seconds = time.perf_counter() - started
        return result
    if status == cp_model.MODEL_INVALID:
        raise RuntimeError(f"CP-SAT rejected the model: {model.validate()}")
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        result.reasons = ["No feasible solution was found within the time limit; one may still exist"]
        return result

    assignment = [
        next(j for j in problem.reachable[i] if solver.boolean_value(variables.y[i, j]))
        for i in range(len(problem.zones))
    ]
    # When the search stops early, CP-SAT may hold more units than the load needs. Fewer units are
    # never worse and never break a constraint, so the minimum is used.
    opened = [j for j, var in enumerate(variables.x) if solver.boolean_value(var)]
    solution = with_minimal_resources(problem, assignment, also_open=opened)
    result.solution = solution
    result.objective = evaluate(problem, solution).total
    result.best_bound = solver.best_objective_bound
    result.gap = max(0.0, (result.objective - result.best_bound) / max(1, abs(result.objective)))
    result.violations = validate(problem, solution)
    result.status = "optimal" if status == cp_model.OPTIMAL and config.relative_gap == 0 else "feasible"
    difference = solver.objective_value - result.objective
    if difference < -0.5 or (status == cp_model.OPTIMAL and config.relative_gap == 0 and difference > 0.5):
        raise RuntimeError("The solver objective and the independent evaluation disagree")
    return result
