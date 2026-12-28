"""Migrations, constraints, isolation and spatial functions."""

import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError

from app.models import Base, DemandZone, OptimisationRun, ScenarioDataset, StaffInventory
from app.models.enums import SolverType
from app.repositories import geography
from app.services import datasets, resources
from optimisation.generator import GeneratorParams, haversine_m


def active(db, scenario):
    return db.scalar(
        select(ScenarioDataset).where(ScenarioDataset.scenario_id == scenario.id, ScenarioDataset.is_active)
    )


def test_migration_creates_every_model_table_and_spatial_indexes(engine):
    assert set(Base.metadata.tables) <= set(inspect(engine).get_table_names())
    with engine.connect() as c:
        gist = c.scalars(
            text(
                "SELECT indexname FROM pg_indexes WHERE indexdef LIKE '%USING gist%' "
                "AND schemaname = 'public'"
            )
        ).all()
    assert {"ix_districts_boundary", "ix_demand_zones_location", "ix_candidate_locations_location"} <= set(
        gist
    )


def test_generation_is_reproducible_and_versioned(db, make_scenario):
    scenario = make_scenario(seed=9)
    first = active(db, scenario)
    second = datasets.generate_version(db, scenario, GeneratorParams(zone_count=8, candidate_count=4), seed=9)
    third = datasets.generate_version(db, scenario, GeneratorParams(zone_count=8, candidate_count=4), seed=10)
    assert (first.version, second.version, third.version) == (1, 2, 3)
    assert first.checksum == second.checksum != third.checksum
    assert active(db, scenario).id == third.id


def test_only_one_active_version_is_possible(db, make_scenario):
    scenario = make_scenario()
    datasets.generate_version(db, scenario, GeneratorParams(zone_count=8, candidate_count=4), seed=1)
    with pytest.raises(IntegrityError), db.begin_nested():
        db.execute(text("UPDATE scenario_datasets SET is_active = true"))


def test_run_cannot_use_a_dataset_of_another_scenario(db, make_scenario):
    one, two = make_scenario("One"), make_scenario("Two")
    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(
            OptimisationRun(
                scenario_id=one.id,
                dataset_id=active(db, two).id,
                solver_type=SolverType.CLASSICAL,
                config_snapshot={},
                resource_snapshot={},
                instance_checksum="x",
            )
        )
        db.flush()


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE demand_zones SET voters = 0",
        "UPDATE candidate_locations SET capacity = -1",
        "UPDATE staff_inventories SET unavailable_units = total_units + 1",
        "UPDATE solver_configurations SET max_stations = 1, min_stations = 2",
        "UPDATE resource_norms SET max_per_station = 0",
        "UPDATE scenarios SET status = 'unknown'",
    ],
)
def test_check_constraints_reject_invalid_values(db, make_scenario, statement):
    make_scenario()
    with pytest.raises(IntegrityError), db.begin_nested():
        db.execute(text(statement))


def test_deleting_a_scenario_removes_its_data(db, make_scenario):
    scenario, other = make_scenario("Gone"), make_scenario("Kept")
    db.execute(text("DELETE FROM scenarios WHERE id = :id"), {"id": scenario.id})
    owners = db.scalars(select(ScenarioDataset.scenario_id).distinct()).all()
    assert owners == [other.id]
    assert db.scalars(select(StaffInventory.scenario_id).distinct()).all() == [other.id]


def test_postgis_distance_agrees_with_the_haversine_formula(db, make_scenario):
    dataset = active(db, make_scenario())
    matrix = geography.distance_matrix(db, dataset.id)
    assert len(matrix) == 8 * 4
    sites = geography.candidates_with_coordinates(db, dataset.id)
    for zone, zlat, zlon in geography.zones_with_coordinates(db, dataset.id):
        for site, slat, slon in sites:
            expected = haversine_m(zlat, zlon, slat, slon)
            assert matrix[zone.id, site.id] == pytest.approx(expected, rel=0.006, abs=2)


def test_generated_points_are_inside_the_district_and_valid(db, make_scenario):
    dataset = active(db, make_scenario(zones=40, candidates=16))
    assert geography.points_outside_district(db, dataset.id) == []
    assert dataset.validation_status == "valid", dataset.validation_report


def test_validation_reports_real_problems(db, make_scenario):
    dataset = active(db, make_scenario())
    db.execute(text("UPDATE demand_zones SET location = 'SRID=4326;POINT(0 0)' WHERE code = 'Z001'"))
    db.execute(text("UPDATE candidate_locations SET capacity = 1"))
    db.execute(text("UPDATE staff_inventories SET total_units = 0, unavailable_units = 0"))
    report = {r["check"]: r["status"] for r in datasets.validate(db, dataset).validation_report}
    assert report["Inside district boundary"] == "warning"
    assert report["Total capacity"] == report["Travel distance"] == report["Staff supply"] == "invalid"
    assert dataset.validation_status == "invalid"


def test_csv_import_round_trip_and_errors():
    good = b"code,name,latitude,longitude,voters,area_type\nZ1,Alpha,12.3,76.6,500,urban\n"
    rows = datasets.parse_csv(good, datasets.ZoneRow, "zones")
    assert rows[0].voters == 500
    for bad, words in [
        (b"code,name\nZ1,A\n", "missing columns"),
        (good + b"Z1,Beta,12.3,76.6,500,urban\n", "invalid values"),
        (good.replace(b"500", b"-5"), "invalid values"),
        (b"code,name,latitude,longitude,voters,area_type\n", "no data rows"),
        (b"\xff\xfe\x00", "not a readable"),
    ]:
        with pytest.raises(Exception, match=words):
            datasets.parse_csv(bad, datasets.ZoneRow, "zones")


def test_resource_summary_uses_weighted_cost_and_usable_units(db, make_scenario):
    scenario = make_scenario()
    db.query(StaffInventory).filter_by(scenario_id=scenario.id).delete()
    db.add_all(
        [
            StaffInventory(
                scenario_id=scenario.id, category="A", total_units=12, unavailable_units=2, unit_cost=100
            ),
            StaffInventory(
                scenario_id=scenario.id, category="B", total_units=30, unavailable_units=0, unit_cost=200
            ),
        ]
    )
    db.flush()
    staff = resources.summary(db, scenario.id)["staff"]
    assert (staff["available"], staff["total"], staff["unit_cost"]) == (40, 42, 175)


def test_zone_codes_are_unique_per_dataset(db, make_scenario):
    dataset = active(db, make_scenario())
    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(
            DemandZone(
                dataset_id=dataset.id,
                code="Z001",
                name="x",
                voters=1,
                area_type="urban",
                location=geography.point(12, 76),
            )
        )
        db.flush()
