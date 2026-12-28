"""Listing queries that attach counts without loading child rows."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models import (
    CandidateLocation,
    DemandZone,
    OptimisationRun,
    Result,
    Scenario,
    ScenarioDataset,
    SolverConfiguration,
)
from app.schemas import DatasetOut, RunOut, ScenarioOut


def _count(model, column=None):
    value = func.count() if column is None else func.coalesce(func.sum(column), 0)
    return (
        select(value)
        .where(model.dataset_id == ScenarioDataset.id)
        .correlate(ScenarioDataset)
        .scalar_subquery()
    )


_ZONES, _VOTERS = _count(DemandZone), _count(DemandZone, DemandZone.voters)
_SITES, _CAPACITY = _count(CandidateLocation), _count(CandidateLocation, CandidateLocation.capacity)


def list_scenarios(
    db: Session, *, scenario_id: int | None = None, status=None, election_id=None, search: str | None = None
) -> list[ScenarioOut]:
    runs = (
        select(func.count())
        .where(OptimisationRun.scenario_id == Scenario.id)
        .correlate(Scenario)
        .scalar_subquery()
    )
    query = (
        select(Scenario, ScenarioDataset, _ZONES, _SITES, _VOTERS, runs)
        .outerjoin(ScenarioDataset, (ScenarioDataset.scenario_id == Scenario.id) & ScenarioDataset.is_active)
        .order_by(Scenario.updated_at.desc(), Scenario.id)
    )
    if scenario_id is not None:
        query = query.where(Scenario.id == scenario_id)
    if status is not None:
        query = query.where(Scenario.status == status)
    if election_id is not None:
        query = query.where(Scenario.election_id == election_id)
    if search:
        query = query.where(Scenario.name.icontains(search, autoescape=True))
    items = []
    for scenario, dataset, zones, sites, voters, run_count in db.execute(query):
        item = ScenarioOut.model_validate(scenario)
        item.runs = run_count
        if dataset:
            item.dataset_id, item.dataset_version = dataset.id, dataset.version
            item.validation_status = dataset.validation_status
            item.zones, item.candidates, item.voters = zones, sites, voters
        items.append(item)
    return items


def list_datasets(
    db: Session, *, scenario_id: int | None = None, dataset_id: int | None = None
) -> list[DatasetOut]:
    runs = (
        select(func.count())
        .where(OptimisationRun.dataset_id == ScenarioDataset.id)
        .correlate(ScenarioDataset)
        .scalar_subquery()
    )
    query = select(ScenarioDataset, _ZONES, _SITES, _VOTERS, _CAPACITY, runs).order_by(
        ScenarioDataset.version.desc()
    )
    if scenario_id is not None:
        query = query.where(ScenarioDataset.scenario_id == scenario_id)
    if dataset_id is not None:
        query = query.where(ScenarioDataset.id == dataset_id)
    items = []
    for dataset, zones, sites, voters, capacity, run_count in db.execute(query):
        item = DatasetOut.model_validate(dataset)
        item.zones, item.candidates, item.voters, item.capacity, item.runs = (
            zones,
            sites,
            voters,
            capacity,
            run_count,
        )
        items.append(item)
    return items


def run_out(run: OptimisationRun) -> RunOut:
    result = run.result
    return RunOut(
        **{
            name: getattr(run, name)
            for name in (
                "id", "scenario_id", "dataset_id", "configuration_id", "solver_type", "status", "progress",
                "stage", "message", "instance_checksum", "cancel_requested", "created_at", "started_at",
                "finished_at",
            )
        },
        scenario_name=run.scenario.name,
        dataset_version=run.dataset.version,
        configuration_name=run.config_snapshot.get("name", ""),
        created_by=run.created_by.full_name if run.created_by else None,
        **(
            {
                name: getattr(result, name)
                for name in ("scope", "is_feasible", "objective_total", "stations_opened", "solve_seconds")
            }
            if result
            else {}
        ),
    )  # fmt: skip


def list_runs(
    db: Session, *, scenario_id=None, solver_type=None, status=None, checksum=None, limit=50, offset=0
) -> tuple[list[RunOut], int]:
    conditions = []
    for column, value in (
        (OptimisationRun.scenario_id, scenario_id),
        (OptimisationRun.solver_type, solver_type),
        (OptimisationRun.status, status),
        (OptimisationRun.instance_checksum, checksum),
    ):
        if value is not None:
            conditions.append(column == value)
    total = db.scalar(select(func.count()).select_from(OptimisationRun).where(*conditions))
    query = (
        select(OptimisationRun)
        .where(*conditions)
        .options(
            joinedload(OptimisationRun.scenario),
            joinedload(OptimisationRun.dataset),
            joinedload(OptimisationRun.created_by),
            joinedload(OptimisationRun.result),
        )
        .order_by(OptimisationRun.created_at.desc(), OptimisationRun.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return [run_out(r) for r in db.scalars(query).unique()], total


def best_full_run(db: Session, scenario_id: int) -> OptimisationRun | None:
    """The cheapest validated whole-district plan for the newest instance of a scenario."""
    plans = (
        select(OptimisationRun)
        .join(Result, Result.run_id == OptimisationRun.id)
        .join(ScenarioDataset, ScenarioDataset.id == OptimisationRun.dataset_id)
        .where(
            OptimisationRun.scenario_id == scenario_id,
            ScenarioDataset.is_active,
            Result.is_feasible,
            Result.scope == "full",
        )
    )
    newest = db.scalar(plans.order_by(OptimisationRun.created_at.desc(), OptimisationRun.id.desc()).limit(1))
    if newest is None:
        return None
    same = plans.where(OptimisationRun.instance_checksum == newest.instance_checksum)
    return db.scalar(same.order_by(Result.objective_total, OptimisationRun.id).limit(1))


def default_configuration(db: Session, scenario_id: int) -> SolverConfiguration | None:
    return db.scalar(
        select(SolverConfiguration)
        .where(SolverConfiguration.scenario_id == scenario_id)
        .order_by(SolverConfiguration.id)
        .limit(1)
    )
