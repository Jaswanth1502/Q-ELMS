from fastapi import APIRouter
from sqlalchemy import func, select

from app.api.deps import CurrentUser, Db, Planner, ScenarioDep
from app.core.errors import Conflict, NotFound
from app.models import (
    INVENTORY_MODELS,
    District,
    Election,
    OptimisationRun,
    ResourceNorm,
    Scenario,
    SolverConfiguration,
)
from app.models.enums import DatasetSource, RunStatus, ScenarioStatus
from app.repositories import geography
from app.repositories import scenarios as listing
from app.schemas import DuplicateIn, ScenarioCreate, ScenarioOut, ScenarioUpdate
from app.services import audit
from app.services.datasets import CandidateRow, ZoneRow, create_version
from app.services.results import dashboard
from app.services.runs import active_dataset, configuration_snapshot

router = APIRouter(tags=["Scenarios"])


def _one(db, scenario_id: int) -> ScenarioOut:
    return listing.list_scenarios(db, scenario_id=scenario_id)[0]


def _ensure_unique(db, election_id: int, name: str, exclude: int = 0) -> None:
    same = select(Scenario.id).where(
        Scenario.election_id == election_id, Scenario.name == name, Scenario.id != exclude
    )
    if db.scalar(same):
        raise Conflict("This election already has a scenario with that name.")


@router.get("/dashboard")
def get_dashboard(db: Db, _: CurrentUser, scenario_id: int | None = None) -> dict:
    return dashboard(db, scenario_id)


@router.get("/scenarios", response_model=list[ScenarioOut])
def list_scenarios(
    db: Db, _: CurrentUser, status: ScenarioStatus | None = None, election_id: int | None = None,
    search: str | None = None,
):  # fmt: skip
    return listing.list_scenarios(db, status=status, election_id=election_id, search=search)


@router.post("/scenarios", response_model=ScenarioOut, status_code=201)
def create_scenario(body: ScenarioCreate, db: Db, user: Planner):
    if db.get(Election, body.election_id) is None:
        raise NotFound("Election not found.")
    if db.get(District, body.district_id) is None:
        raise NotFound("District not found.")
    _ensure_unique(db, body.election_id, body.name)
    scenario = Scenario(**body.model_dump(), created_by_id=user.id)
    db.add(scenario)
    db.flush()
    audit.record(db, user.id, "scenario.create", "scenario", scenario.id, name=scenario.name)
    db.commit()
    return _one(db, scenario.id)


@router.get("/scenarios/{scenario_id}", response_model=ScenarioOut)
def get_scenario(scenario: ScenarioDep, db: Db):
    return _one(db, scenario.id)


@router.patch("/scenarios/{scenario_id}", response_model=ScenarioOut)
def update_scenario(body: ScenarioUpdate, scenario: ScenarioDep, db: Db, user: Planner):
    changes = body.model_dump(exclude_none=True)
    if scenario.status == ScenarioStatus.ARCHIVED and "status" not in changes:
        raise Conflict("This scenario is archived. Reactivate it to make changes.")
    if "name" in changes:
        _ensure_unique(db, scenario.election_id, changes["name"], exclude=scenario.id)
    for name, value in changes.items():
        setattr(scenario, name, value)
    audit.record(
        db,
        user.id,
        "scenario.update",
        "scenario",
        scenario.id,
        **body.model_dump(mode="json", exclude_none=True),
    )
    db.commit()
    return _one(db, scenario.id)


@router.delete("/scenarios/{scenario_id}", status_code=204)
def delete_scenario(scenario: ScenarioDep, db: Db, user: Planner):
    busy = select(func.count()).where(
        OptimisationRun.scenario_id == scenario.id,
        OptimisationRun.status.in_([RunStatus.QUEUED, RunStatus.RUNNING]),
    )
    if db.scalar(busy):
        raise Conflict("Cancel the active runs of this scenario first.")
    audit.record(db, user.id, "scenario.delete", "scenario", scenario.id, name=scenario.name)
    db.delete(scenario)
    db.commit()


@router.post("/scenarios/{scenario_id}/duplicate", response_model=ScenarioOut, status_code=201)
def duplicate_scenario(body: DuplicateIn, scenario: ScenarioDep, db: Db, user: Planner):
    """Copy the active dataset, resources and configurations into a new, independent scenario."""
    _ensure_unique(db, scenario.election_id, body.name)
    copy = Scenario(election_id=scenario.election_id, district_id=scenario.district_id, name=body.name,
                    description=scenario.description, created_by_id=user.id)  # fmt: skip
    db.add(copy)
    db.flush()
    skipped = {"id", "scenario_id", "created_at", "updated_at"}
    for model in (*INVENTORY_MODELS.values(), ResourceNorm):
        for row in db.scalars(select(model).where(model.scenario_id == scenario.id)):
            values = {c.name: getattr(row, c.name) for c in model.__table__.columns if c.name not in skipped}
            db.add(model(scenario_id=copy.id, **values))
    for config in db.scalars(
        select(SolverConfiguration)
        .where(SolverConfiguration.scenario_id == scenario.id)
        .order_by(SolverConfiguration.id)
    ):
        db.add(SolverConfiguration(scenario_id=copy.id, **configuration_snapshot(config)))
    db.flush()
    dataset = active_dataset(db, scenario.id)
    if dataset:

        def rows(row_type, items):
            fields = set(row_type.model_fields) - {"latitude", "longitude"}
            return [
                row_type(latitude=lat, longitude=lon, **{f: getattr(item, f) for f in fields})
                for item, lat, lon in items
            ]

        create_version(
            db, copy, DatasetSource.COPY,
            rows(ZoneRow, geography.zones_with_coordinates(db, dataset.id)),
            rows(CandidateRow, geography.candidates_with_coordinates(db, dataset.id)),
            label=f"Copied from {scenario.name}"[:120], seed=dataset.seed, parameters=dataset.parameters,
        )  # fmt: skip
    audit.record(db, user.id, "scenario.duplicate", "scenario", copy.id, source=scenario.id)
    db.commit()
    return _one(db, copy.id)
