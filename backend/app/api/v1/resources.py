import math

from fastapi import APIRouter
from sqlalchemy import func, select

from app.api.deps import Db, Planner, ScenarioDep, WritableScenario
from app.core.errors import Conflict, NotFound
from app.models import INVENTORY_MODELS, DemandZone, ResourceNorm
from app.models.enums import ResourceType
from app.schemas import InventoryIn, InventoryOut, NormIn, ResourceOut
from app.services import audit, resources
from app.services.runs import active_dataset

router = APIRouter(prefix="/scenarios/{scenario_id}/resources", tags=["Resources"])


@router.get("", response_model=list[ResourceOut])
def list_resources(scenario: ScenarioDep, db: Db):
    dataset = active_dataset(db, scenario.id)
    voters = 0
    if dataset:
        voters = (
            db.scalar(select(func.sum(DemandZone.voters)).where(DemandZone.dataset_id == dataset.id)) or 0
        )
    totals, norms = resources.summary(db, scenario.id), resources.norms(db, scenario.id)
    output = []
    for kind, model in INVENTORY_MODELS.items():
        rows = db.scalars(select(model).where(model.scenario_id == scenario.id).order_by(model.id)).all()
        item, norm = totals[kind.value], norms.get(kind)
        output.append(
            {
                "resource": kind,
                "inventory": rows,
                "norm": {f: getattr(norm, f) for f in NormIn.model_fields} if norm else None,
                "total": item["total"],
                "available": item["available"],
                "unit_cost": item["unit_cost"],
                "minimum_needed": math.ceil(voters / item["voters_per_unit"]) if norm else 0,
            }
        )
    return output


def _row(db, scenario, kind: ResourceType, row_id: int):
    model = INVENTORY_MODELS[kind]
    row = db.scalar(select(model).where(model.id == row_id, model.scenario_id == scenario.id))
    if row is None:
        raise NotFound("Inventory entry not found.")
    return row


def _ensure_unique(db, scenario, kind: ResourceType, category: str, exclude: int = 0) -> None:
    model = INVENTORY_MODELS[kind]
    if db.scalar(
        select(model.id).where(
            model.scenario_id == scenario.id, model.category == category, model.id != exclude
        )
    ):
        raise Conflict("This category already exists.")


@router.post("/{kind}/inventory", response_model=InventoryOut, status_code=201)
def add_inventory(kind: ResourceType, body: InventoryIn, scenario: WritableScenario, db: Db, user: Planner):
    _ensure_unique(db, scenario, kind, body.category)
    row = INVENTORY_MODELS[kind](scenario_id=scenario.id, **body.model_dump())
    db.add(row)
    db.flush()
    audit.record(db, user.id, "inventory.create", f"{kind.value}_inventory", row.id, **body.model_dump())
    db.commit()
    return row


@router.put("/{kind}/inventory/{row_id}", response_model=InventoryOut)
def update_inventory(
    kind: ResourceType, row_id: int, body: InventoryIn, scenario: WritableScenario, db: Db, user: Planner
):
    row = _row(db, scenario, kind, row_id)
    _ensure_unique(db, scenario, kind, body.category, exclude=row_id)
    for name, value in body.model_dump().items():
        setattr(row, name, value)
    audit.record(db, user.id, "inventory.update", f"{kind.value}_inventory", row.id, **body.model_dump())
    db.commit()
    return row


@router.delete("/{kind}/inventory/{row_id}", status_code=204)
def delete_inventory(kind: ResourceType, row_id: int, scenario: WritableScenario, db: Db, user: Planner):
    row = _row(db, scenario, kind, row_id)
    audit.record(db, user.id, "inventory.delete", f"{kind.value}_inventory", row.id, category=row.category)
    db.delete(row)
    db.commit()


@router.put("/{kind}/norm", response_model=NormIn)
def set_norm(kind: ResourceType, body: NormIn, scenario: WritableScenario, db: Db, user: Planner):
    norm = resources.norms(db, scenario.id).get(kind)
    if norm is None:
        norm = ResourceNorm(scenario_id=scenario.id, resource_type=kind)
        db.add(norm)
    for name, value in body.model_dump().items():
        setattr(norm, name, value)
    db.flush()
    audit.record(
        db, user.id, "norm.update", "resource_norm", norm.id, resource=kind.value, **body.model_dump()
    )
    db.commit()
    return body
