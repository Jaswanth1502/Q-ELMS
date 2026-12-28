"""Alembic environment. The database URL comes from application settings unless -x url=... is given."""

from geoalchemy2 import alembic_helpers
from sqlalchemy import create_engine

from alembic import context
from app.core.config import get_settings
from app.models import Base


def include_object(obj, name, type_, reflected, compare_to):
    # Ignore tables that belong to PostGIS rather than to the application.
    if type_ == "table" and reflected and compare_to is None:
        return False
    return alembic_helpers.include_object(obj, name, type_, reflected, compare_to)


def run() -> None:
    url = context.get_x_argument(as_dictionary=True).get("url") or get_settings().database_url
    options = {
        "target_metadata": Base.metadata,
        "include_object": include_object,
        "render_item": alembic_helpers.render_item,
    }
    if context.is_offline_mode():
        context.configure(url=url, literal_binds=True, **options)
        with context.begin_transaction():
            context.run_migrations()
        return
    with create_engine(url).connect() as connection:
        context.configure(connection=connection, **options)
        with context.begin_transaction():
            context.run_migrations()


run()
