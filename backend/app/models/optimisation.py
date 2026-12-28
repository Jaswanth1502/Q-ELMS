"""Solver configurations, runs, results, allocations and quantum experiments."""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, declared_attr, mapped_column, relationship

from app.models.base import Base, TimestampMixin, enum_column
from app.models.enums import ResultScope, RunStatus, SolverType
from app.models.identity import User
from app.models.planning import CandidateLocation, DemandZone, Scenario, ScenarioDataset


class SolverConfiguration(Base, TimestampMixin):
    __tablename__ = "solver_configurations"
    __table_args__ = (
        UniqueConstraint("scenario_id", "name"),
        UniqueConstraint("scenario_id", "id"),
        CheckConstraint("max_distance_km > 0", name="distance_positive"),
        CheckConstraint("min_stations >= 1", name="min_stations_positive"),
        CheckConstraint("max_stations IS NULL OR max_stations >= min_stations", name="station_range_valid"),
        CheckConstraint("target_utilisation > 0 AND target_utilisation <= 1", name="utilisation_valid"),
        CheckConstraint("cvar_alpha > 0 AND cvar_alpha <= 1", name="cvar_valid"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    scenario_id: Mapped[int] = mapped_column(ForeignKey("scenarios.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(120))

    # Objective
    weight_distance: Mapped[float] = mapped_column(default=1.0)
    weight_station: Mapped[float] = mapped_column(default=1.0)
    weight_staff: Mapped[float] = mapped_column(default=1.0)
    weight_evm: Mapped[float] = mapped_column(default=1.0)
    weight_security: Mapped[float] = mapped_column(default=1.0)
    weight_imbalance: Mapped[float] = mapped_column(default=1.0)
    cost_per_voter_km: Mapped[float] = mapped_column(default=6.0)
    imbalance_cost_per_voter: Mapped[float] = mapped_column(default=1.0)
    target_utilisation: Mapped[float] = mapped_column(default=0.75)

    # Constraints
    max_distance_km: Mapped[float] = mapped_column(default=10.0)
    min_stations: Mapped[int] = mapped_column(default=1)
    max_stations: Mapped[int | None]
    require_accessible: Mapped[bool] = mapped_column(default=False)

    # Classical solver
    time_limit_seconds: Mapped[float] = mapped_column(default=30.0)
    relative_gap: Mapped[float] = mapped_column(default=0.0)
    random_seed: Mapped[int] = mapped_column(default=42)

    # Quantum and hybrid solvers
    qaoa_layers: Mapped[int] = mapped_column(default=2)
    shots: Mapped[int] = mapped_column(default=2048)
    max_qubits: Mapped[int] = mapped_column(default=14)
    optimiser_iterations: Mapped[int] = mapped_column(default=60)
    cvar_alpha: Mapped[float] = mapped_column(default=0.25)
    candidates_per_zone: Mapped[int] = mapped_column(default=3)
    refinement_rounds: Mapped[int] = mapped_column(default=2)


class OptimisationRun(Base, TimestampMixin):
    """A queued or executed solver job. The row is also the queue entry."""

    __tablename__ = "optimisation_runs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["scenario_id", "dataset_id"],
            ["scenario_datasets.scenario_id", "scenario_datasets.id"],
            ondelete="CASCADE",
        ),
        UniqueConstraint("dataset_id", "id"),
        Index("ix_optimisation_runs_scenario_created", "scenario_id", "created_at"),
        Index("ix_optimisation_runs_status", "status"),
        CheckConstraint("progress >= 0 AND progress <= 100", name="progress_range"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    scenario_id: Mapped[int] = mapped_column(ForeignKey("scenarios.id", ondelete="CASCADE"))
    dataset_id: Mapped[int]
    # A configuration may be edited or deleted later, so the run keeps its own snapshot.
    configuration_id: Mapped[int | None] = mapped_column(
        ForeignKey("solver_configurations.id", ondelete="SET NULL"), index=True
    )
    solver_type: Mapped[SolverType] = mapped_column(enum_column(SolverType, "solver_type"))
    status: Mapped[RunStatus] = mapped_column(enum_column(RunStatus, "run_status"), default=RunStatus.QUEUED)
    progress: Mapped[int] = mapped_column(default=0)
    stage: Mapped[str] = mapped_column(String(120), default="Queued")
    message: Mapped[str] = mapped_column(Text, default="")
    config_snapshot: Mapped[dict] = mapped_column(JSONB)
    resource_snapshot: Mapped[dict] = mapped_column(JSONB)
    instance_checksum: Mapped[str] = mapped_column(String(64), index=True)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    cancel_requested: Mapped[bool] = mapped_column(default=False)
    attempts: Mapped[int] = mapped_column(default=0)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    scenario: Mapped[Scenario] = relationship(viewonly=True)
    dataset: Mapped[ScenarioDataset] = relationship(
        viewonly=True,
        primaryjoin=lambda: OptimisationRun.dataset_id == ScenarioDataset.id,
        foreign_keys=lambda: OptimisationRun.dataset_id,
    )
    created_by: Mapped[User | None] = relationship()
    result: Mapped["Result | None"] = relationship(
        back_populates="run",
        cascade="all, delete-orphan",
        passive_deletes=True,
        primaryjoin=lambda: OptimisationRun.id == Result.run_id,
        foreign_keys=lambda: Result.run_id,
    )
    experiments: Mapped[list["QuantumExperiment"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="QuantumExperiment.sequence"
    )


class Result(Base, TimestampMixin):
    __tablename__ = "results"
    __table_args__ = (
        ForeignKeyConstraint(
            ["dataset_id", "run_id"],
            ["optimisation_runs.dataset_id", "optimisation_runs.id"],
            ondelete="CASCADE",
        ),
        UniqueConstraint("run_id"),
        UniqueConstraint("dataset_id", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int]
    dataset_id: Mapped[int]
    scope: Mapped[ResultScope] = mapped_column(enum_column(ResultScope, "result_scope"))
    solver_status: Mapped[str] = mapped_column(String(60))
    is_feasible: Mapped[bool]
    # Costs are in rupees, after objective weights.
    objective_total: Mapped[float | None]
    distance_cost: Mapped[float | None]
    station_cost: Mapped[float | None]
    staff_cost: Mapped[float | None]
    evm_cost: Mapped[float | None]
    security_cost: Mapped[float | None]
    imbalance_cost: Mapped[float | None]
    best_bound: Mapped[float | None]
    relative_gap: Mapped[float | None]
    stations_opened: Mapped[int] = mapped_column(default=0)
    voters_assigned: Mapped[int] = mapped_column(default=0)
    mean_distance_km: Mapped[float | None]
    max_distance_km: Mapped[float | None]
    solve_seconds: Mapped[float]
    violations: Mapped[list] = mapped_column(JSONB, default=list)
    details: Mapped[dict] = mapped_column(JSONB, default=dict)

    run: Mapped[OptimisationRun] = relationship(
        back_populates="result",
        primaryjoin=lambda: OptimisationRun.id == Result.run_id,
        foreign_keys=lambda: Result.run_id,
    )
    stations: Mapped[list["PollingStation"]] = relationship(
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="PollingStation.id",
        primaryjoin=lambda: Result.id == PollingStation.result_id,
        foreign_keys=lambda: PollingStation.result_id,
    )


class PollingStation(Base, TimestampMixin):
    """A candidate location that a result opens."""

    __tablename__ = "polling_stations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["dataset_id", "result_id"], ["results.dataset_id", "results.id"], ondelete="CASCADE"
        ),
        ForeignKeyConstraint(
            ["dataset_id", "candidate_location_id"],
            ["candidate_locations.dataset_id", "candidate_locations.id"],
            ondelete="CASCADE",
        ),
        UniqueConstraint("result_id", "candidate_location_id"),
        UniqueConstraint("result_id", "id"),
        CheckConstraint("assigned_voters >= 0", name="load_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    result_id: Mapped[int]
    dataset_id: Mapped[int]
    candidate_location_id: Mapped[int] = mapped_column(index=True)
    assigned_voters: Mapped[int]
    utilisation: Mapped[float]

    candidate: Mapped[CandidateLocation] = relationship(
        viewonly=True,
        primaryjoin=lambda: PollingStation.candidate_location_id == CandidateLocation.id,
        foreign_keys=lambda: PollingStation.candidate_location_id,
    )
    assignments: Mapped[list["VoterAssignment"]] = relationship(
        cascade="all, delete-orphan",
        passive_deletes=True,
        primaryjoin=lambda: PollingStation.id == VoterAssignment.polling_station_id,
        foreign_keys=lambda: VoterAssignment.polling_station_id,
    )
    staff: Mapped["StaffAllocation"] = relationship(cascade="all, delete-orphan", passive_deletes=True)
    evm: Mapped["EvmAllocation"] = relationship(cascade="all, delete-orphan", passive_deletes=True)
    security: Mapped["SecurityAllocation"] = relationship(cascade="all, delete-orphan", passive_deletes=True)


class VoterAssignment(Base, TimestampMixin):
    __tablename__ = "voter_assignments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["result_id", "polling_station_id"],
            ["polling_stations.result_id", "polling_stations.id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "demand_zone_id"],
            ["demand_zones.dataset_id", "demand_zones.id"],
            ondelete="CASCADE",
        ),
        # Mirrors the "exactly one station per zone" constraint of the model.
        UniqueConstraint("result_id", "demand_zone_id"),
        Index("ix_voter_assignments_polling_station_id", "polling_station_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    result_id: Mapped[int]
    dataset_id: Mapped[int]
    polling_station_id: Mapped[int]
    demand_zone_id: Mapped[int] = mapped_column(index=True)
    voters: Mapped[int]
    distance_m: Mapped[int]

    zone: Mapped[DemandZone] = relationship(
        viewonly=True,
        primaryjoin=lambda: VoterAssignment.demand_zone_id == DemandZone.id,
        foreign_keys=lambda: VoterAssignment.demand_zone_id,
    )


class AllocationMixin(TimestampMixin):
    id: Mapped[int] = mapped_column(primary_key=True)
    quantity: Mapped[int]
    required_minimum: Mapped[int]

    @declared_attr
    def polling_station_id(cls) -> Mapped[int]:
        return mapped_column(ForeignKey("polling_stations.id", ondelete="CASCADE"), unique=True)

    @declared_attr.directive
    def __table_args__(cls):
        return (CheckConstraint("quantity >= 0 AND required_minimum >= 0", name="quantity_valid"),)


class StaffAllocation(AllocationMixin, Base):
    __tablename__ = "staff_allocations"


class EvmAllocation(AllocationMixin, Base):
    __tablename__ = "evm_allocations"


class SecurityAllocation(AllocationMixin, Base):
    __tablename__ = "security_allocations"


class QuantumExperiment(Base, TimestampMixin):
    """One QAOA execution on one subproblem."""

    __tablename__ = "quantum_experiments"
    __table_args__ = (UniqueConstraint("run_id", "sequence"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("optimisation_runs.id", ondelete="CASCADE"))
    sequence: Mapped[int]
    phase: Mapped[str] = mapped_column(String(40))
    backend_name: Mapped[str] = mapped_column(String(120))
    is_hardware: Mapped[bool] = mapped_column(default=False)
    num_variables: Mapped[int]
    num_interactions: Mapped[int]
    circuit_depth: Mapped[int]
    two_qubit_gates: Mapped[int]
    qaoa_layers: Mapped[int]
    shots: Mapped[int]
    circuit_evaluations: Mapped[int]
    best_energy: Mapped[float]
    expected_energy: Mapped[float]
    ground_state_energy: Mapped[float | None]
    feasible_candidates: Mapped[int]
    distinct_samples: Mapped[int]
    feasible_shot_fraction: Mapped[float]
    random_feasible_fraction: Mapped[float]
    duration_seconds: Mapped[float]
    seed: Mapped[int] = mapped_column(BigInteger)
    outcome: Mapped[str] = mapped_column(String(60))
    details: Mapped[dict] = mapped_column(JSONB, default=dict)


class ReportExport(Base, TimestampMixin):
    __tablename__ = "report_exports"

    id: Mapped[int] = mapped_column(primary_key=True)
    scenario_id: Mapped[int] = mapped_column(ForeignKey("scenarios.id", ondelete="CASCADE"), index=True)
    run_id: Mapped[int | None] = mapped_column(
        ForeignKey("optimisation_runs.id", ondelete="CASCADE"), index=True
    )
    report_type: Mapped[str] = mapped_column(String(40))
    file_format: Mapped[str] = mapped_column(String(10))
    filename: Mapped[str] = mapped_column(String(200))
    size_bytes: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    created_by: Mapped[User | None] = relationship()
