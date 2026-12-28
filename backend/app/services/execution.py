"""Runs one solver job and stores what it produced."""

import threading
import time
from collections.abc import Callable
from dataclasses import replace

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import OptimisationRun
from app.models.enums import ResultScope, RunStatus, SolverType
from app.services import runs
from optimisation import classical, hybrid
from optimisation.problem import Problem, with_minimal_resources
from optimisation.quantum import Cancelled, run_experiment
from optimisation.validator import necessary_conditions, validate

Report = Callable[[int, str], None]


def execute(
    db: Session, run: OptimisationRun, report: Report, cancelled: threading.Event
) -> tuple[RunStatus, str]:
    """Solve and store. Returns the final status and a message; the caller commits."""
    report(2, "Loading dataset")
    problem = runs.build_problem(db, run.dataset_id, run.config_snapshot, run.resource_snapshot)
    if problem.checksum != run.instance_checksum:
        raise AppError("The stored data no longer matches the instance this run was created for.")
    solver = {
        SolverType.CLASSICAL: _classical,
        SolverType.QUANTUM: _quantum,
        SolverType.HYBRID: _hybrid,
    }[run.solver_type]
    return solver(db, run, problem, report, cancelled)


def _classical(db, run, problem: Problem, report: Report, cancelled) -> tuple[RunStatus, str]:
    config = run.config_snapshot
    limit = config["time_limit_seconds"]
    report(5, "Searching with CP-SAT")

    def progress(entry: dict) -> None:
        percent = 5 + round(90 * min(1, entry["seconds"] / limit))
        report(percent, f"Best plan so far: {entry['objective']:,.0f} rupees")

    outcome = classical.solve(
        problem,
        classical.ClassicalConfig(limit, config["relative_gap"], config["random_seed"]),
        on_solution=progress,
        cancelled=cancelled,
    )
    if outcome.status == "cancelled":
        return RunStatus.CANCELLED, "Cancelled by a user"
    runs.store_result(
        db, run, problem, outcome.solution,
        scope=ResultScope.FULL, solver_status=outcome.status, seconds=outcome.seconds,
        violations=outcome.violations, best_bound=outcome.best_bound, gap=outcome.gap,
        details={"history": outcome.history, "reasons": outcome.reasons, "statistics": outcome.statistics},
    )  # fmt: skip
    if outcome.solution is not None and not outcome.violations:
        text = (
            "Optimal plan found"
            if outcome.status == "optimal"
            else "Feasible plan found; optimality not proven"
        )
        return RunStatus.COMPLETED, text
    if outcome.status == "unknown":
        return RunStatus.FAILED, " ".join(outcome.reasons)
    return RunStatus.INFEASIBLE, "; ".join(outcome.reasons[:3])


def _quantum(db, run, problem: Problem, report: Report, cancelled) -> tuple[RunStatus, str]:
    started = time.perf_counter()
    impossible = necessary_conditions(problem)
    if impossible:
        runs.store_result(
            db, run, problem, None, scope=ResultScope.FULL, solver_status="infeasible",
            seconds=time.perf_counter() - started, violations=impossible, details={},
        )  # fmt: skip
        return RunStatus.INFEASIBLE, "; ".join(v.message for v in impossible[:3])

    config = runs.quantum_config(run.config_snapshot)
    report(10, "Building the QUBO")
    sub, scope = runs.choose_subproblem(problem, config, run.config_snapshot.get("focus_zone_id"))
    report(20, "Running QAOA on the simulator")
    try:
        candidate, record = run_experiment(problem, sub, config, "single", cancelled.is_set)
    except Cancelled:
        return RunStatus.CANCELLED, "Cancelled by a user"
    report(90, "Validating the decoded candidate")
    runs.store_experiments(db, run, [record])

    details = {
        "zone_ids": [problem.zones[i].id for i in sub.zones],
        "total_zones": len(problem.zones),
        "outcome": record.outcome,
        "reference_cost": record.details.get("exhaustive_optimum_cost"),
    }
    solution, violations = None, []
    if candidate is not None:
        assignment = [candidate.choice.get(i) for i in range(len(problem.zones))]
        solution = with_minimal_resources(problem, assignment, also_open=candidate.opened)
        if scope == ResultScope.FULL:
            violations = validate(problem, solution)
        else:
            # The same validator, applied to the instance that contains only the encoded zones.
            zones = list(sub.zones)
            part = replace(
                problem,
                zones=tuple(problem.zones[i] for i in zones),
                distance_m=tuple(problem.distance_m[i] for i in zones),
                params=replace(problem.params, min_stations=1),
            )
            chosen = [candidate.choice[i] for i in zones]
            violations = validate(part, with_minimal_resources(part, chosen, also_open=candidate.opened))
    runs.store_result(
        db, run, problem, solution, scope=scope, solver_status=record.outcome,
        seconds=time.perf_counter() - started, violations=violations, details=details,
    )  # fmt: skip
    if solution is None:
        return RunStatus.INFEASIBLE, "No measured bitstring satisfied the constraints"
    if violations:
        return RunStatus.INFEASIBLE, "; ".join(v.message for v in violations[:3])
    if scope == ResultScope.FULL:
        return RunStatus.COMPLETED, "Feasible plan for the whole district"
    return RunStatus.COMPLETED, f"Feasible candidate for {len(sub.zones)} of {len(problem.zones)} zones"


def _hybrid(db, run, problem: Problem, report: Report, cancelled) -> tuple[RunStatus, str]:
    report(5, "Decomposing the district")
    outcome = hybrid.solve(
        problem,
        runs.quantum_config(run.config_snapshot),
        on_experiment=lambda _, percent, stage: report(percent, stage),
        should_stop=cancelled.is_set,
    )
    if outcome.status == "cancelled":
        return RunStatus.CANCELLED, "Cancelled by a user"
    report(97, "Storing the validated plan")
    runs.store_experiments(db, run, outcome.experiments)
    runs.store_result(
        db, run, problem, outcome.solution, scope=ResultScope.FULL, solver_status=outcome.status,
        seconds=outcome.seconds, violations=outcome.violations,
        details={**outcome.details, "reasons": outcome.reasons},
    )  # fmt: skip
    if outcome.status == "feasible":
        return RunStatus.COMPLETED, (
            f"Feasible plan from {len(outcome.experiments)} subproblems"
            + (", with classical repair" if outcome.repair.used else "")
        )
    return RunStatus.INFEASIBLE, "; ".join(outcome.reasons[:3])
