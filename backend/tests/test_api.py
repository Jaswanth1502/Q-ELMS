"""Each API module: behaviour, validation and access control."""

import json

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.models import District, Election, PollingSite, User
from app.models.enums import RoleName
from app.primary_account import make_primary
from app.services import resources, states
from tests.conftest import Api

ZONES = (
    "code,name,latitude,longitude,voters,area_type\n"
    "Z1,Alpha,12.30,76.65,500,urban\nZ2,Beta,12.31,76.66,400,rural\n"
)
SITES = (
    "code,name,building_type,latitude,longitude,capacity,operating_cost,is_accessible,risk_level\n"
    "P1,School,School,12.30,76.65,1500,9000,true,normal\n"
)


@pytest.fixture
def scenario(make_scenario):
    return make_scenario()


# Authentication and access control -------------------------------------------------------


def test_login_failure_lockout_and_token_checks(client):
    def attempt(password):
        return client.post("/api/v1/auth/login", json={"username": "viewer", "password": password})

    assert client.post("/api/v1/auth/login", json={"username": "nobody", "password": "x"}).status_code == 401
    for _ in range(5):
        assert attempt("wrong").status_code == 401
    locked = attempt("viewer-password")
    assert locked.status_code == 401 and "Too many" in locked.json()["error"]["message"]
    assert client.get("/api/v1/scenarios").status_code == 401
    assert client.get("/api/v1/scenarios", headers={"Authorization": "Bearer junk"}).status_code == 401


def test_signup_creates_a_viewer_and_cannot_grant_a_role(client, monkeypatch):
    def signup(username="new.person", **extra):
        body = {"username": username, "full_name": "New Person", "password": "long-enough-1", **extra}
        return client.post("/api/v1/auth/signup", json=body)

    assert client.get("/api/v1/auth/signup").json() == {"enabled": True}
    assert signup(password="short").status_code == 422
    assert signup("Bad Name").status_code == 422
    assert signup(role="admin").status_code == 422
    assert signup(requested_role="planner").status_code == 422
    created = signup()
    assert created.status_code == 201 and created.json()["user"]["role"] == "viewer"
    headers = {"Authorization": f"Bearer {created.json()['access_token']}"}
    assert client.get("/api/v1/scenarios", headers=headers).status_code == 200
    assert client.get("/api/v1/users", headers=headers).status_code == 403
    assert client.post("/api/v1/scenarios", json={}, headers=headers).status_code == 403
    assert signup().status_code == 409
    assert created.json()["user"]["requested_role"] is None

    monkeypatch.setattr(get_settings(), "signups_per_hour", 1)
    assert signup("second.person").status_code == 429
    monkeypatch.setattr(get_settings(), "allow_signup", False)
    assert client.get("/api/v1/auth/signup").json() == {"enabled": False}
    assert signup("third.person").status_code == 403


def test_an_earlier_role_request_needs_an_administrator(client, db):
    admin = Api(client, "admin")
    account = {"username": "new.planner", "password": "long-enough-1"}

    def login(role):
        return client.post("/api/v1/auth/login", json={**account, "role": role})

    body = {**account, "full_name": "New Planner"}
    created = client.post("/api/v1/auth/signup", json=body).json()
    user, headers = created["user"], {"Authorization": f"Bearer {created['access_token']}"}
    db.get(User, user["id"]).requested_role = RoleName.PLANNER
    db.commit()
    assert client.post("/api/v1/scenarios", json={}, headers=headers).status_code == 403
    url = f"/api/v1/users/{user['id']}"
    assert client.patch(url, json={"role": "planner"}, headers=headers).status_code == 403
    refused = login("planner")
    assert refused.status_code == 403 and "not been approved" in refused.json()["error"]["message"]
    assert login("viewer").status_code == 200

    approved = admin("PATCH", f"/users/{user['id']}", json={"role": "planner"})
    assert (approved["role"], approved["requested_role"]) == ("planner", None)
    assert login("planner").status_code == 200
    assert client.post("/api/v1/scenarios", json={}, headers=headers).status_code == 422
    # A wrong password never reveals the role of an account.
    account["password"] = "wrong"
    assert login("admin").status_code == login("planner").status_code == 401


