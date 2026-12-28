import hashlib
from typing import Literal

from fastapi import APIRouter, Response
from sqlalchemy import select

from app.api.deps import CurrentUser, Db, RunDep, ScenarioDep
from app.models import ReportExport
from app.schemas import ReportOut
from app.services import audit, reports

router = APIRouter(tags=["Reports"])


def _deliver(
    db, user, scenario_id: int, run_id: int | None, kind: str, file_format: str, name: str, content: bytes
):
    export = ReportExport(
        scenario_id=scenario_id, run_id=run_id, report_type=kind, file_format=file_format, filename=name,
        size_bytes=len(content), sha256=hashlib.sha256(content).hexdigest(), created_by_id=user.id,
    )  # fmt: skip
    db.add(export)
    db.flush()
    audit.record(db, user.id, "report.export", "report", export.id, report=kind, format=file_format)
    db.commit()
    return Response(
        content,
        media_type=reports.MEDIA_TYPES[file_format],
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@router.post("/runs/{run_id}/reports/{file_format}")
def export_allocation(
    file_format: Literal["pdf", "xlsx", "csv", "json", "geojson"], run: RunDep, db: Db, user: CurrentUser
) -> Response:
    name, content = reports.allocation_report(db, run, file_format)
    return _deliver(db, user, run.scenario_id, run.id, "allocation", file_format, name, content)


@router.post("/scenarios/{scenario_id}/reports/{file_format}")
def export_comparison(
    file_format: Literal["pdf", "xlsx", "csv", "json"], scenario: ScenarioDep, db: Db, user: CurrentUser
) -> Response:
    name, content = reports.comparison_report(db, scenario, file_format)
    return _deliver(db, user, scenario.id, None, "comparison", file_format, name, content)


@router.get("/scenarios/{scenario_id}/reports", response_model=list[ReportOut])
def list_reports(scenario: ScenarioDep, db: Db):
    rows = db.scalars(
        select(ReportExport)
        .where(ReportExport.scenario_id == scenario.id)
        .order_by(ReportExport.id.desc())
        .limit(100)
    )
    return [
        ReportOut(
            **{f: getattr(r, f) for f in ReportOut.model_fields if f != "created_by"},
            created_by=r.created_by.full_name if r.created_by else None,
        )
        for r in rows
    ]
