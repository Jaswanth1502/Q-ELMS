"""Resource supplies and norms of a scenario."""

import math

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import INVENTORY_MODELS, ResourceNorm
from app.models.enums import ResourceType

# Planning norms used for new scenarios. Assumptions are listed in docs/05-mathematical-model.md.
DEFAULT_NORMS = {
    ResourceType.STAFF: {
        "min_per_station": 4,
        "voters_per_unit": 300,
        "max_per_station": 30,
        "high_risk_extra": 0,
    },
    ResourceType.EVM: {
        "min_per_station": 1,
        "voters_per_unit": 1200,
        "max_per_station": 8,
        "high_risk_extra": 0,
    },
    ResourceType.SECURITY: {
        "min_per_station": 2,
        "voters_per_unit": 1500,
        "max_per_station": 10,
        "high_risk_extra": 2,
    },
}
# (resource, category, share of supply, share unavailable, unit cost in rupees)
DEFAULT_CATEGORIES = [
    (ResourceType.STAFF, "Presiding officers", 0.25, 0.04, 1500),
    (ResourceType.STAFF, "Polling officers", 0.75, 0.05, 900),
    (ResourceType.EVM, "EVM and VVPAT sets", 1.0, 0.08, 2200),
    (ResourceType.SECURITY, "State police", 0.6, 0.05, 1200),
    (ResourceType.SECURITY, "Home guards", 0.4, 0.05, 800),
]


def create_defaults(
    db: Session, scenario_id: int, total_voters: int, candidate_count: int, largest_site: int = 0
) -> None:
    """Supply that covers the norms with headroom, sized from the dataset.

    One building can hold many polling stations, so the limit for each site is raised where the largest
    site could not be served at full capacity.
    """
    supply = {}
    for kind, norm in DEFAULT_NORMS.items():
        full = math.ceil(largest_site / norm["voters_per_unit"]) + norm["high_risk_extra"]
        limit = max(norm["max_per_station"], full)
        db.add(
            ResourceNorm(scenario_id=scenario_id, resource_type=kind, **{**norm, "max_per_station": limit})
        )
        by_voters = total_voters / norm["voters_per_unit"]
        by_station = candidate_count * (norm["min_per_station"] + norm["high_risk_extra"])
        supply[kind] = math.ceil(1.3 * max(by_voters + candidate_count / 2, by_station))
    for kind, category, share, unavailable, cost in DEFAULT_CATEGORIES:
        total = math.ceil(supply[kind] * share)
        db.add(
            INVENTORY_MODELS[kind](
                scenario_id=scenario_id,
                category=category,
                total_units=total,
                unavailable_units=math.floor(total * unavailable),
                unit_cost=cost,
            )
        )


def norms(db: Session, scenario_id: int) -> dict[ResourceType, ResourceNorm]:
    rows = db.scalars(select(ResourceNorm).where(ResourceNorm.scenario_id == scenario_id))
    return {row.resource_type: row for row in rows}


def summary(db: Session, scenario_id: int) -> dict[str, dict]:
    """Per resource: usable units, mean unit cost and norm. This is what the solvers receive."""
    all_norms = norms(db, scenario_id)
    result = {}
    for kind, model in INVENTORY_MODELS.items():
        rows = list(db.scalars(select(model).where(model.scenario_id == scenario_id)))
        available = sum(r.available_units for r in rows)
        # Categories share one decision variable, so their cost is the supply-weighted mean.
        cost = sum(r.available_units * r.unit_cost for r in rows) / available if available else 0.0
        norm = all_norms.get(kind)
        result[kind.value] = {
            "total": sum(r.total_units for r in rows),
            "available": available,
            "unit_cost": round(cost, 2),
            "min_per_station": norm.min_per_station if norm else 0,
            "voters_per_unit": norm.voters_per_unit if norm else 1,
            "max_per_station": norm.max_per_station if norm else 0,
            "high_risk_extra": norm.high_risk_extra if norm else 0,
        }
    return result
