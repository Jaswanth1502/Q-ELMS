from app.services.datasets import CandidateRow, ZoneRow, parse_csv
from scripts.export_datasets import DEFAULT_FOLDER, export


def test_committed_datasets_are_reproducible_and_importable(tmp_path):
    for path in export(tmp_path):
        content = path.read_bytes()
        row_type = ZoneRow if path.stem.endswith("zones") else CandidateRow
        assert len(parse_csv(content, row_type, path.stem)) == content.count(b"\n") - 1
        # The repository root is not part of the Docker image, where only the first check applies.
        if DEFAULT_FOLDER.exists():
            assert (DEFAULT_FOLDER / path.name).read_bytes() == content