def test_the_primary_account_opens_every_role(client, db):
    def login(role, name="owner@example.org", password="long-enough-1"):
        body = {"username": name, "password": password, "role": role}
        return client.post("/api/v1/auth/login", json=body)

    account = {"username": "owner@example.org", "full_name": "Owner", "password": "long-enough-1"}
    assert client.post("/api/v1/auth/signup", json=account).status_code == 201
    assert login("admin").status_code == login("planner").status_code == 403
    user, generated = make_primary(db, " Owner@Example.org ")
    db.commit()
    assert generated is None and user.role.name == RoleName.ADMIN

    # The rights are those of the chosen role, also after the page is loaded again.
    for role, scenarios, users in (("admin", 422, 200), ("planner", 422, 403), ("viewer", 403, 403)):
        session = login(role).json()
        headers = {"Authorization": f"Bearer {session['access_token']}"}
        assert session["user"]["role"] == role
        assert client.get("/api/v1/auth/me", headers=headers).json()["role"] == role
        assert client.post("/api/v1/scenarios", json={}, headers=headers).status_code == scenarios
        assert client.get("/api/v1/users", headers=headers).status_code == users
    # An administrator session ends up with the rights of the account when those are reduced.
    admin_headers = {"Authorization": f"Bearer {login('admin').json()['access_token']}"}
    Api(client, "admin")("PATCH", f"/users/{user.id}", json={"role": "viewer"})
    assert client.get("/api/v1/users", headers=admin_headers).status_code == 403

    created, password = make_primary(db, "second@example.org")
    db.commit()
    assert login("planner", created.username, password).status_code == 200
    make_primary(db, created.username, "another-password")
    assert login("admin", created.username, password).status_code == 401
    assert login("admin", created.username, "another-password").status_code == 200
    with pytest.raises(ValueError):
        make_primary(db, "not a name")


def test_every_route_except_the_public_ones_needs_a_token(client):
    for path, methods in client.app.openapi()["paths"].items():
        for method in methods:
            if path in ("/api/v1/auth/login", "/api/v1/auth/signup", "/api/v1/health"):
                continue
            url = path.replace("{kind}", "zones" if "datasets" in path else "staff").replace(
                "{file_format}", "pdf"
            )
            for part in (
                "scenario",
                "dataset",
                "run",
                "election",
                "district",
                "configuration",
                "experiment",
                "user",
                "row",
            ):
                url = url.replace(f"{{{part}_id}}", "1")
            assert client.request(method, url, json={}).status_code == 401, (method, path)


def test_viewer_can_read_but_not_change(client, scenario):
    viewer = Api(client, "viewer")
    assert viewer("GET", "/auth/me")["role"] == "viewer"
    viewer("GET", f"/scenarios/{scenario.id}")
    body = {"election_id": scenario.election_id, "district_id": scenario.district_id, "name": "Nope"}
    viewer("POST", "/scenarios", 403, json=body)
    viewer("DELETE", f"/scenarios/{scenario.id}", 403)
    viewer("POST", f"/scenarios/{scenario.id}/datasets/generate", 403, json={})
    viewer(
        "POST",
        f"/scenarios/{scenario.id}/runs",
        403,
        json={"solver_type": "classical", "configuration_id": 1},
    )
    viewer("GET", "/users", 403)
    Api(client, "planner")("GET", "/audit-logs", 403)


