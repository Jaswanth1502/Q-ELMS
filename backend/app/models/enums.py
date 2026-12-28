from enum import StrEnum


class RoleName(StrEnum):
    ADMIN = "admin"
    PLANNER = "planner"
    VIEWER = "viewer"


class ElectionStatus(StrEnum):
    PLANNING = "planning"
    SCHEDULED = "scheduled"
    COMPLETED = "completed"


class ScenarioStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"


class DatasetSource(StrEnum):
    SYNTHETIC = "synthetic"
    IMPORT = "import"
    COPY = "copy"


class ValidationStatus(StrEnum):
    PENDING = "pending"
    VALID = "valid"
    WARNING = "warning"
    INVALID = "invalid"


class AreaType(StrEnum):
    URBAN = "urban"
    RURAL = "rural"


class RiskLevel(StrEnum):
    NORMAL = "normal"
    HIGH = "high"


class ResourceType(StrEnum):
    STAFF = "staff"
    EVM = "evm"
    SECURITY = "security"


class SolverType(StrEnum):
    CLASSICAL = "classical"
    QUANTUM = "quantum"
    HYBRID = "hybrid"


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    INFEASIBLE = "infeasible"
    FAILED = "failed"
    CANCELLED = "cancelled"


FINISHED_STATUSES = (RunStatus.COMPLETED, RunStatus.INFEASIBLE, RunStatus.FAILED, RunStatus.CANCELLED)


class ResultScope(StrEnum):
    FULL = "full"
    SUBPROBLEM = "subproblem"
