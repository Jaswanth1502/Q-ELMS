"""Creating runs, turning database rows into a problem, and storing outcomes."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import Conflict, NotFound, Unprocessable
from app.models import (
    DemandZone,
    EvmAllocation,
    OptimisationRun,
    PollingStation,
    QuantumExperiment,
    Result,
    Scenario,
    ScenarioDataset,
    SecurityAllocation,
    SolverConfiguration,
    StaffAllocation,
    User,
    VoterAssignment,
)
from app.models.enums import FINISHED_STATUSES, ResultScope, RiskLevel, RunStatus, SolverType
from app.repositories import geography
from app.services import audit, resources
from optimisation import qubo as qubo_module
from optimisation.problem import (
    PAISE,
    RESOURCES,
    Parameters,
    Problem,
    Resource,
    Site,
    Solution,
    Zone,
    evaluate,
)
from optimisation.quantum import Experiment, QuantumConfig, grow_subproblem, presolve, whole_problem

_IGNORED = {"id", "scenario_id", "created_at", "updated_at"}
_MODEL_FIELDS = (
    "min_stations", "max_stations", "require_accessible", "cost_per_voter_km", "imbalance_cost_per_voter",
    "target_utilisation", "weight_distance", "weight_station", "weight_staff", "weight_evm",
    "weight_security", "weight_imbalance",
)  # fmt: skip


def configuration_snapshot(config: SolverConfiguration) -> dict:
    return {c.name: getattr(config, c.name) for c in config.__table__.columns if c.name not in _IGNORED}


def active_dataset(db: Session, scenario_id: int) -> ScenarioDataset | None:
    return db.scalar(
        select(ScenarioDataset).where(ScenarioDataset.scenario_id == scenario_id, ScenarioDataset.is_active)
    )


def get_configuration(db: Session, scenario_id: int, configuration_id: int) -> SolverConfiguration:
    config = db.get(SolverConfiguration, configuration_id)
    if config is None or config.scenario_id != scenario_id:
        raise NotFound("Configuration not found in this scenario.")
    return config


def build_problem(db: Session, dataset_id: int, config: dict, supply: dict) -> Problem:
    """Zone and site ids in the problem are database ids, so results map straight back to rows."""
    zones = [z for z, _, _ in geography.zones_with_coordinates(db, dataset_id)]
    sites = [c for c, _, _ in geography.candidates_with_coordinates(db, dataset_id)]
    distance = geography.distance_matrix(db, dataset_id)
    try:
        return Problem(
            zones=tuple(Zone(z.id, z.voters, z.code) for z in zones),
            sites=tuple(
                Site(
                    c.id,
                    c.capacity,
                    c.operating_cost,
                    c.risk_level == RiskLevel.HIGH,
                    c.is_accessible,
                    c.code,
                )
                for c in sites
            ),
            distance_m=tuple(tuple(distance[z.id, c.id] for c in sites) for z in zones),
            resources={
                r: Resource(**{k: v for k, v in supply[r].items() if k != "total"}) for r in RESOURCES
            },
            params=Parameters(
                max_distance_m=round(config["max_distance_km"] * 1000),
                **{name: config[name] for name in _MODEL_FIELDS},
            ),
        )
    except ValueError as exc:
        raise Unprocessable(str(exc)) from exc


def quantum_config(config: dict) -> QuantumConfig:
    return QuantumConfig(
        layers=config["qaoa_layers"],
        shots=config["shots"],
        iterations=config["optimiser_iterations"],
        cvar_alpha=config["cvar_alpha"],
        max_qubits=config["max_qubits"],
        candidates_per_zone=config["candidates_per_zone"],
        refinement_rounds=config["refinement_rounds"],
        seed=config["random_seed"],
    )


def choose_subproblem(problem: Problem, config: QuantumConfig, focus_zone_id: int | None):
    """The whole instance if it fits the qubit limit, otherwise the area around one zone."""
    # Each zone and pair needs a variable, so big instances are ruled out without encoding them.
    whole = whole_problem(problem)
    fewest = len(problem.sites) + sum(len(options) for options in whole.options)
    if all(whole.options) and fewest <= config.max_qubits:
        if qubo_module.build_qubo(problem, whole, config.max_qubits).size <= config.max_qubits:
            return whole, ResultScope.FULL
    positions = {z.id: i for i, z in enumerate(problem.zones)}
    if focus_zone_id is None:
        start = max(range(len(problem.zones)), key=lambda i: problem.zones[i].voters)
    elif focus_zone_id in positions:
        start = positions[focus_zone_id]
    else:
        raise Unprocessable("The selected zone is not part of the active dataset.")

    def separation(i: int) -> int:
        pairs = zip(problem.distance_m[start], problem.distance_m[i], strict=True)
        return max(abs(a - b) for a, b in pairs)

    order = sorted(range(len(problem.zones)), key=lambda i: (i != start, separation(i), i))
    sub = grow_subproblem(problem, order, {}, config)
    if sub is None:
        raise Unprocessable("No zone near the selected one can be assigned under this configuration.")
    return sub, ResultScope.SUBPROBLEM


def preview_quantum(
    db: Session, scenario: Scenario, configuration_id: int, focus_zone_id: int | None
) -> dict:
    """Size of the QUBO a quantum run would execute, without running a circuit."""
    dataset = active_dataset(db, scenario.id)
    if dataset is None:
        raise Conflict("Create a dataset first.")
    config = configuration_snapshot(get_configuration(db, scenario.id, configuration_id))
    problem = build_problem(db, dataset.id, config, resources.summary(db, scenario.id))
    settings = quantum_config(config)
    sub, scope = choose_subproblem(problem, settings, focus_zone_id)
    reduced = presolve(problem, sub)
    small = reduced[0] if reduced else sub
    result = {
        "scope": scope,
        "zone_ids": [problem.zones[i].id for i in sub.zones],
        "site_ids": [problem.sites[j].id for j in sub.sites],
        "total_zones": len(problem.zones),
        "max_qubits": settings.max_qubits,
        "num_variables": 0,
        "num_interactions": 0,
        "capacity_encoding": "none",
        "penalty": 0.0,
    }
    if small.zones:
        qubo = qubo_module.build_qubo(problem, small, settings.max_qubits)
        result |= {
            "num_variables": qubo.size,
            "num_interactions": len(qubo.total().quadratic),
            "capacity_encoding": qubo.capacity_mode,
            "penalty": round(qubo.penalty, 2),
        }
    return result


def create_run(
    db: Session,
    scenario: Scenario,
    user: User,
    solver_type: SolverType,
    configuration_id: int,
    focus_zone_id: int | None = None,
) -> OptimisationRun:
    dataset = active_dataset(db, scenario.id)
    if dataset is None:
        raise Conflict("Create a dataset before starting a run.")
    config = get_configuration(db, scenario.id, configuration_id)
    snapshot, supply = configuration_snapshot(config), resources.summary(db, scenario.id)
    problem = build_problem(db, dataset.id, snapshot, supply)
    if focus_zone_id is not None:
        zone = db.get(DemandZone, focus_zone_id)
        if solver_type != SolverType.QUANTUM or zone is None or zone.dataset_id != dataset.id:
            raise Unprocessable("A focus zone must belong to the active dataset of a quantum run.")
        snapshot["focus_zone_id"] = focus_zone_id
    run = OptimisationRun(
        scenario_id=scenario.id,
        dataset_id=dataset.id,
        configuration_id=config.id,
        solver_type=solver_type,
        config_snapshot=snapshot,
        resource_snapshot=supply,
        instance_checksum=problem.checksum,
        created_by_id=user.id,
    )
    db.add(run)
    db.flush()
    audit.record(db, user.id, "run.create", "run", run.id, solver=solver_type.value, scenario=scenario.name)
    return run


def request_cancel(db: Session, run: OptimisationRun, user: User) -> None:
    db.refresh(run, with_for_update={"of": OptimisationRun})
    if run.status in FINISHED_STATUSES:
        raise Conflict("This run has already finished.")
    run.cancel_requested = True
    if run.status == RunStatus.QUEUED:
        run.status, run.stage = RunStatus.CANCELLED, "Cancelled"
    audit.record(db, user.id, "run.cancel", "run", run.id)


# Outcomes --------------------------------------------------------------------------------


def store_experiments(db: Session, run: OptimisationRun, experiments: list[Experiment]) -> None:
    for sequence, record in enumerate(experiments, start=1):
        db.add(QuantumExperiment(run_id=run.id, sequence=sequence, **vars(record)))


def store_result(
    db: Session,
    run: OptimisationRun,
    problem: Problem,
    solution: Solution | None,
    *,
    scope: ResultScope,
    solver_status: str,
    seconds: float,
    violations: list,
    details: dict,
    best_bound: float | None = None,
    gap: float | None = None,
) -> Result:
    """Store a result. The station plan is saved only when it passed validation."""
    feasible = solution is not None and not violations
    result = Result(
        run_id=run.id,
        dataset_id=run.dataset_id,
        scope=scope,
        solver_status=solver_status,
        is_feasible=feasible,
        solve_seconds=round(seconds, 3),
        violations=[v.as_dict() for v in violations],
        details=details,
        best_bound=None if best_bound is None else best_bound / PAISE,
        relative_gap=gap,
    )
    db.add(result)
    db.flush()
    if not feasible:
        return result

    costs = evaluate(problem, solution).rupees()
    result.objective_total = costs.pop("total")
    for name, value in costs.items():
        setattr(result, f"{name}_cost", value)
    served = [(i, j) for i, j in enumerate(solution.assignment) if j is not None]
    result.stations_opened = len(solution.open_sites)
    result.voters_assigned = sum(problem.zones[i].voters for i, _ in served)
    result.mean_distance_km = (
        sum(problem.zones[i].voters * problem.distance_m[i][j] for i, j in served)
        / result.voters_assigned
        / 1000
    )
    result.max_distance_km = max(problem.distance_m[i][j] for i, j in served) / 1000

    stations = {}
    for j, load in sorted(solution.loads(problem).items()):
        site = problem.sites[j]
        stations[j] = PollingStation(
            result_id=result.id,
            dataset_id=run.dataset_id,
            candidate_location_id=site.id,
            assigned_voters=load,
            utilisation=load / site.capacity,
        )
        for name, model in (
            ("staff", StaffAllocation),
            ("evm", EvmAllocation),
            ("security", SecurityAllocation),
        ):
            allocation = model(
                quantity=solution.units(name)[j], required_minimum=problem.required_units(name, j, load)
            )
            setattr(stations[j], name, allocation)
        db.add(stations[j])
    db.flush()
    db.add_all(
        VoterAssignment(
            result_id=result.id,
            dataset_id=run.dataset_id,
            polling_station_id=stations[j].id,
            demand_zone_id=problem.zones[i].id,
            voters=problem.zones[i].voters,
            distance_m=problem.distance_m[i][j],
        )
        for i, j in served
    )
    db.flush()
    return result
