"""The polling-station allocation problem: data, integer cost coefficients and objective.

All costs are integers in paise (1/100 rupee), so CP-SAT, the validator and the quantum code
share exactly the same numbers. The formulation is documented in docs/05-mathematical-model.md.
"""

import hashlib
import json
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, field
from functools import cached_property

RESOURCES = ("staff", "evm", "security")
PAISE = 100


@dataclass(frozen=True)
class Zone:
    id: int
    voters: int
    code: str = ""

    @property
    def label(self) -> str:
        """How messages name the zone."""
        return self.code or str(self.id)


@dataclass(frozen=True)
class Site:
    id: int
    capacity: int
    fixed_cost: float
    high_risk: bool = False
    accessible: bool = True
    code: str = ""

    @property
    def label(self) -> str:
        """How messages name the site."""
        return self.code or str(self.id)


@dataclass(frozen=True)
class Resource:
    available: int
    unit_cost: float
    min_per_station: int
    voters_per_unit: int
    max_per_station: int
    high_risk_extra: int = 0


@dataclass(frozen=True)
class Parameters:
    max_distance_m: int
    min_stations: int = 1
    max_stations: int | None = None
    require_accessible: bool = False
    cost_per_voter_km: float = 6.0
    imbalance_cost_per_voter: float = 1.0
    target_utilisation: float = 0.75
    weight_distance: float = 1.0
    weight_station: float = 1.0
    weight_staff: float = 1.0
    weight_evm: float = 1.0
    weight_security: float = 1.0
    weight_imbalance: float = 1.0


