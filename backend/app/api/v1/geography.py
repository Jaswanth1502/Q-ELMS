from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import Db, RunDep, ScenarioDep
from app.core.errors import NotFound
from app.repositories import geography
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
