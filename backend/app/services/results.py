"""Read models built from stored results: allocation plan, comparison, dashboard."""

from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    CandidateLocation,
    DemandZone,
    OptimisationRun,
    PollingStation,
    Scenario,
    VoterAssignment,
)
from app.models.enums import ResultScope, RunStatus, SolverType
from app.repositories import geography
from app.repositories import scenarios as listing
from app.schemas import ResultOut


def allocation(db: Session, run: OptimisationRun) -> dict:
    """Stations with resources, and one row per zone assignment, with coordinates."""
    if run.result is None or not run.result.is_feasible:
        return {"stations": [], "assignments": []}
    stations, assignments = [], []
    rows = db.execute(
        select(
            PollingStation,
            CandidateLocation,
            geography.latitude(CandidateLocation.location),
            geography.longitude(CandidateLocation.location),
        )
        .join(CandidateLocation, CandidateLocation.id == PollingStation.candidate_location_id)
        .where(PollingStation.result_id == run.result.id)
        .options(
            selectinload(PollingStation.staff),
            selectinload(PollingStation.evm),
            selectinload(PollingStation.security),
        )
        .order_by(CandidateLocation.code)
    )
    for station, site, lat, lon in rows:
        stations.append(
            {
                "id": station.id, "candidate_id": site.id, "code": site.code, "name": site.name,
                "building_type": site.building_type, "risk_level": site.risk_level,
                "is_accessible": site.is_accessible, "latitude": lat, "longitude": lon,
                "capacity": site.capacity, "assigned_voters": station.assigned_voters,
                "utilisation": station.utilisation, "staff": station.staff.quantity,
                "evm": station.evm.quantity, "security": station.security.quantity,
            }
        )  # fmt: skip
    rows = db.execute(
        select(
            VoterAssignment,
            DemandZone,
            CandidateLocation.code,
            geography.latitude(DemandZone.location),
            geography.longitude(DemandZone.location),
        )
        .join(DemandZone, DemandZone.id == VoterAssignment.demand_zone_id)
        .join(PollingStation, PollingStation.id == VoterAssignment.polling_station_id)
        .join(CandidateLocation, CandidateLocation.id == PollingStation.candidate_location_id)
        .where(VoterAssignment.result_id == run.result.id)
        .order_by(DemandZone.code)
    )
    for item, zone, station_code, lat, lon in rows:
        assignments.append(
            {
                "zone_id": zone.id, "zone_code": zone.code, "zone_name": zone.name, "voters": item.voters,
                "station_id": item.polling_station_id, "station_code": station_code,
                "distance_m": item.distance_m, "latitude": lat, "longitude": lon,
            }
        )  # fmt: skip
    return {"stations": stations, "assignments": assignments}


def comparison(db: Session, scenario: Scenario) -> list[dict]:
    """Finished runs grouped by identical instance. Only full-district results are ranked together."""
    runs = db.scalars(
        select(OptimisationRun)
        .where(
            OptimisationRun.scenario_id == scenario.id,
            OptimisationRun.status.in_([RunStatus.COMPLETED, RunStatus.INFEASIBLE]),
        )
        .options(selectinload(OptimisationRun.result), selectinload(OptimisationRun.dataset))
        .order_by(OptimisationRun.created_at.desc(), OptimisationRun.id.desc())
    )
    groups: dict[str, list[OptimisationRun]] = defaultdict(list)
    for run in runs:
        if run.result:
            groups[run.instance_checksum].append(run)

    output = []
    for checksum, members in groups.items():
        plans = [r for r in members if r.result.is_feasible and r.result.scope == ResultScope.FULL]
        baselines = [r for r in plans if r.solver_type == SolverType.CLASSICAL]
        baseline = min(baselines, key=lambda r: r.result.objective_total, default=None)
        rows = []
        for run in members:
            full = run.result.scope == ResultScope.FULL
            relative = None
            if baseline and full and run.result.is_feasible:
                relative = run.result.objective_total / baseline.result.objective_total - 1
            rows.append(
                {
                    "run_id": run.id,
                    "solver_type": run.solver_type,
                    "configuration_name": run.config_snapshot.get("name", ""),
                    "created_at": run.created_at,
                    "vs_classical": relative,
                    **ResultOut.model_validate(run.result).model_dump(exclude={"details", "violations"}),
                }
            )
        output.append(
            {
                "instance_checksum": checksum,
                "dataset_version": members[0].dataset.version,
                "max_distance_km": members[0].config_snapshot["max_distance_km"],
                "baseline_run_id": baseline.id if baseline else None,
                "baseline_proven_optimal": bool(baseline and baseline.result.solver_status == "optimal"),
                "runs": rows,
            }
        )
    return output


def dashboard(db: Session, scenario_id: int | None) -> dict:
    def counts(column) -> dict:
        return {key.value: n for key, n in db.execute(select(column, func.count()).group_by(column))}

    recent, _ = listing.list_runs(db, limit=6)
    items = listing.list_scenarios(db)
    selected = next((s for s in items if s.id == scenario_id), None)
    data = {
        "scenarios_by_status": counts(Scenario.status),
        "runs_by_status": counts(OptimisationRun.status),
        "runs_by_solver": counts(OptimisationRun.solver_type),
        "recent_runs": recent,
        "scenario": selected,
        "best_run": None,
        "result": None,
        "stations": [],
        "resource_use": [],
    }
    run = listing.best_full_run(db, selected.id) if selected else None
    if run:
        plan = allocation(db, run)
        data["best_run"] = listing.run_out(run)
        data["result"] = ResultOut.model_validate(run.result)
        data["stations"] = plan["stations"]
        data["resource_use"] = [
            {
                "resource": name,
                "used": sum(s[name] for s in plan["stations"]),
                "available": run.resource_snapshot[name]["available"],
            }
            for name in ("staff", "evm", "security")
        ]
    return data