def test_admin_manages_users_and_reads_the_audit_log(client):
    admin = Api(client, "admin")
    body = {"username": "asha", "full_name": "Asha K", "password": "asha-password", "role": "viewer"}
    user = admin("POST", "/users", 201, json=body)
    admin("POST", "/users", 409, json=body)
    admin("POST", "/users", 422, json={**body, "username": "b", "password": "short"})
    asha = Api(client, "asha")
    assert asha("GET", "/auth/me")["role"] == "viewer"
    assert admin("PATCH", f"/users/{user['id']}", json={"role": "planner"})["role"] == "planner"
    admin("PATCH", f"/users/{user['id']}", json={"is_active": False})
    asha("GET", "/auth/me", 401)
    me = admin("GET", "/auth/me")
    admin("PATCH", f"/users/{me['id']}", 409, json={"is_active": False})
    actions = [e["action"] for e in admin("GET", "/audit-logs")["items"]]
    assert {"user.create", "user.update", "user.login"} <= set(actions)
    assert "asha-password" not in str(admin("GET", "/audit-logs"))


# Planning --------------------------------------------------------------------------------


def test_elections_and_districts(api, db, scenario):
    body = {"name": "By-election", "election_type": "By-election", "polling_date": "2027-06-01"}
    election = api("POST", "/elections", 201, json=body)
    api("POST", "/elections", 409, json=body)
    api("POST", "/elections", 422, json={**body, "polling_date": "soon"})
    api("PUT", f"/elections/{election['id']}", json={**body, "status": "scheduled"})
    api("DELETE", f"/elections/{scenario.election_id}", 409)
    api("DELETE", f"/elections/{election['id']}", 204)
    assert db.get(Election, election["id"]) is None
    district = api("GET", f"/districts/{db.query(District).one().id}")
    assert district["boundary"]["type"] == "Polygon" and 200 < district["area_km2"] < 500
    api("GET", "/districts/999999", 404)


def test_scenario_lifecycle(api, scenario):
    body = {"election_id": scenario.election_id, "district_id": scenario.district_id, "name": "Plan B"}
    created = api("POST", "/scenarios", 201, json=body)
    assert created["dataset_id"] is None and created["status"] == "draft"
    api("POST", "/scenarios", 409, json=body)
    api("POST", "/scenarios", 404, json={**body, "name": "Plan C", "election_id": 999999})
    api("POST", "/scenarios", 422, json={**body, "name": " "})
    path = f"/scenarios/{created['id']}"
    api("PATCH", path, json={"status": "archived"})
    api("POST", f"{path}/datasets/generate", 409, json={})
    api("PATCH", path, 409, json={"name": "Other"})
    api("PATCH", path, json={"status": "active", "description": "Back"})
    assert [s["name"] for s in api("GET", "/scenarios?search=plan")] == ["Plan B"]
    assert api("GET", "/scenarios?search=%25") == []
    api("DELETE", path, 204)
    api("GET", path, 404)


def test_duplicate_copies_data_but_stays_independent(api, scenario):
    copy = api("POST", f"/scenarios/{scenario.id}/duplicate", 201, json={"name": "Copy"})
    original = api("GET", f"/scenarios/{scenario.id}")
    assert (copy["zones"], copy["voters"], copy["candidates"]) == (
        original["zones"], original["voters"], original["candidates"])  # fmt: skip
    first, second = (api("GET", f"/scenarios/{s}/datasets")[0] for s in (scenario.id, copy["id"]))
    assert first["checksum"] == second["checksum"] and first["id"] != second["id"]
    api(
        "POST",
        f"/scenarios/{copy['id']}/datasets/generate",
        201,
        json={"zone_count": 5, "candidate_count": 3},
    )
    assert api("GET", f"/scenarios/{scenario.id}")["zones"] == original["zones"]


# Datasets --------------------------------------------------------------------------------


