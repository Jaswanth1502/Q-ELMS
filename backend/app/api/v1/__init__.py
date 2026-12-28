from fastapi import APIRouter

from app.api.v1 import auth, datasets, elections, geography, optimisation, reports, resources, scenarios

api_router = APIRouter()
for module_router in (
    auth.router, elections.elections, elections.districts, scenarios.router, datasets.router,
    geography.router, resources.router, optimisation.router, optimisation.quantum, optimisation.results,
    reports.router,
):  # fmt: skip
    api_router.include_router(module_router)
