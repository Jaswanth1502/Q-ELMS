"""Write the seeded synthetic datasets as CSV files that the application can import.

Usage: python -m scripts.export_datasets [folder]
"""

import csv
import sys
from pathlib import Path

from app.seed import DISTRICTS, SCENARIOS
from app.services.datasets import CandidateRow, ZoneRow
from optimisation.generator import district_polygon, generate

DEFAULT_FOLDER = Path(__file__).parents[2] / "datasets"


def _write(path: Path, columns: list[str], records: list) -> None:
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(columns)
        for record in records:
            values = [getattr(record, column) for column in columns]
            writer.writerow(
                [
                    f"{v:.6f}" if c in ("latitude", "longitude") else v
                    for c, v in zip(columns, values, strict=True)
                ]
            )


def export(folder: Path) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    districts = {code: (lat, lon, radius, shape) for code, _, _, lat, lon, radius, shape in DISTRICTS}
    written = []
    for name, code, _, params, seed in SCENARIOS:
        zones, candidates = generate(district_polygon(*districts[code]), params, seed)
        for kind, row, records in (("zones", ZoneRow, zones), ("candidates", CandidateRow, candidates)):
            path = folder / f"{name.lower().replace(' ', '-')}-{kind}.csv"
            _write(path, list(row.model_fields), records)
            written.append(path)
    return written


if __name__ == "__main__":
    for output in export(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_FOLDER):
        print(output)
