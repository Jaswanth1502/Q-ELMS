"""Request and response bodies."""

from datetime import date, datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.core.config import get_settings
from app.models.enums import (
    DatasetSource,
    ElectionStatus,
    ResultScope,
    RoleName,
    RunStatus,
    ScenarioStatus,
    SolverType,
    ValidationStatus,
)

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
Password = Annotated[str, StringConstraints(min_length=10, max_length=200)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Output(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# Authentication --------------------------------------------------------------------------


class LoginIn(Input):
    username: str = Field(max_length=60)
    password: str = Field(max_length=200)
    role: RoleName | None = Field(None, description="When given, sign-in needs an account with this role.")


class UserOut(Output):
    id: int
    username: str
    full_name: str
    role: RoleName
    requested_role: RoleName | None
    is_active: bool
    last_login_at: datetime | None

    @model_validator(mode="before")
    @classmethod
    def _flatten_role(cls, user):
        if isinstance(user, dict):
            return user
        return {**{k: getattr(user, k) for k in cls.model_fields if k != "role"}, "role": user.role.name}


class TokenOut(Output):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class AccountIn(Input):
    username: Annotated[str, StringConstraints(pattern=r"^[a-z0-9._-]{3,60}$")]
    full_name: Name
    password: Password


class SignUpIn(AccountIn):
    """People who sign up always start as viewers. A higher role is only a request to the administrators."""

    requested_role: RoleName = RoleName.VIEWER


class UserCreate(AccountIn):
    role: RoleName


class SignUpStatus(Output):
    enabled: bool


class UserUpdate(Input):
    full_name: Name | None = None
    password: Password | None = None
    role: RoleName | None = None
    is_active: bool | None = None


class AuditOut(Output):
    id: int
    created_at: datetime
    username: str | None
    action: str
    entity_type: str
    entity_id: int | None
    details: dict


# Planning --------------------------------------------------------------------------------


class ElectionIn(Input):
    name: Name
    election_type: Name
    polling_date: date
    status: ElectionStatus = ElectionStatus.PLANNING


class ElectionOut(Output):
    id: int
    name: str
    election_type: str
    polling_date: date
    status: ElectionStatus


class DistrictOut(Output):
    id: int
    code: str
    name: str
    state: str
    is_synthetic: bool


class ScenarioCreate(Input):
    election_id: int
    district_id: int
    name: Name
    description: str = Field(default="", max_length=2000)


class ScenarioUpdate(Input):
    name: Name | None = None
    description: str | None = Field(default=None, max_length=2000)
    status: ScenarioStatus | None = None


class DuplicateIn(Input):
    name: Name


class ScenarioOut(Output):
    id: int
    name: str
    description: str
    status: ScenarioStatus
    election: ElectionOut
    district: DistrictOut
    created_at: datetime
    updated_at: datetime
    dataset_id: int | None = None
    dataset_version: int | None = None
    validation_status: ValidationStatus | None = None
    zones: int = 0
    candidates: int = 0
    voters: int = 0
    runs: int = 0


# Datasets --------------------------------------------------------------------------------


class GenerateIn(Input):
    zone_count: int = Field(default=40, ge=2, le=300)
    candidate_count: int = Field(default=20, ge=1, le=100)
    mean_voters: int = Field(default=900, ge=50, le=3000)
    urban_share: float = Field(default=0.55, ge=0, le=1)
    high_risk_share: float = Field(default=0.2, ge=0, le=1)
    seed: int = Field(default=42, ge=0, le=2**31 - 1)
    label: str = Field(default="", max_length=120)


class DatasetOut(Output):
    id: int
    scenario_id: int
    version: int
    label: str
    source: DatasetSource
    seed: int | None
    parameters: dict
    checksum: str
    is_active: bool
    validation_status: ValidationStatus
    validation_report: list[dict]
    created_at: datetime
    zones: int = 0
    candidates: int = 0
    voters: int = 0
    capacity: int = 0
    runs: int = 0


# Resources -------------------------------------------------------------------------------


class InventoryIn(Input):
    category: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]
    total_units: int = Field(ge=0, le=1_000_000)
    unavailable_units: int = Field(default=0, ge=0, le=1_000_000)
    unit_cost: float = Field(ge=0, le=10_000_000)

    @model_validator(mode="after")
    def _consistent(self):
        if self.unavailable_units > self.total_units:
            raise ValueError("Unavailable units cannot exceed total units")
        return self


class InventoryOut(Output):
    id: int
    category: str
    total_units: int
    unavailable_units: int
    available_units: int
    unit_cost: float


class NormIn(Input):
    min_per_station: int = Field(ge=0, le=1000)
    voters_per_unit: int = Field(ge=1, le=100_000)
    max_per_station: int = Field(ge=1, le=1000)
    high_risk_extra: int = Field(default=0, ge=0, le=1000)

    @model_validator(mode="after")
    def _consistent(self):
        if self.max_per_station < self.min_per_station + self.high_risk_extra:
            raise ValueError("The station maximum must cover the minimum plus the high-risk extra")
        return self


class ResourceOut(Output):
    resource: str
    inventory: list[InventoryOut]
    norm: NormIn | None
    total: int
    available: int
    unit_cost: float
    minimum_needed: int


# Optimisation ----------------------------------------------------------------------------

Weight = Annotated[float, Field(ge=0, le=100)]


class ConfigurationIn(Input):
    name: Name
    weight_distance: Weight = 1.0
    weight_station: Weight = 1.0
    weight_staff: Weight = 1.0
    weight_evm: Weight = 1.0
    weight_security: Weight = 1.0
    weight_imbalance: Weight = 1.0
    cost_per_voter_km: float = Field(default=6.0, ge=0, le=1000)
    imbalance_cost_per_voter: float = Field(default=1.0, ge=0, le=1000)
    target_utilisation: float = Field(default=0.75, gt=0, le=1)
    max_distance_km: float = Field(default=10.0, gt=0, le=200)
    min_stations: int = Field(default=1, ge=1, le=100)
    max_stations: int | None = Field(default=None, ge=1, le=100)
    require_accessible: bool = False
    time_limit_seconds: float = Field(default=30.0, ge=1, le=600)
    relative_gap: float = Field(default=0.0, ge=0, le=0.5)
    random_seed: int = Field(default=42, ge=0, le=1_000_000_000)
    qaoa_layers: int = Field(default=2, ge=1, le=5)
    shots: int = Field(default=2048, ge=128, le=16384)
    max_qubits: int = Field(default=14, ge=6)
    optimiser_iterations: int = Field(default=60, ge=0, le=300)
    cvar_alpha: float = Field(default=0.25, gt=0, le=1)
    candidates_per_zone: int = Field(default=3, ge=2, le=5)
    refinement_rounds: int = Field(default=2, ge=0, le=5)

    @model_validator(mode="after")
    def _consistent(self):
        if self.max_stations is not None and self.max_stations < self.min_stations:
            raise ValueError("Maximum stations must be at least the minimum")
        limit = get_settings().max_qubits
        if self.max_qubits > limit:
            raise ValueError(f"This server simulates at most {limit} qubits")
        # The smallest subproblem needs a zone's assignment bits plus one bit per closed site.
        if self.max_qubits < 2 * self.candidates_per_zone:
            raise ValueError("The qubit limit must be at least twice the candidate sites per zone")
        return self


class ConfigurationOut(ConfigurationIn):
    model_config = ConfigDict(from_attributes=True, extra="ignore")
    id: int
    scenario_id: int
    updated_at: datetime


class RunIn(Input):
    solver_type: SolverType
    configuration_id: int
    focus_zone_id: int | None = None


class PreviewIn(Input):
    configuration_id: int
    focus_zone_id: int | None = None


class RunOut(Output):
    id: int
    scenario_id: int
    scenario_name: str
    dataset_id: int
    dataset_version: int
    configuration_id: int | None
    configuration_name: str
    solver_type: SolverType
    status: RunStatus
    progress: int
    stage: str
    message: str
    instance_checksum: str
    cancel_requested: bool
    created_by: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    scope: ResultScope | None = None
    is_feasible: bool | None = None
    objective_total: float | None = None
    stations_opened: int | None = None
    solve_seconds: float | None = None


class ResultOut(Output):
    scope: ResultScope
    solver_status: str
    is_feasible: bool
    objective_total: float | None
    distance_cost: float | None
    station_cost: float | None
    staff_cost: float | None
    evm_cost: float | None
    security_cost: float | None
    imbalance_cost: float | None
    best_bound: float | None
    relative_gap: float | None
    stations_opened: int
    voters_assigned: int
    mean_distance_km: float | None
    max_distance_km: float | None
    solve_seconds: float
    violations: list[dict]
    details: dict[str, Any]


class ExperimentOut(Output):
    id: int
    run_id: int
    sequence: int
    phase: str
    backend_name: str
    is_hardware: bool
    num_variables: int
    num_interactions: int
    circuit_depth: int
    two_qubit_gates: int
    qaoa_layers: int
    shots: int
    circuit_evaluations: int
    best_energy: float
    expected_energy: float
    ground_state_energy: float | None
    feasible_candidates: int
    distinct_samples: int
    feasible_shot_fraction: float
    random_feasible_fraction: float
    duration_seconds: float
    seed: int
    outcome: str


class ExperimentDetail(ExperimentOut):
    details: dict[str, Any]


class ReportOut(Output):
    id: int
    run_id: int | None
    report_type: str
    file_format: str
    filename: str
    size_bytes: int
    sha256: str
    created_at: datetime
    created_by: str | None


class Page[T](BaseModel):
    items: list[T]
    total: int
