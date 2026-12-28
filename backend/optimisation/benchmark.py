"""Reproducible benchmark instances and solver comparison.

Usage: python -m optimisation.benchmark --sizes small medium --seeds 2 7
"""

import argparse
import json
from dataclasses import replace

from optimisation import classical, hybrid
from optimisation.generator import GeneratorParams, district_polygon, generate, haversine_m
from optimisation.problem import PAISE, Parameters, Problem, Resource, Site, Zone
from optimisation.quantum import QuantumConfig

SIZES = {
    "tiny": (5, 3),
    "small": (10, 5),
    "medium": (20, 8),
    "district": (40, 20),
    "large": (80, 30),
}


def make_instance(zones: int, sites: int, seed: int = 1, radius_km: float = 12, **params) -> Problem:
    polygon = district_polygon(12.3, 76.65, radius_km, seed)
    zone_data, site_data = generate(polygon, GeneratorParams(zones, sites), seed)
    voters = sum(z.voters for z in zone_data)
    norms = {
        "staff": (1000.0, 4, 300, 30, 0),
        "evm": (2200.0, 1, 1200, 8, 0),
        "security": (1000.0, 2, 1500, 10, 2),
    }
    return Problem(
        zones=tuple(Zone(i + 1, z.voters) for i, z in enumerate(zone_data)),
        sites=tuple(
            Site(j + 1, c.capacity, c.operating_cost, c.risk_level == "high", c.is_accessible)
            for j, c in enumerate(site_data)
        ),
        distance_m=tuple(
            tuple(round(haversine_m(z.latitude, z.longitude, c.latitude, c.longitude)) for c in site_data)
            for z in zone_data
        ),
        resources={
            name: Resource(
                round(1.3 * max(voters / ratio + sites / 2, sites * (low + extra))),
                cost,
                low,
                ratio,
                high,
                extra,
            )
            for name, (cost, low, ratio, high, extra) in norms.items()
        },
        params=Parameters(**{"max_distance_m": 10_000, **params}),
    )


def compare(problem: Problem, config: QuantumConfig, time_limit: float = 30.0) -> dict:
    """CP-SAT, the hybrid pipeline and the random-sampling control on one identical instance."""
    baseline = classical.solve(problem, classical.ClassicalConfig(time_limit_seconds=time_limit))
    row = {
        "checksum": problem.checksum,
        "classical_status": baseline.status,
        "classical_objective": baseline.objective and baseline.objective / PAISE,
        "classical_gap": baseline.gap,
        "classical_seconds": round(baseline.seconds, 2),
    }
    for name, sampler in (("hybrid", "qaoa"), ("control", "uniform")):
        result = hybrid.solve(problem, replace(config, sampler=sampler))
        ran = [e for e in result.experiments if e.shots]
        row |= {
            f"{name}_status": result.status,
            f"{name}_objective": result.objective and result.objective / PAISE,
            f"{name}_vs_classical": (
                result.objective / baseline.objective - 1 if result.objective and baseline.objective else None
            ),
            f"{name}_seconds": round(result.seconds, 2),
            f"{name}_subproblems": len(result.experiments),
            f"{name}_feasible_shots": sum(e.feasible_shot_fraction for e in ran) / len(ran) if ran else None,
            f"{name}_repaired": result.repair.used,
        }
    return row


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the solver benchmark and print one JSON row per instance"
    )
    parser.add_argument("--sizes", nargs="+", choices=SIZES, default=list(SIZES))
    parser.add_argument("--seeds", nargs="+", type=int, default=[2, 7])
    parser.add_argument("--time-limit", type=float, default=30.0)
    args = parser.parse_args()
    for size in args.sizes:
        for seed in args.seeds:
            problem = make_instance(*SIZES[size], seed=seed)
            row = compare(problem, QuantumConfig(), args.time_limit)
            print(json.dumps({"size": size, "seed": seed, "zones": len(problem.zones),
                              "sites": len(problem.sites), **row}), flush=True)  # fmt: skip


if __name__ == "__main__":
    main()
