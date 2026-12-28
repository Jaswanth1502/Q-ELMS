"""Build the Andhra Pradesh reference data in app/data/andhra_pradesh from its open sources.

Usage: python -m scripts.build_andhra_pradesh stations.csv districts.geojson IN.txt mandals.json
The sources and their licences are listed in app/data/README.md. Needs shapely as well.
"""

import csv
import difflib
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

import shapely
from shapely.geometry import Point, shape

FOLDER = Path(__file__).parents[1] / "app" / "data" / "andhra_pradesh"
STATE = "Andhra Pradesh"
NAMES = {"Anantapur": "Ananthapuramu"}
# Electors in the final roll of 22 December 2026.
ELECTORS = {
    "Kurnool": 1864000, "Visakhapatnam": 1817259, "Ananthapuramu": 1807098, "Srikakulam": 1770981,
    "Sri Potti Sriramulu Nellore": 1711982, "East Godavari": 1692859, "YSR Kadapa": 1685248, "NTR": 1607450,
    "Guntur": 1590072, "Eluru": 1567034, "Palnadu": 1554408, "Vizianagaram": 1491809, "Tirupati": 1490299,
    "Kakinada": 1490294, "Krishna": 1422413, "West Godavari": 1412594, "Prakasam": 1290357,
    "Sri Sathya Sai": 1271957, "Nandyal": 1258584, "Dr. B. R. Ambedkar Konaseema": 1234969,
    "Chittoor": 1230995, "Anakapalli": 1223568, "Annamayya": 1101111, "Bapatla": 955211,
    "Markapuram": 844705, "Parvathipuram Manyam": 732873, "Alluri Sitharama Raju": 445639,
    "Polavaram": 244289,
}  # fmt: skip
SPELLINGS = (
    ("th", "t"), ("dh", "d"), ("bh", "b"), ("kh", "k"), ("gh", "g"), ("ph", "p"), ("sh", "s"), ("ch", "c"),
    ("w", "v"), ("ee", "i"), ("oo", "u"), ("y", "i"), ("z", "j"),
)  # fmt: skip


def key(name: str) -> str:
    """A spelling-tolerant form of a transliterated Telugu place name."""
    text = re.sub(r"\(.*?\)|\d+", " ", name.lower())
    text = re.sub(r"\b(ward|no|town|village|colony|mandal|school|side|building|room|part)\b", " ", text)
    text = re.sub(r"[^a-z]", "", text)
    for old, new in SPELLINGS:
        text = text.replace(old, new)
    return re.sub(r"(.)\1+", r"\1", text)


def same(a: str, keys: set[str]) -> bool:
    return any(
        a == b or (len(b) > 4 and b in a) or difflib.SequenceMatcher(None, a, b).ratio() > 0.84 for b in keys
    )


def km(lat1, lon1, lat2, lon2) -> float:
    return math.hypot((lat1 - lat2) * 110.6, (lon1 - lon2) * 111.3 * math.cos(math.radians(lat1)))


