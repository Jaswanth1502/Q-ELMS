"""Fixtures. Database tests need PostgreSQL with PostGIS at TEST_DATABASE_URL.

Each test runs in a transaction that is rolled back, so tests do not see each other's data.
"""

import os

TEST_URL = os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://qelms:qelms@localhost:5432/qelms_test")
os.environ.update(
    DATABASE_URL=TEST_URL,
    JWT_SECRET="test-secret-that-is-long-enough-for-hs256",
    SEED_ADMIN_PASSWORD="admin-password",
    SEED_PLANNER_PASSWORD="planner-password",
    SEED_VIEWER_PASSWORD="viewer-password",
)

import pytest  # noqa: E402
from alembic.config import Config  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from alembic import command  # noqa: E402
from app.core.db import get_engine  # noqa: E402
from app.models import Election, Scenario  # noqa: E402
from app.seed import seed_users  # noqa: E402
from app.services.datasets import generate_version  # noqa: E402
from optimisation.generator import GeneratorParams, district_polygon  # noqa: E402

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(scope="session")
def engine():
    assert "test" in TEST_URL.rsplit("/", 1)[-1], "Refusing to reset a database that is not a test database"
    config = Config(os.path.join(BACKEND_DIR, "alembic.ini"))
    config.set_main_option("script_location", os.path.join(BACKEND_DIR, "alembic"))
    command.upgrade(config, "head")
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    return get_engine()


@pytest.fixture
def db(engine):
    with engine.connect() as connection:
        transaction = connection.begin()
        session = Session(connection, join_transaction_mode="create_savepoint", expire_on_commit=False)
        seed_users(session)
        session.commit()
        yield session
        session.close()
        transaction.rollback()


@pytest.fixture
def make_scenario(db):
    from datetime import date

    from app.models import District
    from app.repositories.geography import polygon

    election = Election(name="Test election", election_type="General", polling_date=date(2027, 1, 1))
    district = District(
        code="TST", name="Test district", state="Test", boundary=polygon(district_polygon(12.3, 76.65, 10, 1))
    )
    db.add_all([election, district])
    db.flush()

    def factory(name="Scenario", zones=8, candidates=4, seed=5, **params) -> Scenario:
        scenario = Scenario(election_id=election.id, district_id=district.id, name=name)
        db.add(scenario)
        db.flush()
        if zones:
            generate_version(
                db, scenario, GeneratorParams(zone_count=zones, candidate_count=candidates, **params), seed
            )
        db.commit()
        return scenario

    return factory


def _client(session_source):
    from fastapi.testclient import TestClient

    from app.core.db import get_db
    from app.main import create_app

    app = create_app()
    app.dependency_overrides[get_db] = session_source
    return TestClient(app, raise_server_exceptions=False)


class Api:
    """A signed-in HTTP client that checks status codes."""

    def __init__(self, client, username):
        self.client = client
        response = client.post(
            "/api/v1/auth/login", json={"username": username, "password": f"{username}-password"}
        )
        self.headers = {"Authorization": f"Bearer {response.json()['access_token']}"}

    def __call__(self, method, path, expect=200, **kwargs):
        response = self.client.request(method, f"/api/v1{path}", headers=self.headers, **kwargs)
        assert response.status_code == expect, (
            f"{method} {path}: {response.status_code} {response.text[:500]}"
        )
        if response.content and response.headers["content-type"].startswith("application/json"):
            return response.json()
        return response


@pytest.fixture
def client(db):
    def session():
        try:
            yield db
        finally:
            db.rollback()

    return _client(session)


@pytest.fixture
def api(client):
    return Api(client, "planner")


@pytest.fixture
def live(engine):
    """A client on committed data, for tests that involve the worker's own sessions."""
    from sqlalchemy import text

    from app.core.db import get_db, new_session
    from app.models import Base
    from app.seed import seed_demo

    tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
    with new_session() as session:
        seed_users(session)
        seed_demo(session)
        session.commit()
    yield Api(_client(get_db), "planner")
    with new_session() as session:
        session.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
        session.commit()
