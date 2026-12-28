"""Dataset versions: generation, import, validation, activation."""

import csv
import hashlib
import io
import json
import math
from dataclasses import asdict

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.errors import Unprocessable
from app.models import CandidateLocation, DemandZone, Scenario, ScenarioDataset, SolverConfiguration
from app.models.enums import AreaType, DatasetSource, RiskLevel, ValidationStatus
from app.repositories import geography
from app.services import resources
from optimisation.generator import CandidateData, GeneratorParams, ZoneData, generate

MAX_IMPORT_ROWS = 500


class _Row(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")
    code: str = Field(min_length=1, max_length=20)
    name: str = Field(min_length=1, max_length=120)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class ZoneRow(_Row):
    voters: int = Field(gt=0, le=100_000)
    area_type: AreaType


class CandidateRow(_Row):
    building_type: str = Field(min_length=1, max_length=60)
    capacity: int = Field(gt=0, le=100_000)
    operating_cost: float = Field(ge=0, le=100_000_000)
    is_accessible: bool
    risk_level: RiskLevel


def parse_csv(content: bytes, row_type: type[_Row], label: str) -> list[_Row]:
    try:
        reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
        raw_rows = list(reader)
    except (UnicodeDecodeError, csv.Error) as exc:
        raise Unprocessable(f"The {label} file is not a readable UTF-8 CSV file.") from exc
    missing = set(row_type.model_fields) - set(reader.fieldnames or [])
    if missing:
        raise Unprocessable(f"The {label} file is missing columns: {', '.join(sorted(missing))}.")
    if not raw_rows:
        raise Unprocessable(f"The {label} file has no data rows.")
    if len(raw_rows) > MAX_IMPORT_ROWS:
        raise Unprocessable(f"The {label} file has more than {MAX_IMPORT_ROWS} rows.")
    rows, problems, seen = [], [], set()
    for line, raw in enumerate(raw_rows, start=2):
        try:
            row = row_type.model_validate(raw)
        except ValidationError as exc:
            problems += [f"Line {line}, {e['loc'][0]}: {e['msg']}" for e in exc.errors()]
            continue
        if row.code in seen:
            problems.append(f"Line {line}: code {row.code} is repeated")
        seen.add(row.code)
        rows.append(row)
    if problems:
        raise Unprocessable(f"The {label} file has {len(problems)} invalid values.", problems[:50])
    return rows


def content_checksum(zones: list, candidates: list) -> str:
    def plain(row) -> dict:
        return row.model_dump(mode="json") if isinstance(row, BaseModel) else asdict(row)

    payload = {
        "zones": sorted((plain(z) for z in zones), key=lambda r: r["code"]),
        "candidates": sorted((plain(c) for c in candidates), key=lambda r: r["code"]),
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def create_version(
    db: Session,
    scenario: Scenario,
    source: DatasetSource,
    zones: list[ZoneData] | list[ZoneRow],
    candidates: list[CandidateData] | list[CandidateRow],
    *,
    label: str = "",
    seed: int | None = None,
    parameters: dict | None = None,
) -> ScenarioDataset:
    # Lock the scenario so that two requests cannot take the same version number.
    db.execute(select(Scenario.id).where(Scenario.id == scenario.id).with_for_update())
    last = db.scalar(
        select(func.max(ScenarioDataset.version)).where(ScenarioDataset.scenario_id == scenario.id)
    )
    dataset = ScenarioDataset(
        scenario_id=scenario.id,
        version=(last or 0) + 1,
        label=label,
        source=source,
        seed=seed,
        parameters=parameters or {},
        checksum=content_checksum(zones, candidates),
    )
    db.add(dataset)
    db.flush()
    for row in zones:
        db.add(
            DemandZone(
                dataset_id=dataset.id,
                code=row.code,
                name=row.name,
                voters=row.voters,
                area_type=row.area_type,
                location=geography.point(row.latitude, row.longitude),
            )
        )
    for row in candidates:
        db.add(
            CandidateLocation(
                dataset_id=dataset.id,
                code=row.code,
                name=row.name,
                building_type=row.building_type,
                capacity=row.capacity,
                operating_cost=row.operating_cost,
                is_accessible=row.is_accessible,
                risk_level=row.risk_level,
                location=geography.point(row.latitude, row.longitude),
            )
        )
    db.flush()
    if not resources.norms(db, scenario.id):
        largest = max((c.capacity for c in candidates), default=0)
        resources.create_defaults(
            db, scenario.id, sum(z.voters for z in zones), len(candidates), largest_site=largest
        )
    if not db.scalar(select(SolverConfiguration.id).where(SolverConfiguration.scenario_id == scenario.id)):
        db.add(SolverConfiguration(scenario_id=scenario.id, name="Standard"))
    db.flush()
    validate(db, dataset)
    activate(db, dataset)
    return dataset


def generate_version(
    db: Session, scenario: Scenario, params: GeneratorParams, seed: int, label: str = ""
) -> ScenarioDataset:
    ring = geography.district_ring(db, scenario.district_id)
    zones, candidates = generate(ring, params, seed)
    return create_version(
        db,
        scenario,
        DatasetSource.SYNTHETIC,
        zones,
        candidates,
        label=label,
        seed=seed,
        parameters=params.as_dict(),
    )


def activate(db: Session, dataset: ScenarioDataset) -> None:
    db.execute(
        update(ScenarioDataset)
        .where(ScenarioDataset.scenario_id == dataset.scenario_id, ScenarioDataset.id != dataset.id)
        .values(is_active=False)
    )
    db.flush()
    dataset.is_active = True
    db.flush()


def validate(db: Session, dataset: ScenarioDataset) -> ScenarioDataset:
    """Run every check and store the report. Failed checks are "invalid" or "warning"."""
    report: list[dict] = []

    def check(name: str, ok: bool, success: str, failure: str, severity: str = "invalid") -> None:
        report.append(
            {"check": name, "status": "valid" if ok else severity, "message": success if ok else failure}
        )

    config = db.scalar(
        select(SolverConfiguration)
        .where(SolverConfiguration.scenario_id == dataset.scenario_id)
        .order_by(SolverConfiguration.id)
    )
    radius_km = config.max_distance_km if config else 10.0
    voters, zone_count, largest = db.execute(
        select(
            func.coalesce(func.sum(DemandZone.voters), 0), func.count(), func.max(DemandZone.voters)
        ).where(DemandZone.dataset_id == dataset.id)
    ).one()
    capacity, candidate_count, largest_site = db.execute(
        select(
            func.coalesce(func.sum(CandidateLocation.capacity), 0),
            func.count(),
            func.max(CandidateLocation.capacity),
        ).where(CandidateLocation.dataset_id == dataset.id)
    ).one()

    check(
        "Records present",
        zone_count > 0 and candidate_count > 0,
        f"{zone_count} demand zones and {candidate_count} candidate locations.",
        "The dataset needs at least one demand zone and one candidate location.",
    )
    outside = geography.points_outside_district(db, dataset.id)
    check(
        "Inside district boundary",
        not outside,
        "All points lie inside the district.",
        f"{len(outside)} points lie outside the district: {', '.join(outside[:8])}.",
        "warning",
    )
    duplicates = geography.duplicate_points(db, dataset.id)
    check(
        "Distinct candidate sites",
        not duplicates,
        "No two candidate locations share a position.",
        f"Candidates at the same position: {'; '.join(duplicates[:5])}.",
        "warning",
    )
    check(
        "Total capacity",
        capacity >= voters,
        f"Candidate capacity {capacity:,} covers {voters:,} voters.",
        f"Candidate capacity {capacity:,} is below {voters:,} voters, so no plan can be feasible.",
    )
    check(
        "Largest zone fits a site",
        (largest or 0) <= (largest_site or 0),
        "The largest zone fits in the largest candidate location.",
        f"The largest zone has {largest or 0:,} voters but the largest site holds {largest_site or 0:,}.",
    )
    uncovered = [
        r["code"]
        for r in geography.coverage(db, dataset.id, radius_km * 1000)
        if r["candidates_in_range"] == 0
    ]
    check(
        "Travel distance",
        not uncovered,
        f"Every zone has a candidate location within {radius_km:g} km.",
        f"{len(uncovered)} zones have no candidate within {radius_km:g} km: {', '.join(uncovered[:8])}. "
        "Raise the limit or add locations.",
    )
    for kind, item in resources.summary(db, dataset.scenario_id).items():
        needed = math.ceil(voters / item["voters_per_unit"])
        check(
            f"{'EVM' if kind == 'evm' else kind.capitalize()} supply",
            item["available"] >= needed,
            f"{item['available']:,} units available; at least {needed:,} needed.",
            f"{item['available']:,} units available but at least {needed:,} needed.",
        )

    statuses = {entry["status"] for entry in report}
    dataset.validation_status = next(
        (s for s in (ValidationStatus.INVALID, ValidationStatus.WARNING) if s in statuses),
        ValidationStatus.VALID,
    )
    dataset.validation_report = report
    db.flush()
    return dataset
