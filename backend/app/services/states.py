"""Real reference data by state: districts, polling sites and the voter places they serve.

A state is a folder in app/data with state.json, places.csv and stations.csv. See app/data/README.md.
"""

import csv
import json
from collections import defaultdict
from functools import cache
from pathlib import Path

from sqlalchemy import func, insert, select
from sqlalchemy.orm import Session

from app.core.errors import NotFound
from app.models import District, PollingSite, Scenario, VoterPlace
from app.models.enums import DatasetSource, ScenarioStatus
from app.repositories.geography import latitude, longitude, point, polygon
from app.services.datasets import create_version
from optimisation.generator import CandidateData, ZoneData

DATA = Path(__file__).parents[1] / "data"


@cache
def _facts() -> dict[str, dict]:
    """The published figures of each state, without the bulky borders."""
    found = {}
    for path in sorted(DATA.glob("*/state.json")):
        meta = json.loads(path.read_text(encoding="utf-8"))
        del meta["districts"]
        found[meta["state"]] = {**meta, "voters_per_station": round(meta["electors"] / meta["stations"])}
    return found


def facts(state: str) -> dict:
    if state not in _facts():
        raise NotFound("There is no polling station data for this state.")
    return _facts()[state]


def load(db: Session, folder: Path) -> bool:
    """Load one state. Does nothing when its districts are already there."""
    meta = json.loads((folder / "state.json").read_text(encoding="utf-8"))
    known = select(District.id).where(District.state == meta["state"], ~District.is_synthetic).limit(1)
    if db.scalar(known):
        return False
    prefix = "".join(word[0] for word in meta["state"].split())
    districts = [
        District(
            code=f"{prefix}-{n:02d}", name=d["name"], state=meta["state"], is_synthetic=False,
            boundary=polygon(d["boundary"]), electors=d["electors"],
        )
        for n, d in enumerate(meta["districts"], 1)
    ]  # fmt: skip
    db.add_all(districts)
    db.flush()
    district_ids = {d.name: d.id for d in districts}

    def rows(name: str) -> list[dict]:
        with (folder / name).open(encoding="utf-8", newline="") as file:
            return list(csv.DictReader(file))

    places = rows("places.csv")
    created = db.scalars(
        insert(VoterPlace).returning(VoterPlace.id, sort_by_parameter_order=True),
        [
            {
                "district_id": district_ids[p["district"]], "name": p["name"],
                "from_gazetteer": p["source"] == "gazetteer",
                "location": point(float(p["latitude"]), float(p["longitude"])),
            }
            for p in places
        ],
    ).all()  # fmt: skip
    place_ids = {p["id"]: new for p, new in zip(places, created, strict=True)}

    sites: dict[tuple, dict] = {}
    for r in rows("stations.csv"):
        position = (r["constituency_number"], r["latitude"], r["longitude"])
        site = sites.setdefault(
            position,
            {
                "district_id": district_ids[r["district"]], "place_id": place_ids[r["place"]],
                "constituency_number": int(r["constituency_number"]) if r["constituency_number"] else None,
                "constituency": r["constituency"] or None, "stations": [],
                "location": point(float(r["latitude"]), float(r["longitude"])),
            },
        )  # fmt: skip
        if r["constituency"]:
            site["stations"].append({"number": r["station"], "name": r["name"]})
    db.execute(insert(PollingSite), list(sites.values()))
    db.flush()
    return True


def load_all(db: Session) -> list[str]:
    return [p.parent.name for p in sorted(DATA.glob("*/state.json")) if load(db, p.parent)]


_COUNT = func.jsonb_array_length(PollingSite.stations)


def _of_state(query, model, state: str):
    return query.join(District, District.id == model.district_id).where(
        District.state == state, ~District.is_synthetic
    )


