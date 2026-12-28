from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.api.deps import CurrentUser, Db, Planner, RunDep, ScenarioDep
from app.core.errors import Conflict, NotFound
from app.models import Election, Scenario
from app.repositories import geography
from app.repositories import scenarios as listing
from app.schemas import PlanConstituencyIn, ScenarioOut
from app.services import audit, states
from app.services.results import allocation
from app.services.runs import active_dataset

router = APIRouter(tags=["Geography"])


@router.get("/scenarios/{scenario_id}/coverage")
def coverage(
    scenario: ScenarioDep,
    db: Db,
    radius_km: Annotated[float, Query(gt=0, le=200)] = 5,
    accessible_only: bool = False,
) -> dict:
    """How well the candidate locations cover the voters within a radius, computed in PostGIS."""
    dataset = active_dataset(db, scenario.id)
    if dataset is None:
        raise NotFound("This scenario has no dataset yet.")
    zones = geography.coverage(db, dataset.id, radius_km * 1000, accessible_only)
    voters = sum(z["voters"] for z in zones)
    covered = sum(z["voters"] for z in zones if z["candidates_in_range"])
    known = [z for z in zones if z["nearest_distance_m"] is not None]
    return {
        "dataset_id": dataset.id,
        "radius_km": radius_km,
        "zones": zones,
        "voters": voters,
        "covered_voters": covered,
        "covered_share": covered / voters,
        "uncovered_zones": sum(not z["candidates_in_range"] for z in zones),
        "mean_nearest_km": (
            sum(z["voters"] * z["nearest_distance_m"] for z in known) / sum(z["voters"] for z in known) / 1000
            if known
            else None
        ),
    }


@router.get("/runs/{run_id}/allocation")
def run_allocation(run: RunDep, db: Db) -> dict:
    return {
        "run_id": run.id, "scenario_id": run.scenario_id, "dataset_id": run.dataset_id,
        "scope": run.result.scope if run.result else None, **allocation(db, run),
    }  # fmt: skip


@router.get("/states/{state}/polling-map")
def polling_map(state: str, db: Db, _: CurrentUser) -> dict:
    """Published polling station positions and voter zones of a whole state."""
    return states.overview(db, state)


@router.get("/polling-sites/{site_id}")
def polling_site(site_id: int, db: Db, _: CurrentUser) -> dict:
    return states.site_details(db, site_id)


@router.post("/states/{state}/constituencies/{number}/scenario", response_model=ScenarioOut, status_code=201)
def plan_constituency(state: str, number: int, body: PlanConstituencyIn, db: Db, user: Planner):
    """Create a scenario from the published polling stations of one assembly constituency."""
    if db.get(Election, body.election_id) is None:
        raise NotFound("Election not found.")
    taken = select(Scenario.id).where(Scenario.election_id == body.election_id, Scenario.name == body.name)
    if db.scalar(taken):
        raise Conflict("This election already has a scenario with that name.")
    scenario = states.plan_constituency(db, state, number, body.election_id, body.name, user.id)
    audit.record(db, user.id, "scenario.create", "scenario", scenario.id, name=scenario.name)
    db.commit()
    return listing.list_scenarios(db, scenario_id=scenario.id)[0]