def main(stations_csv: str, districts_file: str, gazetteer: str, mandals_file: str) -> None:
    features = [
        f
        for f in json.load(open(districts_file, encoding="utf-8"))["features"]
        if "Polygon" in f["geometry"]["type"] and f["properties"].get("admin_level") == "5"
    ]
    names = []
    for f in features:
        name = (f["properties"].get("name:en") or f["properties"]["name"]).removesuffix(" district")
        names.append(NAMES.get(name, name))
    assert set(names) == set(ELECTORS)
    full = [shapely.make_valid(shape(f["geometry"])) for f in features]
    tree = shapely.STRtree(full)

    def district(lat: float, lon: float) -> int | None:
        return next((int(i) for i in tree.query(Point(lon, lat), predicate="within")), None)

    # Neighbours are simplified together, so that they still share their border.
    outlines = []
    for outline in shapely.coverage_simplify(full, 0.0015):
        largest = max(getattr(outline, "geoms", [outline]), key=lambda g: g.area)
        outlines.append([[round(x, 5), round(y, 5)] for x, y in largest.exterior.coords])

    grid = defaultdict(list)
    towns = defaultdict(list)
    for line in open(gazetteer, encoding="utf-8"):
        c = line.split("\t")
        lat, lon = float(c[4]), float(c[5])
        if c[6] != "P" or c[7] in ("PPLQ", "PPLH") or not (12.5 < lat < 19.3 and 76.7 < lon < 84.9):
            continue
        d = district(lat, lon)
        if d is None:
            continue
        keys = {key(n) for n in [c[2], *c[3].split(",")] if n.isascii()} - {""}
        place = {"name": c[2], "lat": lat, "lon": lon, "keys": keys, "source": "gazetteer", "d": d}
        grid[int(lat * 10), int(lon * 10)].append(place)
        towns[d].append(place)

    def nearby(lat: float, lon: float, limit: float) -> list[tuple[float, dict]]:
        found = [
            (km(lat, lon, p["lat"], p["lon"]), p)
            for i in (-1, 0, 1)
            for j in (-1, 0, 1)
            for p in grid[int(lat * 10) + i, int(lon * 10) + j]
        ]
        return sorted((x for x in found if x[0] <= limit), key=lambda x: x[0])

    # Stations in one building share a position. Constituencies are kept apart.
    sites = {}
    dropped = 0
    for row in csv.DictReader(open(stations_csv, encoding="utf-8")):
        if row["State"] != STATE:
            continue
        lat, lon = round(float(row["Latitude"]), 6), round(float(row["Longitude"]), 6)
        d = district(lat, lon)
        if d is None:
            dropped += 1
            continue
        number = int(re.search(r"A=(\d+)", row["WebURL"])[1])
        site = sites.setdefault(
            (number, lat, lon), {"ac": number, "acn": " ".join(row["AC"].split()), "d": d, "stations": {}}
        )
        site["stations"][row["PSNumber"].strip()] = " ".join(row["PSName"].split())[:120]

    places = {}

    def add_place(place: dict) -> int:
        return places.setdefault(
            (place["name"], place["lat"], place["lon"]), {**place, "id": len(places) + 1}
        )["id"]

    located = defaultdict(int)
    for (_, lat, lon), site in sites.items():
        label = next(iter(site["stations"].values()))
        around = nearby(lat, lon, 3)
        match = next((p for _, p in around if same(key(label), p["keys"])), None) if key(label) else None
        how = "same name"
        if match is None and around and around[0][0] <= 2:
            match, how = around[0][1], "nearest place"
        if match is None:
            name = re.sub(r"^[\W\d]+", "", label).strip().title() or f"Station {next(iter(site['stations']))}"
            match, how = (
                {"name": name, "lat": lat, "lon": lon, "source": "station", "d": site["d"]},
                "station",
            )
        located[how] += 1
        site["place"] = add_place(match)

    # Towns of mandals without any official position nearby are shown as stand-ins.
    covered = [(lat, lon) for _, lat, lon in sites]
    stand_ins, unknown = [], []
    for name, district_name, lat, lon in json.load(open(mandals_file, encoding="utf-8")):
        d = names.index(district_name)
        options = [p for p in towns[d] if key(name) in p["keys"]]
        if lat is not None and district(lat, lon) == d:
            options = [p for p in options if km(lat, lon, p["lat"], p["lon"]) < 8] or [
                {"name": name, "lat": lat, "lon": lon, "source": "gazetteer", "d": d}
            ]
        # A name that several villages of the district share cannot be placed safely.
        if (
            not options
            or max(km(options[0]["lat"], options[0]["lon"], p["lat"], p["lon"]) for p in options) > 8
        ):
            unknown.append(f"{name} ({district_name})")
            continue
        town = options[0]
        if min(km(town["lat"], town["lon"], *c) for c in covered) > 5:
            stand_ins.append((town, add_place({**town, "name": name})))

    FOLDER.mkdir(parents=True, exist_ok=True)
    meta = {
        "state": STATE,
        "electors": 37810059,
        "stations": 50330,
        "roll_date": "2026-12-22",
        "positions_year": 2017,
        "constituencies": 175,
        "max_per_station": 1200,
        "districts": [
            {"name": n, "electors": ELECTORS[n], "boundary": ring}
            for n, ring in sorted(zip(names, outlines, strict=True))
        ],
    }
    (FOLDER / "state.json").write_text(json.dumps(meta, separators=(",", ":")) + "\n", encoding="utf-8")
    with (FOLDER / "places.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["id", "name", "district", "latitude", "longitude", "source"])
        for p in places.values():
            writer.writerow(
                [p["id"], p["name"], names[p["d"]], f"{p['lat']:.6f}", f"{p['lon']:.6f}", p["source"]]
            )
    with (FOLDER / "stations.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(
            [
                "constituency_number",
                "constituency",
                "station",
                "name",
                "district",
                "latitude",
                "longitude",
                "place",
            ]
        )
        for (number, lat, lon), s in sorted(sites.items()):
            for station, name in sorted(s["stations"].items(), key=lambda x: (len(x[0]), x[0])):
                writer.writerow(
                    [number, s["acn"], station, name, names[s["d"]], f"{lat:.6f}", f"{lon:.6f}", s["place"]]
                )
        for town, place in stand_ins:
            writer.writerow(
                ["", "", "", "", names[town["d"]], f"{town['lat']:.6f}", f"{town['lon']:.6f}", place]
            )
    print(
        f"{sum(len(s['stations']) for s in sites.values())} stations at {len(sites)} sites, {dropped} dropped"
    )
    print(f"{len(places)} places; sites located by {dict(located)}")
    print(f"{len(stand_ins)} stand-ins; {len(unknown)} mandal towns not placed: {', '.join(unknown)}")


if __name__ == "__main__":
    main(*sys.argv[1:5])