def overview(db: Session, state: str) -> dict:
    """Everything the state map draws. Dots are plain lists, because there are tens of thousands."""
    known = facts(state)
    sites = db.execute(
        _of_state(
            select(
                PollingSite.id, latitude(PollingSite.location), longitude(PollingSite.location),
                PollingSite.district_id, _COUNT, PollingSite.place_id, PollingSite.constituency_number,
                PollingSite.constituency,
            ),
            PollingSite, state,
        ).order_by(PollingSite.id)
    ).all()  # fmt: skip
    stations_of = defaultdict(int)
    totals = defaultdict(lambda: {"stations": 0, "sites": 0, "stand_ins": 0, "zones": 0})
    constituencies: dict[int, dict] = {}
    for s in sites:
        count = s[4]
        stations_of[s.place_id] += count
        total = totals[s.district_id]
        total["stations"] += count
        total["sites" if count else "stand_ins"] += 1
        if count:
            entry = constituencies.setdefault(
                s.constituency_number,
                {"number": s.constituency_number, "name": s.constituency, "stations": 0, "sites": 0,
                 "districts": defaultdict(int)},
            )  # fmt: skip
            entry["stations"] += count
            entry["sites"] += 1
            entry["districts"][s.district_id] += count
    places = db.execute(
        _of_state(
            select(
                VoterPlace.id, latitude(VoterPlace.location), longitude(VoterPlace.location),
                VoterPlace.district_id, VoterPlace.name, VoterPlace.from_gazetteer,
            ),
            VoterPlace, state,
        ).order_by(VoterPlace.id)
    ).all()  # fmt: skip
    for p in places:
        totals[p.district_id]["zones"] += 1
    districts = db.execute(
        select(District.id, District.name, District.electors, func.ST_AsGeoJSON(District.boundary, 5))
        .where(District.state == state, ~District.is_synthetic)
        .order_by(District.name)
    )
    return {
        **known,
        "constituencies_total": known["constituencies"],
        "districts": [
            {"id": i, "name": name, "electors": electors, "boundary": json.loads(boundary), **totals[i]}
            for i, name, electors, boundary in districts
        ],
        "constituencies": [
            {
                "number": c["number"],
                "name": c["name"],
                "stations": c["stations"],
                "sites": c["sites"],
                "district_id": max(c["districts"], key=c["districts"].get),
            }  # fmt: skip
            for _, c in sorted(constituencies.items())
        ],
        # id, latitude, longitude, district, number of stations (0 for a stand-in)
        "sites": [[s[0], round(s[1], 6), round(s[2], 6), s[3], s[4]] for s in sites],
        # id, latitude, longitude, district, name, stations, position from the gazetteer
        "zones": [
            [p[0], round(p[1], 6), round(p[2], 6), p[3], p[4], stations_of[p[0]], int(p[5])] for p in places
        ],
    }


def site_details(db: Session, site_id: int) -> dict:
    site = db.get(PollingSite, site_id)
    if site is None:
        raise NotFound("Polling site not found.")
    return {
        "id": site.id,
        "district": db.get(District, site.district_id).name,
        "place": db.get(VoterPlace, site.place_id).name,
        "constituency_number": site.constituency_number,
        "constituency": site.constituency,
        "stations": site.stations,
    }


def plan_constituency(
    db: Session, state: str, number: int, election_id: int, name: str, user_id: int | None = None
) -> Scenario:
    """Create a scenario whose sites are the published polling sites of one assembly constituency.

    Each site is a candidate location, and the voters of its stations are one demand zone. Voters are
    the state average for each station. Cost, access and risk are not published and use one assumption.
    """
    known = facts(state)
    rows = db.execute(
        _of_state(
            select(
                PollingSite, VoterPlace, latitude(PollingSite.location), longitude(PollingSite.location),
                latitude(VoterPlace.location), longitude(VoterPlace.location),
            ),
            PollingSite, state,
        )
        .join(VoterPlace, VoterPlace.id == PollingSite.place_id)
        .where(PollingSite.constituency_number == number)
        .order_by(PollingSite.id)
    ).all()  # fmt: skip
    if not rows:
        raise NotFound("No station positions are published for this constituency.")
    share = defaultdict(int)
    for row in rows:
        share[row[0].district_id] += len(row[0].stations)
    # A scenario belongs to one district; a few sites may lie across today's border.
    district_id = max(share, key=share.get)
    rows = [r for r in rows if r[0].district_id == district_id]
    shared = defaultdict(int)
    for _, place, *_ in rows:
        shared[place.id] += 1

    share_of_roll = known["voters_per_station"]
    zones, candidates = [], []
    for n, (site, place, lat, lon, place_lat, place_lon) in enumerate(rows, 1):
        count = len(site.stations)
        numbers = f"station{'s' if count > 1 else ''} " + ", ".join(s["number"] for s in site.stations[:4])
        # The voters of a village are at the village. A larger place is split between its sites.
        alone = shared[place.id] == 1 and place.district_id == district_id
        zones.append(
            ZoneData(
                code=f"Z{n:03d}", name=f"{place.name[:60]}, {numbers}"[:120],
                voters=count * share_of_roll, area_type="rural" if alone else "urban",
                latitude=place_lat if alone else lat, longitude=place_lon if alone else lon,
            )
        )  # fmt: skip
        capacity = count * known["max_per_station"]
        candidates.append(
            CandidateData(
                code=f"P{n:03d}", name=f"{site.stations[0]['name'][:70]}, {numbers}"[:120],
                building_type="Published polling station", capacity=capacity,
                operating_cost=9000 + 3.2 * capacity, is_accessible=True, risk_level="normal",
                latitude=lat, longitude=lon,
            )
        )  # fmt: skip
    constituency = rows[0][0].constituency
    scenario = Scenario(
        election_id=election_id, district_id=district_id, name=name, status=ScenarioStatus.ACTIVE,
        created_by_id=user_id,
        description=f"Published {known['positions_year']} station positions of {constituency} constituency. "
        f"Voters are estimated at {share_of_roll} for each station. "
        "Costs, access and risk are assumptions.",
    )  # fmt: skip
    db.add(scenario)
    db.flush()
    create_version(
        db, scenario, DatasetSource.IMPORT, zones, candidates,
        label=f"Published stations, {constituency}"[:120],
        parameters={"state": state, "constituency": number, "voters_per_station": share_of_roll},
    )  # fmt: skip
    return scenario
