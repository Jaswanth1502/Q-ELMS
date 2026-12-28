"""Elections, districts, scenarios and their versioned datasets."""

from datetime import date

from geoalchemy2 import Geography, WKBElement
from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, enum_column
from app.models.enums import (
    AreaType,
    DatasetSource,
    ElectionStatus,
    RiskLevel,
    ScenarioStatus,
    ValidationStatus,
)


class Election(Base, TimestampMixin):
    __tablename__ = "elections"
    __table_args__ = (UniqueConstraint("name", "polling_date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    election_type: Mapped[str] = mapped_column(String(60))
    polling_date: Mapped[date] = mapped_column(Date)
    status: Mapped[ElectionStatus] = mapped_column(
        enum_column(ElectionStatus, "election_status"), default=ElectionStatus.PLANNING
    )


class District(Base, TimestampMixin):
    __tablename__ = "districts"
    __table_args__ = (Index("ix_districts_boundary", "boundary", postgresql_using="gist"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    state: Mapped[str] = mapped_column(String(120))
    is_synthetic: Mapped[bool] = mapped_column(default=True, server_default="true")
    boundary: Mapped[WKBElement] = mapped_column(Geography("POLYGON", srid=4326, spatial_index=False))
    electors: Mapped[int | None]  # From the electoral roll; only known for real districts.


class VoterPlace(Base, TimestampMixin):
    """A real village or town whose voters use the polling sites linked to it."""

    __tablename__ = "voter_places"

    id: Mapped[int] = mapped_column(primary_key=True)
    district_id: Mapped[int] = mapped_column(ForeignKey("districts.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    # False when no gazetteer entry was near and the position of the station itself is used.
    from_gazetteer: Mapped[bool]
    location: Mapped[WKBElement] = mapped_column(Geography("POINT", srid=4326, spatial_index=False))


class PollingSite(Base, TimestampMixin):
    """One building with its polling stations, or a town that stands in for an unpublished position."""

    __tablename__ = "polling_sites"
    __table_args__ = (
        CheckConstraint(
            "(constituency_number IS NULL) = (stations = '[]'::jsonb)", name="official_has_stations"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    district_id: Mapped[int] = mapped_column(ForeignKey("districts.id", ondelete="CASCADE"), index=True)
    place_id: Mapped[int] = mapped_column(ForeignKey("voter_places.id", ondelete="CASCADE"), index=True)
    constituency_number: Mapped[int | None] = mapped_column(index=True)
    constituency: Mapped[str | None] = mapped_column(String(120))
    stations: Mapped[list] = mapped_column(JSONB, default=list)  # [{"number": "12", "name": "..."}]
    location: Mapped[WKBElement] = mapped_column(Geography("POINT", srid=4326, spatial_index=False))


class Scenario(Base, TimestampMixin):
    __tablename__ = "scenarios"
    __table_args__ = (UniqueConstraint("election_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    election_id: Mapped[int] = mapped_column(ForeignKey("elections.id", ondelete="RESTRICT"), index=True)
    district_id: Mapped[int] = mapped_column(ForeignKey("districts.id", ondelete="RESTRICT"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    status: Mapped[ScenarioStatus] = mapped_column(
        enum_column(ScenarioStatus, "scenario_status"), default=ScenarioStatus.DRAFT
    )
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)

    election: Mapped[Election] = relationship(lazy="joined")
    district: Mapped[District] = relationship(lazy="joined")
    datasets: Mapped[list["ScenarioDataset"]] = relationship(
        back_populates="scenario", cascade="all, delete-orphan", passive_deletes=True
    )


class ScenarioDataset(Base, TimestampMixin):
    """One immutable version of a scenario's demand zones and candidate locations."""

    __tablename__ = "scenario_datasets"
    __table_args__ = (
        UniqueConstraint("scenario_id", "version"),
        # Target of the composite keys that keep runs inside their own scenario.
        UniqueConstraint("scenario_id", "id"),
        Index(
            "uq_scenario_datasets_one_active",
            "scenario_id",
            unique=True,
            postgresql_where=text("is_active"),
        ),
        CheckConstraint("version > 0", name="version_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    scenario_id: Mapped[int] = mapped_column(ForeignKey("scenarios.id", ondelete="CASCADE"))
    version: Mapped[int]
    label: Mapped[str] = mapped_column(String(120), default="", server_default="")
    source: Mapped[DatasetSource] = mapped_column(enum_column(DatasetSource, "dataset_source"))
    seed: Mapped[int | None]
    parameters: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")
    checksum: Mapped[str] = mapped_column(String(64))
    is_active: Mapped[bool] = mapped_column(default=False)
    validation_status: Mapped[ValidationStatus] = mapped_column(
        enum_column(ValidationStatus, "validation_status"), default=ValidationStatus.PENDING
    )
    validation_report: Mapped[list] = mapped_column(JSONB, default=list, server_default="[]")

    scenario: Mapped[Scenario] = relationship(back_populates="datasets")


class DemandZone(Base, TimestampMixin):
    __tablename__ = "demand_zones"
    __table_args__ = (
        UniqueConstraint("dataset_id", "code"),
        UniqueConstraint("dataset_id", "id"),
        CheckConstraint("voters > 0", name="voters_positive"),
        Index("ix_demand_zones_location", "location", postgresql_using="gist"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("scenario_datasets.id", ondelete="CASCADE"))
    code: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(120))
    voters: Mapped[int]
    area_type: Mapped[AreaType] = mapped_column(enum_column(AreaType, "area_type"))
    location: Mapped[WKBElement] = mapped_column(Geography("POINT", srid=4326, spatial_index=False))


class CandidateLocation(Base, TimestampMixin):
    __tablename__ = "candidate_locations"
    __table_args__ = (
        UniqueConstraint("dataset_id", "code"),
        UniqueConstraint("dataset_id", "id"),
        CheckConstraint("capacity > 0", name="capacity_positive"),
        CheckConstraint("operating_cost >= 0", name="cost_non_negative"),
        Index("ix_candidate_locations_location", "location", postgresql_using="gist"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("scenario_datasets.id", ondelete="CASCADE"))
    code: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(120))
    building_type: Mapped[str] = mapped_column(String(60))
    capacity: Mapped[int]
    operating_cost: Mapped[float] = mapped_column(Numeric(12, 2, asdecimal=False))
    is_accessible: Mapped[bool] = mapped_column(default=True)
    risk_level: Mapped[RiskLevel] = mapped_column(enum_column(RiskLevel, "risk_level"))
    location: Mapped[WKBElement] = mapped_column(Geography("POINT", srid=4326, spatial_index=False))
