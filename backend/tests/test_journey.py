"""The complete journey through API, worker and database, with committed data."""

import csv
import io
import json
import zipfile
from datetime import UTC, datetime, timedelta

import pytest

from app.core.db import new_session
from app.jobs import worker
from app.models import OptimisationRun
from app.models.enums import RunStatus

FAST = {"name": "Fast", "optimiser_iterations": 10, "qaoa_layers": 1, "shots": 1024, "max_qubits": 12,
        "refinement_rounds": 1, "time_limit_seconds": 20, "max_distance_km": 10}  # fmt: skip


@pytest.fixture
def pilot(live):
    scenario = next(s for s in live("GET", "/scenarios") if s["name"] == "Compact pilot")
    config = live("POST", f"/scenarios/{scenario['id']}/configurations", 201, json=FAST)
    return scenario["id"], config["id"]


def solve(api, scenario, config, solver):
    body = {"solver_type": solver, "configuration_id": config}
    run = api("POST", f"/scenarios/{scenario}/runs", 202, json=body)
    assert worker.run_pending() and not worker.run_pending()
    return api("GET", f"/runs/{run['id']}")


def test_three_solvers_compare_and_report(live, pilot):
    scenario, config = pilot
    runs = {s: solve(live, scenario, config, s) for s in ("classical", "quantum", "hybrid")}
    for run in runs.values():
        assert (run["status"], run["progress"]) == ("completed", 100), run["message"]
    assert len({r["instance_checksum"] for r in runs.values()}) == 1

    # Classical: optimal, complete, and consistent with the stored plan.
    exact = live("GET", f"/runs/{runs['classical']['id']}/result")
    assert exact["solver_status"] == "optimal" and exact["violations"] == []
    parts = [exact[f"{p}_cost"] for p in ("distance", "station", "staff", "evm", "security", "imbalance")]
    assert sum(parts) == pytest.approx(exact["objective_total"])
    plan = live("GET", f"/runs/{runs['classical']['id']}/allocation")
    zones = live("GET", f"/datasets/{plan['dataset_id']}/zones")
    assert sorted(a["zone_id"] for a in plan["assignments"]) == [z["id"] for z in zones]
    for station in plan["stations"]:
        load = sum(a["voters"] for a in plan["assignments"] if a["station_id"] == station["id"])
        assert load == station["assigned_voters"] <= station["capacity"]

    # Quantum: a clearly marked subproblem with circuit metrics.
    quantum = live("GET", f"/runs/{runs['quantum']['id']}/result")
    assert quantum["scope"] == "subproblem" and quantum["voters_assigned"] < exact["voters_assigned"]
    (experiment,) = live("GET", f"/runs/{runs['quantum']['id']}/experiments")
    assert experiment["is_hardware"] is False and experiment["circuit_depth"] > 0
    detail = live("GET", f"/experiments/{experiment['id']}")["details"]
    assert len(detail["variables"]) == experiment["num_variables"]
    assert quantum["objective_total"] == pytest.approx(detail["best_candidate_cost"])

    # Hybrid: complete, validated, never cheaper than the proven optimum.
    hybrid = live("GET", f"/runs/{runs['hybrid']['id']}/result")
    assert hybrid["scope"] == "full" and hybrid["voters_assigned"] == exact["voters_assigned"]
    assert hybrid["objective_total"] >= exact["objective_total"] - 0.01
    assert len(live("GET", f"/runs/{runs['hybrid']['id']}/experiments")) == hybrid["details"]["subproblems"]

    (group,) = live("GET", f"/scenarios/{scenario}/comparison")
    relative = {r["solver_type"]: r["vs_classical"] for r in group["runs"]}
    assert group["baseline_proven_optimal"] and relative["classical"] == 0
    assert relative["hybrid"] >= 0 and relative["quantum"] is None

    board = live("GET", f"/dashboard?scenario_id={scenario}")
    assert board["best_run"]["objective_total"] == exact["objective_total"]
    assert all(0 < r["used"] <= r["available"] for r in board["resource_use"])

    # Reports
    path = f"/runs/{runs['classical']['id']}/reports"
    assert live("POST", f"{path}/pdf").content.startswith(b"%PDF")
    rows = list(csv.DictReader(io.StringIO(live("POST", f"{path}/csv").content.decode("utf-8-sig"))))
    assert sum(int(r["Voters"]) for r in rows) == exact["voters_assigned"]
    assert zipfile.is_zipfile(io.BytesIO(live("POST", f"{path}/xlsx").content))
    geo = json.loads(live("POST", f"{path}/geojson").content)
    assert len(geo["features"]) == 1 + len(plan["stations"]) + len(plan["assignments"])
    assert live("POST", f"{path}/json")["summary"]["Constraint violations"] == 0
    for kind in ("pdf", "xlsx", "csv", "json"):
        live("POST", f"/scenarios/{scenario}/reports/{kind}")
    assert len(live("GET", f"/scenarios/{scenario}/reports")) == 9


