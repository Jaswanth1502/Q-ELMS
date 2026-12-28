import csv
import io
from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, Response, UploadFile
from sqlalchemy import func, select

from app.api.deps import DatasetDep, Db, Planner, ScenarioDep, WritableScenario, ensure_writable
from app.core.errors import Conflict, Unprocessable
from app.models import OptimisationRun
from app.models.enums import DatasetSource
from app.repositories import geography
from app.repositories import scenarios as listing
from app.schemas import DatasetOut, GenerateIn
from app.services import audit, datasets
from app.services.reports import spreadsheet_safe
from optimisation.generator import GeneratorParams

router = APIRouter(tags=["Datasets"])
MAX_FILE_BYTES = 2_000_000


def _one(db, dataset_id: int) -> DatasetOut:
    return listing.list_datasets(db, dataset_id=dataset_id)[0]


def _records(db, dataset_id: int, kind: str) -> list[dict]:
    if kind == "zones":
        items, fields = (
            geography.zones_with_coordinates(db, dataset_id),
            ("id", "code", "name", "voters", "area_type"),
        )
    else:
        items = geography.candidates_with_coordinates(db, dataset_id)
        fields = (
            "id",
            "code",
            "name",
            "building_type",
            "capacity",
            "operating_cost",
            "is_accessible",
            "risk_level",
        )
    return [
        {**{f: getattr(item, f) for f in fields}, "latitude": lat, "longitude": lon}
        for item, lat, lon in items
    ]


@router.get("/scenarios/{scenario_id}/datasets", response_model=list[DatasetOut])
def list_datasets(scenario: ScenarioDep, db: Db):
    return listing.list_datasets(db, scenario_id=scenario.id)


@router.post("/scenarios/{scenario_id}/datasets/generate", response_model=DatasetOut, status_code=201)
def generate_dataset(body: GenerateIn, scenario: WritableScenario, db: Db, user: Planner):
    params = GeneratorParams(**body.model_dump(exclude={"seed", "label"}))
    dataset = datasets.generate_version(db, scenario, params, body.seed, body.label)
    audit.record(
        db, user.id, "dataset.generate", "dataset", dataset.id, version=dataset.version, seed=body.seed
    )
    db.commit()
    return _one(db, dataset.id)


@router.post("/scenarios/{scenario_id}/datasets/import", response_model=DatasetOut, status_code=201)
def import_dataset(
    scenario: WritableScenario, db: Db, user: Planner,
    zones: Annotated[UploadFile, File()], candidates: Annotated[UploadFile, File()],
    label: Annotated[str, Form(max_length=120)] = "",
):  # fmt: skip
    content = []
    for upload in (zones, candidates):
        data = upload.file.read(MAX_FILE_BYTES + 1)
        if len(data) > MAX_FILE_BYTES:
            raise Unprocessable("Each file may be at most 2 MB.")
        content.append(data)
    zone_rows = datasets.parse_csv(content[0], datasets.ZoneRow, "demand zones")
    candidate_rows = datasets.parse_csv(content[1], datasets.CandidateRow, "candidate locations")
    dataset = datasets.create_version(
        db, scenario, DatasetSource.IMPORT, zone_rows, candidate_rows, label=label
    )
    audit.record(db, user.id, "dataset.import", "dataset", dataset.id, version=dataset.version)
    db.commit()
    return _one(db, dataset.id)


@router.get("/datasets/{dataset_id}", response_model=DatasetOut)
def get_dataset(dataset: DatasetDep, db: Db):
    return _one(db, dataset.id)


@router.get("/datasets/{dataset_id}/{kind}")
def list_records(dataset: DatasetDep, kind: Literal["zones", "candidates"], db: Db) -> list[dict]:
    return _records(db, dataset.id, kind)


@router.get("/datasets/{dataset_id}/{kind}/csv")
def export_records(dataset: DatasetDep, kind: Literal["zones", "candidates"], db: Db) -> Response:
    """The same columns that the import accepts."""
    records = [{k: v for k, v in r.items() if k != "id"} for r in _records(db, dataset.id, kind)]
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=records[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows([{k: spreadsheet_safe(v) for k, v in r.items()} for r in records])
    name = f"scenario-{dataset.scenario_id}-v{dataset.version}-{kind}.csv"
    return Response(
        buffer.getvalue(), media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )  # fmt: skip


@router.post("/datasets/{dataset_id}/validate", response_model=DatasetOut)
def validate_dataset(dataset: DatasetDep, db: Db, user: Planner):
    datasets.validate(db, dataset)
    audit.record(
        db, user.id, "dataset.validate", "dataset", dataset.id, status=dataset.validation_status.value
    )
    db.commit()
    return _one(db, dataset.id)


@router.post("/datasets/{dataset_id}/activate", response_model=DatasetOut)
def activate_dataset(dataset: DatasetDep, db: Db, user: Planner):
    ensure_writable(dataset.scenario)
    datasets.activate(db, dataset)
    audit.record(db, user.id, "dataset.activate", "dataset", dataset.id, version=dataset.version)
    db.commit()
    return _one(db, dataset.id)


@router.delete("/datasets/{dataset_id}", status_code=204)
def delete_dataset(dataset: DatasetDep, db: Db, user: Planner):
    ensure_writable(dataset.scenario)
    if dataset.is_active:
        raise Conflict("Activate another version before deleting this one.")
    if db.scalar(select(func.count()).where(OptimisationRun.dataset_id == dataset.id)):
        raise Conflict("Runs refer to this version, so it is kept for traceability.")
    audit.record(db, user.id, "dataset.delete", "dataset", dataset.id, version=dataset.version)
    db.delete(dataset)
    db.commit()
