from fastapi import APIRouter
from sqlalchemy import func, select

from app.api.deps import CurrentUser, Db, Planner
from app.core.errors import Conflict, NotFound
from app.models import District, Election, Scenario
from app.repositories import geography
from app.schemas import DistrictOut, ElectionIn, ElectionOut
from app.services import audit

elections = APIRouter(prefix="/elections", tags=["Elections"])
districts = APIRouter(prefix="/districts", tags=["Districts"])


def _get(db, election_id: int) -> Election:
    election = db.get(Election, election_id)
    if election is None:
        raise NotFound("Election not found.")
    return election


def _ensure_unique(db, body: ElectionIn, exclude: int | None = None) -> None:
    same = select(Election.id).where(Election.name == body.name, Election.polling_date == body.polling_date)
    if db.scalar(same.where(Election.id != (exclude or 0))):
        raise Conflict("An election with this name and polling date already exists.")


@elections.get("", response_model=list[ElectionOut])
def list_elections(db: Db, _: CurrentUser):
    return db.scalars(select(Election).order_by(Election.polling_date.desc(), Election.name)).all()


@elections.post("", response_model=ElectionOut, status_code=201)
def create_election(body: ElectionIn, db: Db, user: Planner):
    _ensure_unique(db, body)
    election = Election(**body.model_dump())
    db.add(election)
    db.flush()
    audit.record(db, user.id, "election.create", "election", election.id, name=election.name)
    db.commit()
    return election


@elections.put("/{election_id}", response_model=ElectionOut)
def update_election(election_id: int, body: ElectionIn, db: Db, user: Planner):
    election = _get(db, election_id)
    _ensure_unique(db, body, exclude=election_id)
    for name, value in body.model_dump().items():
        setattr(election, name, value)
    audit.record(db, user.id, "election.update", "election", election.id)
    db.commit()
    return election


@elections.delete("/{election_id}", status_code=204)
def delete_election(election_id: int, db: Db, user: Planner):
    election = _get(db, election_id)
    if db.scalar(select(func.count()).where(Scenario.election_id == election_id)):
        raise Conflict("Delete the scenarios of this election first.")
    audit.record(db, user.id, "election.delete", "election", election.id, name=election.name)
    db.delete(election)
    db.commit()


@districts.get("", response_model=list[DistrictOut])
def list_districts(db: Db, _: CurrentUser):
    return db.scalars(select(District).order_by(District.name)).all()


@districts.get("/{district_id}")
def get_district(district_id: int, db: Db, _: CurrentUser) -> dict:
    district = db.get(District, district_id)
    if district is None:
        raise NotFound("District not found.")
    details = DistrictOut.model_validate(district).model_dump()
    return {**details, **geography.district_geometry(db, district_id)}
