"""All tables. Importing this package registers them on Base.metadata."""

from app.models.base import Base
from app.models.enums import *  # noqa: F403
from app.models.identity import AuditLog, Role, User
from app.models.optimisation import (
    EvmAllocation,
    OptimisationRun,
    PollingStation,
    QuantumExperiment,
    ReportExport,
    Result,
    SecurityAllocation,
    SolverConfiguration,
    StaffAllocation,
    VoterAssignment,
)
from app.models.planning import (
    CandidateLocation,
    DemandZone,
    District,
    Election,
    PollingSite,
    Scenario,
    ScenarioDataset,
    VoterPlace,
)
from app.models.resources import (
    INVENTORY_MODELS,
    EvmInventory,
    ResourceNorm,
    SecurityInventory,
    StaffInventory,
)

__all__ = [
    "INVENTORY_MODELS",
    "AuditLog",
    "Base",
    "CandidateLocation",
    "DemandZone",
    "District",
    "PollingSite",
    "VoterPlace",
    "Election",
    "EvmAllocation",
    "EvmInventory",
    "OptimisationRun",
    "PollingStation",
    "QuantumExperiment",
    "ReportExport",
    "ResourceNorm",
    "Result",
    "Role",
    "Scenario",
    "ScenarioDataset",
    "SecurityAllocation",
    "SecurityInventory",
    "SolverConfiguration",
    "StaffAllocation",
    "StaffInventory",
    "User",
    "VoterAssignment",
]
