"""Reproducible synthetic district data. The same seed and parameters always give the same output."""

import math
import random
from dataclasses import asdict, dataclass

EARTH_RADIUS_M = 6_371_008.8

BUILDINGS = {
    "Government Primary School": (1800, 3600),
    "Government High School": (3000, 6000),
    "Community Hall": (1500, 3200),
    "Panchayat Office": (1200, 2400),
    "Municipal College": (3600, 7200),
}
URBAN_NAMES = [
    "Market",
    "Station Road",
    "Fort",
    "Gandhi Nagar",
    "Lake View",
    "Temple Street",
    "Old Town",
    "Industrial Estate",
    "University",
    "Riverside",
]
RURAL_NAMES = [
    "Rampur",
    "Lakshmipur",
    "Kothapalli",
    "Siddapur",
    "Hosahalli",
    "Venkatapur",
    "Chandanpur",
    "Gopalpur",
    "Narayanpur",
    "Basavapura",
]


@dataclass(frozen=True)
class GeneratorParams:
    zone_count: int = 40
    candidate_count: int = 16
    mean_voters: int = 900
    urban_share: float = 0.55
    high_risk_share: float = 0.2

    def __post_init__(self):
        if not 2 <= self.zone_count <= 300:
            raise ValueError("zone_count must be between 2 and 300")
        if not 1 <= self.candidate_count <= 100:
            raise ValueError("candidate_count must be between 1 and 100")
        if not 50 <= self.mean_voters <= 3000:
            raise ValueError("mean_voters must be between 50 and 3000")
        for name in ("urban_share", "high_risk_share"):
            if not 0 <= getattr(self, name) <= 1:
                raise ValueError(f"{name} must be between 0 and 1")

    as_dict = asdict


@dataclass(frozen=True)
class ZoneData:
    code: str
    name: str
    voters: int
    area_type: str
    latitude: float
    longitude: float


@dataclass(frozen=True)
class CandidateData:
    code: str
    name: str
    building_type: str
    capacity: int
    operating_cost: float
    is_accessible: bool
    risk_level: str
    latitude: float
    longitude: float


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (
        math.sin((p2 - p1) / 2) ** 2
        + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def contains(polygon: list[tuple[float, float]], lon: float, lat: float) -> bool:
    """Ray casting. The polygon is a list of (longitude, latitude) vertices."""
    inside = False
    for (x1, y1), (x2, y2) in zip(polygon, polygon[1:] + polygon[:1], strict=True):
        if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def district_polygon(lat: float, lon: float, radius_km: float, seed: int) -> list[tuple[float, float]]:
    """A closed, irregular boundary around a centre, as (longitude, latitude) vertices."""
    rng = random.Random(seed)
    phases = [rng.uniform(0, 2 * math.pi) for _ in range(3)]
    ring = []
    for k in range(36):
        angle = 2 * math.pi * k / 36
        wobble = 1 + sum(a * math.sin((i + 2) * angle + phases[i]) for i, a in enumerate((0.1, 0.07, 0.04)))
        r = radius_km * wobble
        ring.append(
            (
                round(lon + r * math.cos(angle) / (111.32 * math.cos(math.radians(lat))), 6),
                round(lat + r * math.sin(angle) / 110.57, 6),
            )
        )
    return ring + ring[:1]


def generate(
    polygon: list[tuple[float, float]], params: GeneratorParams, seed: int
) -> tuple[list[ZoneData], list[CandidateData]]:
    rng = random.Random(seed)
    lons, lats = [p[0] for p in polygon], [p[1] for p in polygon]

    def uniform_point() -> tuple[float, float]:
        while True:
            lon, lat = rng.uniform(min(lons), max(lons)), rng.uniform(min(lats), max(lats))
            if contains(polygon, lon, lat):
                return lat, lon

    def near(lat: float, lon: float, sd_km: float) -> tuple[float, float]:
        for _ in range(200):
            y = lat + rng.gauss(0, sd_km) / 110.57
            x = lon + rng.gauss(0, sd_km) / (111.32 * math.cos(math.radians(lat)))
            if contains(polygon, x, y):
                return y, x
        return lat, lon

    towns = [uniform_point() for _ in range(max(2, params.zone_count // 15))]
    zones = []
    for i in range(params.zone_count):
        urban = rng.random() < params.urban_share
        lat, lon = near(*rng.choice(towns), 2.0) if urban else uniform_point()
        voters = params.mean_voters * (1.15 if urban else 0.8) * rng.lognormvariate(-0.06, 0.35)
        name = f"{rng.choice(URBAN_NAMES)} Ward" if urban else rng.choice(RURAL_NAMES)
        zones.append(
            ZoneData(
                code=f"Z{i + 1:03d}",
                name=f"{name} {i + 1}",
                # Zones are capped so that each one fits a typical polling location.
                voters=round(min(max(20, voters), 1.6 * params.mean_voters)),
                area_type="urban" if urban else "rural",
                latitude=round(lat, 6),
                longitude=round(lon, 6),
            )
        )

    # Farthest-first anchors spread the first sites over the whole district; the rest follow voters.
    anchors = [max(zones, key=lambda z: z.voters)]
    while len(anchors) < min(math.ceil(params.candidate_count * 0.7), len(zones)):
        anchors.append(
            max(
                zones,
                key=lambda z: min(
                    haversine_m(z.latitude, z.longitude, a.latitude, a.longitude) for a in anchors
                ),
            )
        )
    while len(anchors) < params.candidate_count:
        anchors.append(rng.choices(zones, weights=[z.voters for z in zones])[0])

    positions = [near(a.latitude, a.longitude, 0.5) for a in anchors]
    # Voters who live nearest to each site. Sites are sized for at least this demand, so capacity
    # follows population and the data is not infeasible by accident.
    demand = [0] * len(positions)
    for z in zones:
        nearest = min(
            range(len(positions)), key=lambda j: haversine_m(z.latitude, z.longitude, *positions[j])
        )
        demand[nearest] += z.voters

    candidates = []
    for j, anchor in enumerate(anchors):
        lat, lon = positions[j]
        building = rng.choice(list(BUILDINGS))
        low, high = BUILDINGS[building]
        capacity = round(rng.uniform(low, high) * params.mean_voters / 900 / 50) * 50
        capacity = max(100, capacity, math.ceil(1.05 * demand[j] / 50) * 50)
        candidates.append(
            CandidateData(
                code=f"P{j + 1:03d}",
                name=f"{building}, {anchor.name}",
                building_type=building,
                capacity=capacity,
                operating_cost=float(round((9000 + 3.2 * capacity) * rng.uniform(0.85, 1.2) / 100) * 100),
                is_accessible=rng.random() < 0.85,
                risk_level="high" if rng.random() < params.high_risk_share else "normal",
                latitude=round(lat, 6),
                longitude=round(lon, 6),
            )
        )
    return zones, candidates