def test_dataset_versions_and_records(api, scenario):
    path = f"/scenarios/{scenario.id}/datasets"
    made = api("POST", f"{path}/generate", 201, json={"zone_count": 12, "candidate_count": 6, "seed": 3})
    assert (made["version"], made["zones"], made["candidates"], made["is_active"]) == (2, 12, 6, True)
    api("POST", f"{path}/generate", 422, json={"zone_count": 100000})
    old = next(d for d in api("GET", path) if d["version"] == 1)
    assert not old["is_active"]
    assert len(api("GET", f"/datasets/{made['id']}/zones")) == 12
    assert api("GET", f"/datasets/{made['id']}/candidates")[0]["capacity"] > 0
    api("DELETE", f"/datasets/{made['id']}", 409)
    assert api("POST", f"/datasets/{old['id']}/activate")["is_active"]
    api("DELETE", f"/datasets/{made['id']}", 204)
    assert api("POST", f"/datasets/{old['id']}/validate")["validation_report"]


def test_dataset_import_and_export_round_trip(api, scenario):
    path = f"/scenarios/{scenario.id}/datasets/import"

    def files(zones=ZONES, sites=SITES):
        return {"zones": ("z.csv", zones), "candidates": ("c.csv", sites)}

    made = api("POST", path, 201, files=files(), data={"label": "Field survey"})
    assert (made["zones"], made["voters"], made["source"]) == (2, 900, "import")
    zones = api("GET", f"/datasets/{made['id']}/zones/csv").text
    sites = api("GET", f"/datasets/{made['id']}/candidates/csv").text
    again = api("POST", path, 201, files=files(zones, sites))
    assert again["checksum"] == made["checksum"]
    bad = api("POST", path, 422, files=files(ZONES.replace("500", "many")))
    assert "Line 2, voters" in bad["error"]["details"][0]
    assert len(api("GET", f"/scenarios/{scenario.id}/datasets")) == 3


# Geography and resources -----------------------------------------------------------------


def test_coverage_grows_with_the_radius(api, scenario):
    small = api("GET", f"/scenarios/{scenario.id}/coverage?radius_km=0.5")
    large = api("GET", f"/scenarios/{scenario.id}/coverage?radius_km=50")
    assert small["covered_share"] <= large["covered_share"] == 1
    assert len(large["zones"]) == 8 and large["uncovered_zones"] == 0
    api("GET", f"/scenarios/{scenario.id}/coverage?radius_km=-1", 422)


def test_resource_editing(api, scenario):
    path = f"/scenarios/{scenario.id}/resources"
    staff = next(r for r in api("GET", path) if r["resource"] == "staff")
    body = {"category": "Reserve", "total_units": 10, "unavailable_units": 2, "unit_cost": 500}
    row = api("POST", f"{path}/staff/inventory", 201, json=body)
    api("POST", f"{path}/staff/inventory", 409, json=body)
    api("POST", f"{path}/staff/inventory", 422, json={**body, "category": "Bad", "unavailable_units": 11})
    api("POST", f"{path}/drones/inventory", 422, json=body)
    api("PUT", f"{path}/staff/inventory/{row['id']}", json={**body, "total_units": 20})
    # The id belongs to the staff table, so it must not be reachable through another resource.
    api("PUT", f"{path}/evm/inventory/999999", 404, json=body)
    after = next(r for r in api("GET", path) if r["resource"] == "staff")
    assert after["available"] == staff["available"] + 18
    api("DELETE", f"{path}/staff/inventory/{row['id']}", 204)
    norm = {"min_per_station": 5, "voters_per_unit": 250, "max_per_station": 20, "high_risk_extra": 1}
    assert api("PUT", f"{path}/staff/norm", json=norm) == norm
    api("PUT", f"{path}/staff/norm", 422, json={**norm, "max_per_station": 5})


# Optimisation ----------------------------------------------------------------------------


def test_configuration_rules(api, scenario):
    path = f"/scenarios/{scenario.id}/configurations"
    default = api("GET", path)[0]
    api("DELETE", f"{path}/{default['id']}", 409)
    made = api("POST", path, 201, json={"name": "Short trips", "weight_distance": 3})
    api("POST", path, 409, json={"name": "Short trips"})
    for bad in ({"max_stations": 1, "min_stations": 3}, {"max_qubits": 25}, {"shots": 1}, {"unknown": 1},
                {"max_qubits": 6, "candidates_per_zone": 4}):  # fmt: skip
        api("POST", path, 422, json={"name": "Bad", **bad})
    api("PUT", f"{path}/{made['id']}", json={"name": "Short trips", "max_distance_km": 6})
    api("DELETE", f"{path}/{made['id']}", 204)


