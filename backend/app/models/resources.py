"""Scenario-level resource supplies and staffing norms."""

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, declared_attr, mapped_column

from app.models.base import Base, TimestampMixin, enum_column
from app.models.enums import ResourceType


class InventoryMixin(TimestampMixin):
    """One category of supply. Usable units are total minus unavailable."""

    id: Mapped[int] = mapped_column(primary_key=True)
    category: Mapped[str] = mapped_column(String(80))
    total_units: Mapped[int]
    unavailable_units: Mapped[int] = mapped_column(default=0, server_default="0")
    unit_cost: Mapped[float] = mapped_column(Numeric(12, 2, asdecimal=False))

    @declared_attr
    def scenario_id(cls) -> Mapped[int]:
        return mapped_column(ForeignKey("scenarios.id", ondelete="CASCADE"))

    @declared_attr.directive
    def __table_args__(cls):
        return (
            UniqueConstraint("scenario_id", "category"),
            CheckConstraint(
                "unavailable_units >= 0 AND unavailable_units <= total_units", name="units_consistent"
            ),
            CheckConstraint("unit_cost >= 0", name="cost_non_negative"),
        )

    @property
    def available_units(self) -> int:
        return self.total_units - self.unavailable_units


class StaffInventory(InventoryMixin, Base):
    __tablename__ = "staff_inventories"


class EvmInventory(InventoryMixin, Base):
    __tablename__ = "evm_inventories"


class SecurityInventory(InventoryMixin, Base):
    __tablename__ = "security_inventories"


INVENTORY_MODELS: dict[ResourceType, type[InventoryMixin]] = {
    ResourceType.STAFF: StaffInventory,
    ResourceType.EVM: EvmInventory,
    ResourceType.SECURITY: SecurityInventory,
}


class ResourceNorm(Base, TimestampMixin):
    """How many units a station needs, as a function of its assigned voters."""

    __tablename__ = "resource_norms"
    __table_args__ = (
        UniqueConstraint("scenario_id", "resource_type"),
        CheckConstraint(
            "min_per_station >= 0 AND max_per_station >= min_per_station + high_risk_extra",
            name="range_valid",
        ),
        CheckConstraint("voters_per_unit > 0", name="ratio_positive"),
        CheckConstraint("high_risk_extra >= 0", name="extra_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    scenario_id: Mapped[int] = mapped_column(ForeignKey("scenarios.id", ondelete="CASCADE"))
    resource_type: Mapped[ResourceType] = mapped_column(enum_column(ResourceType, "norm_resource_type"))
    min_per_station: Mapped[int]
    voters_per_unit: Mapped[int]
    max_per_station: Mapped[int]
    high_risk_extra: Mapped[int] = mapped_column(default=0, server_default="0")
