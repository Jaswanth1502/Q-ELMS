"""Report files generated from stored runs."""

import csv
import io
import json
from datetime import UTC, datetime
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.core.errors import Conflict, Unprocessable
from app.models import OptimisationRun, Scenario
from app.models.enums import ResultScope
from app.repositories import geography
from app.services import results

FORMATS = {
    "allocation": {"pdf", "xlsx", "csv", "json", "geojson"},
    "comparison": {"pdf", "xlsx", "csv", "json"},
}
MEDIA_TYPES = {
    "pdf": "application/pdf",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "csv": "text/csv; charset=utf-8",
    "json": "application/json",
    "geojson": "application/geo+json",
}
SLATE, PALE, BORDER = colors.HexColor("#354255"), colors.HexColor("#F7F8FA"), colors.HexColor("#E3E6EA")
NOTICE = (
    "Voter numbers are synthetic or estimated. Quantum circuits were executed on a classical simulator "
    "(Qiskit Aer), not on quantum hardware."
)
STATION_COLUMNS = [
    ("Code", "code"), ("Location", "name"), ("Building", "building_type"), ("Risk", "risk_level"),
    ("Capacity", "capacity"), ("Voters", "assigned_voters"), ("Utilisation %", "utilisation_percent"),
    ("Staff", "staff"), ("EVM sets", "evm"), ("Security", "security"),
    ("Latitude", "latitude"), ("Longitude", "longitude"),
]  # fmt: skip
ASSIGNMENT_COLUMNS = [
    ("Zone", "zone_code"), ("Name", "zone_name"), ("Voters", "voters"), ("Station", "station_code"),
    ("Distance km", "distance_km"),
]  # fmt: skip
COMPARISON_COLUMNS = [
    ("Run", "run_id"), ("Solver", "solver_type"), ("Configuration", "configuration_name"), ("Scope", "scope"),
    ("Outcome", "solver_status"), ("Feasible", "is_feasible"), ("Cost (INR)", "objective_total"),
    ("vs CP-SAT %", "vs_classical_percent"), ("Stations", "stations_opened"),
    ("Mean km", "mean_distance_km"), ("Seconds", "solve_seconds"), ("Instance", "instance"),
]  # fmt: skip