def test_precheck_and_quantum_preview(api, scenario):
    path = f"/scenarios/{scenario.id}"
    config = api("GET", f"{path}/configurations")[0]
    check = api("POST", f"{path}/precheck", json={"configuration_id": config["id"]})
    assert check["zones"] == 8 and check["permitted_pairs"] <= check["all_pairs"] == 32
    preview = api("POST", f"{path}/quantum/preview", json={"configuration_id": config["id"]})
    assert preview["scope"] == "subproblem" and preview["num_variables"] <= config["max_qubits"]
    zone = api("GET", f"/datasets/{api('GET', path)['dataset_id']}/zones")[3]
    body = {"configuration_id": config["id"], "focus_zone_id": zone["id"]}
    assert zone["id"] in api("POST", f"{path}/quantum/preview", json=body)["zone_ids"]
    api("POST", f"{path}/quantum/preview", 422, json={**body, "focus_zone_id": 999999})
    strict = api("POST", f"{path}/configurations", 201, json={"name": "Strict", "max_distance_km": 0.001})
    assert api("POST", f"{path}/precheck", json={"configuration_id": strict["id"]})["problems"]


def test_run_creation_rules_and_cancelling_a_queued_run(api, scenario, make_scenario):
    path = f"/scenarios/{scenario.id}"
    config = api("GET", f"{path}/configurations")[0]["id"]
    other = make_scenario("Other")
    foreign = api("GET", f"/scenarios/{other.id}/configurations")[0]["id"]
    api("POST", f"{path}/runs", 404, json={"solver_type": "classical", "configuration_id": foreign})
    api("POST", f"{path}/runs", 422, json={"solver_type": "magic", "configuration_id": config})
    run = api("POST", f"{path}/runs", 202, json={"solver_type": "classical", "configuration_id": config})
    assert run["status"] == "queued"
    api("DELETE", f"/runs/{run['id']}", 409)
    api("DELETE", path, 409)
    assert api("POST", f"/runs/{run['id']}/cancel")["status"] == "cancelled"
    api("POST", f"/runs/{run['id']}/cancel", 409)
    api("GET", f"/runs/{run['id']}/result", 404)
    api("POST", f"/runs/{run['id']}/reports/pdf", 409)
    assert api("GET", f"/runs?scenario_id={scenario.id}")["total"] == 1
    # The dataset now has a run, so its version cannot be deleted.
    used = api("GET", path)["dataset_id"]
    api("POST", f"{path}/datasets/generate", 201, json={"zone_count": 5, "candidate_count": 3})
    api("DELETE", f"/datasets/{used}", 409)


def test_scenario_without_data_gives_clear_errors(api, make_scenario):
    empty = make_scenario("Empty", zones=0)
    api("GET", f"/scenarios/{empty.id}/coverage", 404)
    api("POST", f"/scenarios/{empty.id}/reports/pdf", 409)
    assert api("GET", f"/scenarios/{empty.id}/comparison") == []
    assert api("GET", f"/dashboard?scenario_id={empty.id}")["result"] is None


def test_error_shape(api):
    error = api("GET", "/runs/999999", 404)["error"]
    assert error == {"code": "not_found", "message": "Run not found.", "details": None}


# Real polling stations ---------------------------------------------------------------------


