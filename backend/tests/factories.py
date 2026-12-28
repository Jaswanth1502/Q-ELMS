"""Small hand-made problems with known properties."""

from optimisation.problem import Parameters, Problem, Resource, Site, Zone


def make_problem(
    voters=(400, 500, 600),
    capacities=(1000, 1200),
    distances=((1000, 3000), (2000, 1000), (3000, 1500)),
    fixed=(10_000, 12_000),
    high_risk=(False, True),
    accessible=(True, True),
    supply=(30, 10, 20),
    max_units=(20, 5, 10),
    **params,
) -> Problem:
    return Problem(
        zones=tuple(Zone(i + 1, v) for i, v in enumerate(voters)),
        sites=tuple(
            Site(j + 1, c, f, h, a)
            for j, (c, f, h, a) in enumerate(zip(capacities, fixed, high_risk, accessible, strict=True))
        ),
        distance_m=tuple(tuple(row) for row in distances),
        resources={
            "staff": Resource(supply[0], 1000, 3, 200, max_units[0]),
            "evm": Resource(supply[1], 2000, 1, 600, max_units[1]),
            "security": Resource(supply[2], 900, 1, 800, max_units[2], high_risk_extra=2),
        },
        params=Parameters(**{"max_distance_m": 5000, **params}),
    )
