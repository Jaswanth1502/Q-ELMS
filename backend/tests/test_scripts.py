import csv
import json

from app.services.datasets import CandidateRow, ZoneRow, parse_csv
from app.services.states import DATA
from optimisation.generator import contains
from scripts.export_datasets import DEFAULT_FOLDER, export


def test_committed_datasets_are_reproducible_and_importable(tmp_path):
    for path in export(tmp_path):
        content = path.read_bytes()
        row_type = ZoneRow if path.stem.endswith("zones") else CandidateRow
        assert len(parse_csv(content, row_type, path.stem)) == content.count(b"\n") - 1
        # The repository root is not part of the Docker image, where only the first check applies.
        if DEFAULT_FOLDER.exists():
            assert (DEFAULT_FOLDER / path.name).read_bytes() == content


def test_reference_data_is_consistent():
    folder = DATA / "andhra_pradesh"
    state = json.loads((folder / "state.json").read_text(encoding="utf-8"))
    borders = {d["name"]: [tuple(p) for p in d["boundary"]] for d in state["districts"]}
    assert len(borders) == 28
    # The published district figures add up to one less than the published state total.
    assert state["electors"] - sum(d["electors"] for d in state["districts"]) == 1

    def rows(name):
        return list(csv.DictReader((folder / name).open(encoding="utf-8", newline="")))

    places, stations = {p["id"]: p for p in rows("places.csv")}, rows("stations.csv")
    official = [s for s in stations if s["constituency"]]
    assert (len(official), len(stations) - len(official)) == (31173, 76)
    assert len({s["constituency_number"] for s in official}) == 146
    keys = [(s["constituency_number"], s["station"], s["latitude"], s["longitude"]) for s in official]
    assert len(set(keys)) == len(keys)
    assert {s["place"] for s in stations} == set(places)
    # Borders are simplified by up to about 170 m, so a few points at a border fall just outside.
    outside = sum(
        not contains(borders[s["district"]], float(s["longitude"]), float(s["latitude"]))
        for s in official[::10]
    )
    assert outside < 0.005 * len(official) / 10
