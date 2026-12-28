"""real polling sites, voter places and electors by district

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from geoalchemy2 import Geography
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def _point() -> sa.Column:
    kind = Geography(geometry_type="POINT", srid=4326, spatial_index=False)
    return sa.Column("location", kind, nullable=False)


def _times() -> list[sa.Column]:
    return [
        sa.Column(name, sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False)
        for name in ("created_at", "updated_at")
    ]


def upgrade() -> None:
    op.add_column("districts", sa.Column("electors", sa.Integer(), nullable=True))
    op.create_table(
        "voter_places",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("district_id", sa.Integer(), sa.ForeignKey("districts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("from_gazetteer", sa.Boolean(), nullable=False),
        _point(),
        *_times(),
    )
    op.create_index("ix_voter_places_district_id", "voter_places", ["district_id"])
    op.create_table(
        "polling_sites",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("district_id", sa.Integer(), sa.ForeignKey("districts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("place_id", sa.Integer(), sa.ForeignKey("voter_places.id", ondelete="CASCADE"), nullable=False),
        sa.Column("constituency_number", sa.Integer(), nullable=True),
        sa.Column("constituency", sa.String(120), nullable=True),
        sa.Column("stations", postgresql.JSONB(), nullable=False),
        _point(),
        *_times(),
        sa.CheckConstraint(
            "(constituency_number IS NULL) = (stations = '[]'::jsonb)", name="official_has_stations"
        ),
    )
    for column in ("district_id", "place_id", "constituency_number"):
        op.create_index(f"ix_polling_sites_{column}", "polling_sites", [column])


def downgrade() -> None:
    op.drop_table("polling_sites")
    op.drop_table("voter_places")
    op.drop_column("districts", "electors")