@pytest.fixture
def small_state(db, tmp_path):
    """A two-district state in the format of app/data, loaded next to the real figures of Andhra Pradesh."""

    def square(west):
        return [[west, 16.0], [west + 1, 16.0], [west + 1, 17.0], [west, 17.0], [west, 16.0]]

    districts = [{"name": n, "electors": 5000, "boundary": square(w)} for n, w in (("One", 80), ("Two", 81))]
    (tmp_path / "state.json").write_text(json.dumps({"state": "Andhra Pradesh", "districts": districts}))
    (tmp_path / "places.csv").write_text(
        "id,name,district,latitude,longitude,source\n1,Alpha,One,16.5,80.5,gazetteer\n"
        "2,Beta,One,16.52,80.52,station\n3,Gamma,Two,16.5,81.5,gazetteer\n"
    )
    (tmp_path / "stations.csv").write_text(
        "constituency_number,constituency,station,name,district,latitude,longitude,place\n"
        "7,North,1,School A,One,16.501,80.501,1\n7,North,2,School A,One,16.501,80.501,1\n"
        "7,North,3,Hall B,One,16.52,80.52,2\n7,North,4,Hall C,One,16.53,80.53,2\n,,,,Two,16.5,81.5,3\n"
    )
    assert states.load(db, tmp_path)
    assert not states.load(db, tmp_path)
    db.commit()


def test_polling_map_separates_published_positions_from_stand_ins(api, small_state):
    board = api("GET", "/states/Andhra Pradesh/polling-map")
    assert board["voters_per_station"] == round(37810059 / 50330) == 751
    one, two = board["districts"]
    assert (one["stations"], one["sites"], one["stand_ins"], one["zones"]) == (4, 3, 0, 2)
    assert (two["stations"], two["stand_ins"], two["electors"]) == (0, 1, 5000)
    assert sorted(s[4] for s in board["sites"]) == [0, 1, 1, 2]
    assert [(z[4], z[5], z[6]) for z in board["zones"]] == [("Alpha", 2, 1), ("Beta", 2, 0), ("Gamma", 0, 1)]
    assert [(c["number"], c["sites"], c["district_id"]) for c in board["constituencies"]] == [
        (7, 3, one["id"])
    ]
    site = api("GET", f"/polling-sites/{board['sites'][0][0]}")
    assert site["place"] == "Alpha" and [s["number"] for s in site["stations"]] == ["1", "2"]
    api("GET", "/polling-sites/999999999", 404)
    api("GET", "/states/Atlantis/polling-map", 404)


def test_a_constituency_becomes_a_scenario_with_its_real_sites(api, client, scenario, small_state):
    path = "/states/Andhra Pradesh/constituencies/7/scenario"
    body = {"election_id": scenario.election_id, "name": "North plan"}
    made = api("POST", path, 201, json=body)
    assert (made["zones"], made["candidates"], made["voters"]) == (3, 3, 4 * 751)
    assert made["district"]["name"] == "One" and not made["district"]["is_synthetic"]
    sites = api("GET", f"/datasets/{made['dataset_id']}/candidates")
    assert [s["capacity"] for s in sites] == [2400, 1200, 1200]
    zones = api("GET", f"/datasets/{made['dataset_id']}/zones")
    # Alpha has one site, so its voters are at the village; Beta is split between its two sites.
    assert [(z["latitude"], z["longitude"]) for z in zones] == [(16.5, 80.5), (16.52, 80.52), (16.53, 80.53)]
    api("POST", path, 409, json=body)
    api("POST", path.replace("/7/", "/8/"), 404, json={**body, "name": "Other"})
    api("POST", path, 404, json={**body, "election_id": 999999})
    Api(client, "viewer")("POST", path, 403, json=body)


def test_a_building_with_many_stations_can_be_served_at_full_capacity(api, db, scenario, small_state):
    site = db.scalar(select(PollingSite).order_by(PollingSite.id))
    site.stations = [{"number": str(n), "name": "School A"} for n in range(1, 21)]
    db.commit()
    body = {"election_id": scenario.election_id, "name": "Crowded"}
    made = api("POST", "/states/Andhra Pradesh/constituencies/7/scenario", 201, json=body)
    limits = {kind.value: norm.max_per_station for kind, norm in resources.norms(db, made["id"]).items()}
    assert limits == {"staff": 80, "evm": 20, "security": 18}
