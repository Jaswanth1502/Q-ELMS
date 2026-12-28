from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from app.api.deps import CurrentUser, Db, Planner, RunDep, ScenarioDep, WritableScenario, ensure_writable
from app.core.errors import Conflict, NotFound
from app.models import QuantumExperiment, SolverConfiguration
from app.models.enums import FINISHED_STATUSES, RunStatus, SolverType
from app.repositories import scenarios as listing
from app.schemas import (
    ConfigurationIn,
    ConfigurationOut,
    ExperimentDetail,
    ExperimentOut,
    Page,
    PreviewIn,
    ResultOut,
    RunIn,
    RunOut,
)
from app.services import audit, resources, runs
from app.services.results import comparison
from optimisation.validator import necessary_conditions

router = APIRouter(tags=["Optimisation"])
quantum = APIRouter(tags=["Quantum"])
results = APIRouter(tags=["Results"])


# Configurations --------------------------------------------------------------------------


def _ensure_unique(db, scenario_id: int, name: str, exclude: int = 0) -> None:
    same = select(SolverConfiguration.id).where(
        SolverConfiguration.scenario_id == scenario_id,
        SolverConfiguration.name == name,
        SolverConfiguration.id != exclude,
    )
    if db.scalar(same):
        raise Conflict("This scenario already has a configuration with that name.")


@router.get("/scenarios/{scenario_id}/configurations", response_model=list[ConfigurationOut])
def list_configurations(scenario: ScenarioDep, db: Db):
    query = select(SolverConfiguration).where(SolverConfiguration.scenario_id == scenario.id)
    return db.scalars(query.order_by(SolverConfiguration.id)).all()


@router.post("/scenarios/{scenario_id}/configurations", response_model=ConfigurationOut, status_code=201)
def create_configuration(body: ConfigurationIn, scenario: WritableScenario, db: Db, user: Planner):
    _ensure_unique(db, scenario.id, body.name)
    config = SolverConfiguration(scenario_id=scenario.id, **body.model_dump())
    db.add(config)
    db.flush()
    audit.record(db, user.id, "configuration.create", "configuration", config.id, name=config.name)
    db.commit()
    return config


@router.put("/scenarios/{scenario_id}/configurations/{configuration_id}", response_model=ConfigurationOut)
def update_configuration(
    configuration_id: int, body: ConfigurationIn, scenario: WritableScenario, db: Db, user: Planner
):
    config = runs.get_configuration(db, scenario.id, configuration_id)
    _ensure_unique(db, scenario.id, body.name, exclude=config.id)
    for name, value in body.model_dump().items():
        setattr(config, name, value)
    audit.record(db, user.id, "configuration.update", "configuration", config.id, name=config.name)
    db.commit()
    return config


@router.delete("/scenarios/{scenario_id}/configurations/{configuration_id}", status_code=204)
def delete_configuration(configuration_id: int, scenario: WritableScenario, db: Db, user: Planner):
    config = runs.get_configuration(db, scenario.id, configuration_id)
    count = select(func.count()).where(SolverConfiguration.scenario_id == scenario.id)
    if db.scalar(count) == 1:
        raise Conflict("A scenario needs at least one configuration.")
    audit.record(db, user.id, "configuration.delete", "configuration", config.id, name=config.name)
    db.delete(config)
    db.commit()


@router.post("/scenarios/{scenario_id}/precheck")
def precheck(body: PreviewIn, scenario: ScenarioDep, db: Db) -> dict:
    """Instance size and fast tests that can prove infeasibility. Passing them is not a guarantee."""
    dataset = runs.active_dataset(db, scenario.id)
    if dataset is None:
        raise Conflict("Create a dataset first.")
    config = runs.configuration_snapshot(runs.get_configuration(db, scenario.id, body.configuration_id))
    problem = runs.build_problem(db, dataset.id, config, resources.summary(db, scenario.id))
    pairs = sum(len(options) for options in problem.reachable)
    return {
        "zones": len(problem.zones),
        "sites": len(problem.sites),
        "permitted_pairs": pairs,
        "all_pairs": len(problem.zones) * len(problem.sites),
        "binary_variables": len(problem.sites) + pairs,
        "integer_variables": 3 * len(problem.sites),
        "voters": problem.total_voters,
        "capacity": sum(s.capacity for s in problem.sites),
        "instance_checksum": problem.checksum,
        "problems": [v.as_dict() for v in necessary_conditions(problem)],
    }


# Runs ------------------------------------------------------------------------------------


@router.post("/scenarios/{scenario_id}/runs", response_model=RunOut, status_code=202)
def start_run(body: RunIn, scenario: WritableScenario, db: Db, user: Planner):
    """Queue a run. A worker process picks it up; poll GET /runs/{id} for progress."""
    run = runs.create_run(db, scenario, user, body.solver_type, body.configuration_id, body.focus_zone_id)
    db.commit()
    db.refresh(run)
    return listing.run_out(run)


@router.get("/runs", response_model=Page[RunOut])
def list_runs(
    db: Db,
    _: CurrentUser,
    scenario_id: int | None = None,
    solver_type: SolverType | None = None,
    status: RunStatus | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    items, total = listing.list_runs(
        db, scenario_id=scenario_id, solver_type=solver_type, status=status, limit=limit, offset=offset
    )
    return {"items": items, "total": total}


@router.get("/runs/{run_id}", response_model=RunOut)
def get_run(run: RunDep):
    return listing.run_out(run)


@router.post("/runs/{run_id}/cancel", response_model=RunOut)
def cancel_run(run: RunDep, db: Db, user: Planner):
    runs.request_cancel(db, run, user)
    db.commit()
    return listing.run_out(run)


@router.delete("/runs/{run_id}", status_code=204)
def delete_run(run: RunDep, db: Db, user: Planner):
    ensure_writable(run.scenario)
    if run.status not in FINISHED_STATUSES:
        raise Conflict("Cancel this run before deleting it.")
    audit.record(db, user.id, "run.delete", "run", run.id, solver=run.solver_type.value)
    db.delete(run)
    db.commit()


# Quantum ---------------------------------------------------------------------------------


@quantum.post("/scenarios/{scenario_id}/quantum/preview")
def preview(body: PreviewIn, scenario: ScenarioDep, db: Db) -> dict:
    """The size of the QUBO a quantum run would execute."""
    return runs.preview_quantum(db, scenario, body.configuration_id, body.focus_zone_id)


@quantum.get("/runs/{run_id}/experiments", response_model=list[ExperimentOut])
def list_experiments(run: RunDep, db: Db):
    query = select(QuantumExperiment).where(QuantumExperiment.run_id == run.id)
    return db.scalars(query.order_by(QuantumExperiment.sequence)).all()


@quantum.get("/experiments/{experiment_id}", response_model=ExperimentDetail)
def get_experiment(experiment_id: int, db: Db, _: CurrentUser):
    experiment = db.get(QuantumExperiment, experiment_id)
    if experiment is None:
        raise NotFound("Experiment not found.")
    return experiment


# Results ---------------------------------------------------------------------------------


@results.get("/runs/{run_id}/result", response_model=ResultOut)
def get_result(run: RunDep):
    if run.result is None:
        raise NotFound("This run has no result.")
    return run.result


@results.get("/scenarios/{scenario_id}/comparison")
def compare(scenario: ScenarioDep, db: Db) -> list[dict]:
    """Runs grouped by identical instance, with cost relative to the best CP-SAT plan of the group."""
    return comparison(db, scenario)
