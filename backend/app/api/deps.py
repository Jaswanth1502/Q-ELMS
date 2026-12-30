"""Request dependencies: current user, role checks and scenario lookup."""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import Conflict, Forbidden, NotFound, Unauthorised
from app.core.security import read_access_token
from app.models import OptimisationRun, Scenario, ScenarioDataset, User
from app.models.enums import RoleName, ScenarioStatus

Db = Annotated[Session, Depends(get_db)]
_bearer = HTTPBearer(auto_error=False)


def current_user(db: Db, token: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]) -> User:
    session = read_access_token(token.credentials) if token else None
    user = db.get(User, session[0]) if session else None
    if user is None or not user.is_active:
        raise Unauthorised("Sign in to continue.")
    user.acting_role = RoleName(session[1]) if session[1] else None
    return user


def _require(*roles: RoleName):
    def check(user: Annotated[User, Depends(current_user)]) -> User:
        if user.effective_role not in roles:
            raise Forbidden("Your role does not allow this action.")
        return user

    return check


CurrentUser = Annotated[User, Depends(current_user)]
Planner = Annotated[User, Depends(_require(RoleName.ADMIN, RoleName.PLANNER))]
Admin = Annotated[User, Depends(_require(RoleName.ADMIN))]


def get_scenario(scenario_id: int, db: Db, _: CurrentUser) -> Scenario:
    scenario = db.get(Scenario, scenario_id)
    if scenario is None:
        raise NotFound("Scenario not found.")
    return scenario


def ensure_writable(scenario: Scenario) -> None:
    if scenario.status == ScenarioStatus.ARCHIVED:
        raise Conflict("This scenario is archived. Reactivate it to make changes.")


def get_writable_scenario(scenario: Annotated[Scenario, Depends(get_scenario)], _: Planner) -> Scenario:
    ensure_writable(scenario)
    return scenario


ScenarioDep = Annotated[Scenario, Depends(get_scenario)]
WritableScenario = Annotated[Scenario, Depends(get_writable_scenario)]


def get_dataset(dataset_id: int, db: Db, _: CurrentUser) -> ScenarioDataset:
    dataset = db.get(ScenarioDataset, dataset_id)
    if dataset is None:
        raise NotFound("Dataset not found.")
    return dataset


def get_run(run_id: int, db: Db, _: CurrentUser) -> OptimisationRun:
    run = db.get(OptimisationRun, run_id)
    if run is None:
        raise NotFound("Run not found.")
    return run


DatasetDep = Annotated[ScenarioDataset, Depends(get_dataset)]
RunDep = Annotated[OptimisationRun, Depends(get_run)]
