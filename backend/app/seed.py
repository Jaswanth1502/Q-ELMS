"""Load roles, accounts and synthetic demonstration data. Safe to run repeatedly.

Usage: python -m app.seed
"""

import secrets
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import new_session
from app.core.security import hash_password
from app.models import District, Election, Role, Scenario, User
from app.models.enums import ElectionStatus, RoleName, ScenarioStatus
from app.repositories.geography import polygon
from app.services import states
from app.services.datasets import generate_version
from optimisation.generator import GeneratorParams, district_polygon

ROLES = {
    RoleName.ADMIN: "Full access, including user accounts and the audit log",
    RoleName.PLANNER: "Creates scenarios, datasets, configurations and runs",
    RoleName.VIEWER: "Reads all data and exports reports",
}
ELECTION = "Synthetic General Election 2027"
# Fictional districts placed at real coordinates.
DISTRICTS = [
    ("SYN-KAV", "Kaveri Central (synthetic)", "Karnataka", 12.30, 76.65, 13, 11),
    ("SYN-GOD", "Godavari East (synthetic)", "Andhra Pradesh", 17.00, 81.80, 16, 22),
    ("SYN-SAB", "Sabarmati North (synthetic)", "Gujarat", 23.22, 72.65, 11, 33),
]
SCENARIOS = [
    (
        "Baseline district plan",
        "SYN-KAV",
        "Reference allocation for the full synthetic district.",
        GeneratorParams(zone_count=40, candidate_count=20),
        2026,
    ),
    (
        "Large district plan",
        "SYN-GOD",
        "Larger instance for solver comparison.",
        GeneratorParams(zone_count=80, candidate_count=30),
        2027,
    ),
    (
        "Compact pilot",
        "SYN-SAB",
        "Small enough to compare the solvers in detail.",
        GeneratorParams(zone_count=10, candidate_count=5),
        2028,
    ),
]


def seed_roles(db: Session) -> dict[RoleName, Role]:
    roles = {r.name: r for r in db.scalars(select(Role))}
    for name, description in ROLES.items():
        if name not in roles:
            roles[name] = Role(name=name, description=description)
            db.add(roles[name])
    db.flush()
    return roles


def seed_users(db: Session) -> None:
    settings, roles = get_settings(), seed_roles(db)
    for role, full_name, password in (
        (RoleName.ADMIN, "System Administrator", settings.seed_admin_password),
        (RoleName.PLANNER, "District Planner", settings.seed_planner_password),
        (RoleName.VIEWER, "Election Observer", settings.seed_viewer_password),
    ):
        if db.scalar(select(User.id).where(User.username == role.value)):
            continue
        if not password:
            password = secrets.token_urlsafe(12)
            print(f"Generated password for '{role.value}': {password}  (shown once)")
        db.add(
            User(
                username=role.value,
                full_name=full_name,
                password_hash=hash_password(password),
                role_id=roles[role].id,
            )
        )
    db.flush()


def seed_demo(db: Session) -> None:
    if db.scalar(select(Election.id).limit(1)):
        return
    election = Election(
        name=ELECTION,
        election_type="General",
        polling_date=date(2027, 4, 18),
        status=ElectionStatus.PLANNING,
    )
    db.add(election)
    districts = {}
    for code, name, state, lat, lon, radius, shape_seed in DISTRICTS:
        districts[code] = District(
            code=code,
            name=name,
            state=state,
            boundary=polygon(district_polygon(lat, lon, radius, shape_seed)),
        )
        db.add(districts[code])
    db.flush()
    for name, code, description, params, seed in SCENARIOS:
        scenario = Scenario(
            election_id=election.id,
            district_id=districts[code].id,
            name=name,
            description=description,
            status=ScenarioStatus.ACTIVE,
        )
        db.add(scenario)
        db.flush()
        dataset = generate_version(db, scenario, params, seed, label="Initial synthetic data")
        print(f"{name}: dataset v{dataset.version} is {dataset.validation_status.value}")


def seed_states(db: Session) -> None:
    """Real districts and polling stations. Also added to installations that were seeded earlier."""
    for folder in states.load_all(db):
        print(f"Loaded polling stations: {folder}")
        # An older installation may have renamed or replaced the sample election.
        election = db.scalar(select(Election).order_by(Election.name != ELECTION, Election.id).limit(1))
        if folder == "andhra_pradesh" and election:
            states.plan_constituency(
                db, "Andhra Pradesh", 80, election.id, "Vijayawada Central, real stations"
            )


def main() -> None:
    with new_session() as db:
        seed_users(db)
        seed_demo(db)
        seed_states(db)
        db.commit()
    print("Seed complete")


if __name__ == "__main__":
    main()