def spreadsheet_safe(value):
    """Stop spreadsheet programs from running imported text as a formula."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def _rows(columns: list[tuple[str, str]], records: list[dict]) -> list[list]:
    return [[title for title, _ in columns]] + [[r.get(key) for _, key in columns] for r in records]


def _allocation_data(db: Session, run: OptimisationRun) -> dict:
    result = run.result
    if result is None or not result.is_feasible:
        raise Conflict("This run has no feasible plan to report.")
    plan = results.allocation(db, run)
    for s in plan["stations"]:
        s["utilisation_percent"] = round(100 * s["utilisation"], 1)
    for a in plan["assignments"]:
        a["distance_km"] = round(a["distance_m"] / 1000, 2)
    scenario, config = run.scenario, run.config_snapshot
    summary = [
        ("Election", scenario.election.name),
        ("District", scenario.district.name),
        ("Scenario", scenario.name),
        ("Dataset", f"Version {run.dataset.version}, checksum {run.dataset.checksum[:16]}"),
        ("Solver", f"{run.solver_type.value}, run {run.id}, {result.solver_status}"),
        ("Configuration", config.get("name", "")),
        (
            "Scope",
            "Whole district" if result.scope == ResultScope.FULL else "Subproblem only, not a district plan",
        ),
        ("Total cost (INR)", round(result.objective_total, 2)),
        ("Travel cost (INR)", round(result.distance_cost, 2)),
        ("Station cost (INR)", round(result.station_cost, 2)),
        ("Staff cost (INR)", round(result.staff_cost, 2)),
        ("EVM cost (INR)", round(result.evm_cost, 2)),
        ("Security cost (INR)", round(result.security_cost, 2)),
        ("Imbalance cost (INR)", round(result.imbalance_cost, 2)),
        ("Stations opened", result.stations_opened),
        ("Voters assigned", result.voters_assigned),
        ("Mean distance (km)", round(result.mean_distance_km, 2)),
        ("Longest distance (km)", f"{result.max_distance_km:.2f} of {config['max_distance_km']:g} allowed"),
        ("Constraint violations", len(result.violations)),
    ]
    return {"title": "Polling station allocation", "summary": summary, **plan}


def _comparison_data(db: Session, scenario: Scenario) -> dict:
    groups = results.comparison(db, scenario)
    if not groups:
        raise Conflict("This scenario has no finished runs to compare.")
    rows = [
        {
            **row,
            "instance": group["instance_checksum"][:10],
            "solver_type": row["solver_type"].value,
            "scope": row["scope"].value,
            "vs_classical_percent": None
            if row["vs_classical"] is None
            else round(100 * row["vs_classical"], 2),
            "mean_distance_km": None
            if row["mean_distance_km"] is None
            else round(row["mean_distance_km"], 2),
        }
        for group in groups
        for row in group["runs"]
    ]
    summary = [
        ("Election", scenario.election.name), ("District", scenario.district.name),
        ("Scenario", scenario.name),
        ("Runs", len(rows)), ("Distinct instances", len(groups)),
        ("Reading guide", "Costs are comparable only between runs with the same instance and scope."),
    ]  # fmt: skip
    return {"title": "Solver comparison", "summary": summary, "rows": rows}


def _csv(rows: list[list]) -> bytes:
    buffer = io.StringIO()
    csv.writer(buffer, lineterminator="\n").writerows([[spreadsheet_safe(v) for v in row] for row in rows])
    return buffer.getvalue().encode("utf-8-sig")


def _xlsx(sheets: dict[str, list[list]]) -> bytes:
    book = Workbook()
    book.remove(book.active)
    for title, rows in sheets.items():
        sheet = book.create_sheet(title)
        for row in rows:
            sheet.append([spreadsheet_safe(v) for v in row])
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="354255")
        sheet.freeze_panes = "A2"
        for n, column in enumerate(sheet.columns, start=1):
            width = max(len(str(c.value)) for c in column if c.value is not None) if sheet.max_row else 10
            sheet.column_dimensions[get_column_letter(n)].width = min(60, width + 3)
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def _pdf(title: str, summary: list[tuple], sections: list[tuple[str, list[list]]]) -> bytes:
    styles = getSampleStyleSheet()
    cell = styles["BodyText"].clone("cell", fontSize=8, leading=10)
    head = cell.clone("head", textColor=colors.white, fontName="Helvetica-Bold")

    def table(rows: list[list], header: bool) -> Table:
        def text(value) -> str:
            if value is None:
                return "-"
            if isinstance(value, bool):
                return "Yes" if value else "No"
            if isinstance(value, float):
                return f"{value:,.2f}"
            return escape(str(value))

        body = [
            [Paragraph(text(v), head if header and n == 0 else cell) for v in row]
            for n, row in enumerate(rows)
        ]
        widths = [55 * mm, 200 * mm] if not header else None
        style = [
            ("LINEBELOW", (0, 0), (-1, -1), 0.4, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PALE]),
        ]
        if header:
            style.append(("BACKGROUND", (0, 0), (-1, 0), SLATE))
        return Table(body, colWidths=widths, repeatRows=1 if header else 0, style=TableStyle(style))

    story = [
        Paragraph(escape(title), styles["Title"]),
        Paragraph(f"Q-ELMS report, generated {datetime.now(UTC):%d %b %Y %H:%M} UTC. {NOTICE}", cell),
        Spacer(1, 5 * mm),
        table([list(row) for row in summary], header=False),
    ]
    for heading, rows in sections:
        story += [Spacer(1, 6 * mm), Paragraph(heading, styles["Heading2"]), table(rows, header=True)]

    def footer(canvas, document):
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#6B7280"))
        canvas.drawRightString(landscape(A4)[0] - 15 * mm, 8 * mm, f"Page {document.page}")

    buffer = io.BytesIO()
    SimpleDocTemplate(
        buffer, pagesize=landscape(A4), leftMargin=15 * mm, rightMargin=15 * mm, topMargin=14 * mm,
        bottomMargin=16 * mm, title=title, author="Q-ELMS",
    ).build(story, onFirstPage=footer, onLaterPages=footer)  # fmt: skip
    return buffer.getvalue()


def _geojson(db: Session, run: OptimisationRun, data: dict) -> bytes:
    site = {s["id"]: s for s in data["stations"]}
    boundary = geography.district_geometry(db, run.scenario.district_id)["boundary"]
    features = [
        {"type": "Feature", "geometry": boundary,
         "properties": {"kind": "district", "name": run.scenario.district.name}}
    ]  # fmt: skip
    for s in data["stations"]:
        properties = {k: v for k, v in s.items() if k not in ("latitude", "longitude")}
        features.append(
            {"type": "Feature", "geometry": {"type": "Point", "coordinates": [s["longitude"], s["latitude"]]},
             "properties": {"kind": "station", **properties}}
        )  # fmt: skip
    for a in data["assignments"]:
        s = site[a["station_id"]]
        line = [[a["longitude"], a["latitude"]], [s["longitude"], s["latitude"]]]
        features.append(
            {"type": "Feature", "geometry": {"type": "LineString", "coordinates": line},
             "properties": {"kind": "assignment", "zone": a["zone_code"], "station": a["station_code"],
                            "voters": a["voters"], "distance_m": a["distance_m"]}}
        )  # fmt: skip
    return json.dumps({"type": "FeatureCollection", "features": features}).encode()


def _json(data: dict, **extra) -> bytes:
    body = {**data, "summary": dict(data["summary"]), "notice": NOTICE, **extra}
    return json.dumps(body, default=str, indent=2).encode()


def _check(kind: str, file_format: str) -> None:
    if file_format not in FORMATS[kind]:
        raise Unprocessable(f"The {kind} report is available as {', '.join(sorted(FORMATS[kind]))}.")


def allocation_report(db: Session, run: OptimisationRun, file_format: str) -> tuple[str, bytes]:
    _check("allocation", file_format)
    data = _allocation_data(db, run)
    stations, zones = _rows(STATION_COLUMNS, data["stations"]), _rows(ASSIGNMENT_COLUMNS, data["assignments"])
    if file_format == "csv":
        content = _csv(stations)
    elif file_format == "xlsx":
        summary = [["Item", "Value"], *map(list, data["summary"]), ["Notice", NOTICE]]
        content = _xlsx({"Summary": summary, "Stations": stations, "Assignments": zones})
    elif file_format == "geojson":
        content = _geojson(db, run, data)
    elif file_format == "json":
        content = _json(data, configuration=run.config_snapshot, resources=run.resource_snapshot,
                        instance_checksum=run.instance_checksum)  # fmt: skip
    else:
        # Coordinates are left out of the PDF, where the columns would not fit.
        sections = [("Stations and resources", [r[:-2] for r in stations]), ("Zone assignments", zones)]
        content = _pdf(data["title"], data["summary"], sections)
    return f"qelms-allocation-run-{run.id}.{file_format}", content


def comparison_report(db: Session, scenario: Scenario, file_format: str) -> tuple[str, bytes]:
    _check("comparison", file_format)
    data = _comparison_data(db, scenario)
    rows = _rows(COMPARISON_COLUMNS, data["rows"])
    if file_format == "csv":
        content = _csv(rows)
    elif file_format == "xlsx":
        summary = [["Item", "Value"], *map(list, data["summary"]), ["Notice", NOTICE]]
        content = _xlsx({"Summary": summary, "Runs": rows})
    elif file_format == "json":
        content = _json(data)
    else:
        content = _pdf(data["title"], data["summary"], [("Runs", rows)])
    return f"qelms-comparison-scenario-{scenario.id}.{file_format}", content