@dataclass(frozen=True)
class Problem:
    """An immutable instance. Zones and sites are addressed by position (i, j) everywhere."""

    zones: tuple[Zone, ...]
    sites: tuple[Site, ...]
    distance_m: tuple[tuple[int, ...], ...]
    resources: Mapping[str, Resource]
    params: Parameters

    def __post_init__(self):
        p = self.params
        if not self.zones or not self.sites:
            raise ValueError("The problem needs at least one demand zone and one candidate site")
        if len(self.distance_m) != len(self.zones) or any(len(r) != len(self.sites) for r in self.distance_m):
            raise ValueError("The distance matrix does not match the zones and sites")
        if any(z.voters <= 0 for z in self.zones) or any(s.capacity <= 0 for s in self.sites):
            raise ValueError("Voters and capacities must be positive")
        if any(d < 0 for row in self.distance_m for d in row):
            raise ValueError("Distances must not be negative")
        if set(self.resources) != set(RESOURCES):
            raise ValueError(f"Resources must be exactly {RESOURCES}")
        for name, r in self.resources.items():
            if r.voters_per_unit <= 0 or min(r.available, r.min_per_station, r.high_risk_extra) < 0:
                raise ValueError(f"Invalid norms for {name}")
        costs = [s.fixed_cost for s in self.sites] + [r.unit_cost for r in self.resources.values()]
        weights = [
            p.weight_distance,
            p.weight_station,
            p.weight_staff,
            p.weight_evm,
            p.weight_security,
            p.weight_imbalance,
            p.cost_per_voter_km,
            p.imbalance_cost_per_voter,
        ]
        if min(costs + weights) < 0:
            raise ValueError("Costs and weights must not be negative")
        if not 0 < p.target_utilisation <= 1:
            raise ValueError("Target utilisation must be in (0, 1]")
        if p.max_distance_m <= 0 or p.min_stations < 1:
            raise ValueError("The distance limit and the minimum station count must be positive")
        if p.max_stations is not None and p.max_stations < p.min_stations:
            raise ValueError("The maximum station count is below the minimum")

    # Coefficients -------------------------------------------------------------------------

    @cached_property
    def total_voters(self) -> int:
        return sum(z.voters for z in self.zones)

    @cached_property
    def max_stations(self) -> int:
        limit = self.params.max_stations
        return len(self.sites) if limit is None else min(limit, len(self.sites))

    @cached_property
    def pair_cost(self) -> tuple[tuple[int, ...], ...]:
        """Travel cost of serving zone i at site j, for all voters of the zone."""
        rate = self.params.weight_distance * self.params.cost_per_voter_km * PAISE / 1000
        return tuple(
            tuple(round(z.voters * d * rate) for d in row)
            for z, row in zip(self.zones, self.distance_m, strict=True)
        )

    @cached_property
    def open_cost(self) -> tuple[int, ...]:
        return tuple(round(s.fixed_cost * self.params.weight_station * PAISE) for s in self.sites)

    @cached_property
    def unit_cost(self) -> dict[str, int]:
        return {
            r: round(self.resources[r].unit_cost * getattr(self.params, f"weight_{r}") * PAISE)
            for r in RESOURCES
        }

    @cached_property
    def imbalance_cost(self) -> int:
        """Cost per voter of deviation from a station's target load."""
        return round(self.params.imbalance_cost_per_voter * self.params.weight_imbalance * PAISE)

    @cached_property
    def target_load(self) -> tuple[int, ...]:
        return tuple(max(1, round(s.capacity * self.params.target_utilisation)) for s in self.sites)

    @cached_property
    def reachable(self) -> tuple[tuple[int, ...], ...]:
        """Sites that zone i may use: inside the travel limit, large enough, and permitted."""
        p = self.params
        return tuple(
            tuple(
                j
                for j, s in enumerate(self.sites)
                if row[j] <= p.max_distance_m
                and s.capacity >= z.voters
                and (s.accessible or not p.require_accessible)
            )
            for z, row in zip(self.zones, self.distance_m, strict=True)
        )

    def minimum_units(self, resource: str, j: int) -> int:
        r = self.resources[resource]
        return r.min_per_station + (r.high_risk_extra if self.sites[j].high_risk else 0)

    def required_units(self, resource: str, j: int, load: int) -> int:
        return max(self.minimum_units(resource, j), -(-load // self.resources[resource].voters_per_unit))

    def station_cost(self, j: int, load: int) -> int:
        """Cost of opening site j at a load with minimal resources, excluding travel."""
        return (
            self.open_cost[j]
            + sum(self.unit_cost[r] * self.required_units(r, j, load) for r in RESOURCES)
            + self.imbalance_cost * abs(load - self.target_load[j])
        )

    @cached_property
    def checksum(self) -> str:
        """Identifies the instance. Results are comparable only when their checksums match."""

        def data(item: Zone | Site) -> dict:
            # The code is only a name, so it does not change the instance.
            return {key: value for key, value in asdict(item).items() if key != "code"}

        payload = {
            "zones": [data(z) for z in self.zones],
            "sites": [data(s) for s in self.sites],
            "distance_m": self.distance_m,
            "resources": {r: asdict(self.resources[r]) for r in RESOURCES},
            "params": asdict(self.params),
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


@dataclass
class Solution:
    """assignment[i] is a site position, or None when the zone is not served."""

    assignment: list[int | None]
    open_sites: set[int]
    staff: dict[int, int] = field(default_factory=dict)
    evm: dict[int, int] = field(default_factory=dict)
    security: dict[int, int] = field(default_factory=dict)

    def units(self, resource: str) -> dict[int, int]:
        return getattr(self, resource)

    def loads(self, problem: Problem) -> dict[int, int]:
        loads = dict.fromkeys(self.open_sites, 0)
        for i, j in enumerate(self.assignment):
            if j is not None:
                loads[j] = loads.get(j, 0) + problem.zones[i].voters
        return loads


@dataclass(frozen=True)
class Objective:
    """Weighted cost components in paise."""

    distance: int
    station: int
    staff: int
    evm: int
    security: int
    imbalance: int

    @property
    def total(self) -> int:
        return self.distance + self.station + self.staff + self.evm + self.security + self.imbalance

    def rupees(self) -> dict[str, float]:
        return {k: v / PAISE for k, v in {**asdict(self), "total": self.total}.items()}


def evaluate(problem: Problem, solution: Solution) -> Objective:
    loads = solution.loads(problem)
    return Objective(
        distance=sum(problem.pair_cost[i][j] for i, j in enumerate(solution.assignment) if j is not None),
        station=sum(problem.open_cost[j] for j in solution.open_sites),
        imbalance=problem.imbalance_cost
        * sum(abs(loads[j] - problem.target_load[j]) for j in solution.open_sites),
        **{r: problem.unit_cost[r] * sum(solution.units(r).values()) for r in RESOURCES},
    )


def with_minimal_resources(
    problem: Problem, assignment: list[int | None], also_open: Iterable[int] = ()
) -> Solution:
    """Open every used site and give it the fewest units its load needs.

    Unit costs are never negative, so for a fixed assignment this choice is cost-optimal.
    """
    solution = Solution(list(assignment), {j for j in assignment if j is not None} | set(also_open))
    for j, load in solution.loads(problem).items():
        for r in RESOURCES:
            solution.units(r)[j] = problem.required_units(r, j, load)
    return solution
