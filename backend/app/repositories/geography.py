"""PostGIS queries. Coordinates cross this boundary as plain latitude/longitude numbers."""

import json

from geoalchemy2 import Geometry
from sqlalchemy import cast, func, select
from sqlalchemy.orm import Session, aliased

from app.models import CandidateLocation, DemandZone, District, Scenario, ScenarioDataset


def point(latitude: float, longitude: float) -> str:
    return f"SRID=4326;POINT({longitude:.6f} {latitude:.6f})"


def polygon(ring: list[tuple[float, float]]) -> str:
    return "SRID=4326;POLYGON((" + ", ".join(f"{x:.6f} {y:.6f}" for x, y in ring) + "))"


def latitude(column):
    return func.ST_Y(cast(column, Geometry))


def longitude(column):
    return func.ST_X(cast(column, Geometry))


def zones_with_coordinates(db: Session, dataset_id: int) -> list[tuple[DemandZone, float, float]]:
    query = (
        select(DemandZone, latitude(DemandZone.location), longitude(DemandZone.location))
        .where(DemandZone.dataset_id == dataset_id)
        .order_by(DemandZone.code)
    )
    return [tuple(row) for row in db.execute(query)]


def candidates_with_coordinates(db: Session, dataset_id: int) -> list[tuple[CandidateLocation, float, float]]:
    query = (
        select(CandidateLocation, latitude(CandidateLocation.location), longitude(CandidateLocation.location))
        .where(CandidateLocation.dataset_id == dataset_id)
        .order_by(CandidateLocation.code)
    )
    return [tuple(row) for row in db.execute(query)]


def distance_matrix(db: Session, dataset_id: int) -> dict[tuple[int, int], int]:
    """Geodesic metres between every zone and candidate of one dataset, keyed by their ids."""
    query = (
        select(
            DemandZone.id,
            CandidateLocation.id,
            func.ST_Distance(DemandZone.location, CandidateLocation.location),
        )
        .join(CandidateLocation, CandidateLocation.dataset_id == DemandZone.dataset_id)
        .where(DemandZone.dataset_id == dataset_id)
    )
    return {(zone, candidate): round(metres) for zone, candidate, metres in db.execute(query)}


def points_outside_district(db: Session, dataset_id: int) -> list[str]:
    codes: list[str] = []
    for model in (DemandZone, CandidateLocation):
        query = (
            select(model.code)
            .join(ScenarioDataset, ScenarioDataset.id == model.dataset_id)
            .join(Scenario, Scenario.id == ScenarioDataset.scenario_id)
            .join(District, District.id == Scenario.district_id)
            .where(model.dataset_id == dataset_id, ~func.ST_Covers(District.boundary, model.location))
            .order_by(model.code)
        )
        codes += db.scalars(query)
    return codes


def duplicate_points(db: Session, dataset_id: int, metres: float = 5) -> list[str]:
    """Pairs of candidates closer than a few metres, found with the spatial index."""
    other = aliased(CandidateLocation)
    query = (
        select(CandidateLocation.code, other.code)
        .join(other, (other.dataset_id == CandidateLocation.dataset_id) & (other.id > CandidateLocation.id))
        .where(
            CandidateLocation.dataset_id == dataset_id,
            func.ST_DWithin(CandidateLocation.location, other.location, metres),
        )
    )
    return [f"{a} and {b}" for a, b in db.execute(query)]


def coverage(db: Session, dataset_id: int, radius_m: float, accessible_only: bool = False) -> list[dict]:
    """For each zone: how many candidates lie within the radius, and the nearest one."""
    joined = CandidateLocation.dataset_id == DemandZone.dataset_id
    if accessible_only:
        joined = joined & CandidateLocation.is_accessible
    within = func.ST_DWithin(DemandZone.location, CandidateLocation.location, radius_m)
    query = (
        select(
            DemandZone.id,
            DemandZone.code,
            DemandZone.name,
            DemandZone.voters,
            func.count(CandidateLocation.id).filter(within),
            func.min(func.ST_Distance(DemandZone.location, CandidateLocation.location)),
        )
        .outerjoin(CandidateLocation, joined)
        .where(DemandZone.dataset_id == dataset_id)
        .group_by(DemandZone.id)
        .order_by(DemandZone.code)
    )
    return [
        {
            "zone_id": i,
            "code": code,
            "name": name,
            "voters": voters,
            "candidates_in_range": count,
            "nearest_distance_m": None if nearest is None else round(nearest),
        }
        for i, code, name, voters, count, nearest in db.execute(query)
    ]


def district_geometry(db: Session, district_id: int) -> dict:
    boundary, area, lat, lon = db.execute(
        select(
            func.ST_AsGeoJSON(District.boundary),
            func.ST_Area(District.boundary),
            func.ST_Y(func.ST_Centroid(cast(District.boundary, Geometry))),
            func.ST_X(func.ST_Centroid(cast(District.boundary, Geometry))),
        ).where(District.id == district_id)
    ).one()
    return {
        "boundary": json.loads(boundary),
        "area_km2": round(area / 1e6, 1),
        "centroid": {"latitude": lat, "longitude": lon},
    }


def district_ring(db: Session, district_id: int) -> list[tuple[float, float]]:
    return [tuple(p) for p in district_geometry(db, district_id)["boundary"]["coordinates"][0]]