def test_infeasible_configuration_is_reported_by_every_solver(live, pilot):
    scenario, _ = pilot
    strict = live("POST", f"/scenarios/{scenario}/configurations", 201,
                  json={**FAST, "name": "Impossible", "max_distance_km": 0.01})["id"]  # fmt: skip
    for solver in ("classical", "quantum", "hybrid"):
        run = solve(live, scenario, strict, solver)
        assert run["status"] == "infeasible" and "Zone Z001 " in run["message"]
        assert "within 10 m" in run["message"]
        result = live("GET", f"/runs/{run['id']}/result")
        assert not result["is_feasible"] and result["objective_total"] is None and result["violations"]
        assert live("GET", f"/runs/{run['id']}/allocation")["stations"] == []
        live("POST", f"/runs/{run['id']}/reports/pdf", 409)


def test_run_keeps_its_snapshot_when_resources_change_later(live, pilot):
    scenario, config = pilot
    first = live(
        "POST",
        f"/scenarios/{scenario}/runs",
        202,
        json={"solver_type": "classical", "configuration_id": config},
    )
    norm = {"min_per_station": 4, "voters_per_unit": 270, "max_per_station": 40, "high_risk_extra": 0}
    live("PUT", f"/scenarios/{scenario}/resources/staff/norm", json=norm)
    second = live(
        "POST",
        f"/scenarios/{scenario}/runs",
        202,
        json={"solver_type": "classical", "configuration_id": config},
    )
    assert first["instance_checksum"] != second["instance_checksum"]
    while worker.run_pending():
        pass
    done = [live("GET", f"/runs/{r['id']}") for r in (first, second)]
    assert [r["status"] for r in done] == ["completed", "completed"]
    assert done[0]["objective_total"] < done[1]["objective_total"]
    assert len(live("GET", f"/scenarios/{scenario}/comparison")) == 2


def test_running_job_can_be_cancelled(live, monkeypatch):
    monkeypatch.setattr(worker, "HEARTBEAT_SECONDS", 0.1)
    scenario = next(s for s in live("GET", "/scenarios") if s["name"] == "Large district plan")["id"]
    config = live("GET", f"/scenarios/{scenario}/configurations")[0]["id"]
    run = live(
        "POST", f"/scenarios/{scenario}/runs", 202, json={"solver_type": "hybrid", "configuration_id": config}
    )
    with new_session() as db:
        assert worker.claim_next(db) == run["id"]
    assert live("POST", f"/runs/{run['id']}/cancel")["cancel_requested"]
    worker.process(run["id"])
    assert live("GET", f"/runs/{run['id']}")["status"] == "cancelled"


def test_worker_recovers_abandoned_runs_and_survives_solver_errors(live, pilot, monkeypatch):
    scenario, config = pilot
    body = {"solver_type": "classical", "configuration_id": config}
    run_id = live("POST", f"/scenarios/{scenario}/runs", 202, json=body)["id"]

    def abandon():
        with new_session() as db:
            assert worker.claim_next(db) == run_id
            db.get(OptimisationRun, run_id).heartbeat_at = datetime.now(UTC) - timedelta(hours=1)
            db.commit()
            worker.recover_stale_runs(db)
            db.expire_all()
            return db.get(OptimisationRun, run_id).status

    assert abandon() == RunStatus.QUEUED
    assert abandon() == RunStatus.FAILED

    def explode(*_):
        raise RuntimeError("secret detail")

    monkeypatch.setattr(worker, "execute", explode)
    failed = solve(live, scenario, config, "classical")
    assert failed["status"] == "failed" and "secret" not in failed["message"]


def test_two_workers_never_claim_the_same_run(live, pilot):
    scenario, config = pilot
    ids = {
        live(
            "POST",
            f"/scenarios/{scenario}/runs",
            202,
            json={"solver_type": "classical", "configuration_id": config},
        )["id"]
        for _ in range(2)
    }
    with new_session() as one, new_session() as two:
        from sqlalchemy import select

        locked = one.scalar(select(OptimisationRun).order_by(OptimisationRun.id).with_for_update().limit(1))
        assert worker.claim_next(two) in ids - {locked.id}
        one.rollback()
