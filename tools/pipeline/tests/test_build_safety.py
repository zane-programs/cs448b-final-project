"""The build's promises: it fails loudly, it is deterministic, it never writes to its inputs,
it makes no network request, and every table matches the schema (spec tests 10 to 13).
"""
import ast
import csv
import hashlib
import json
import shutil
from pathlib import Path

import pytest

from conftest import FOUR_DISHES, add_stanfood_day, build_unified_tables, make_workspace, point_pipeline_at
from pipeline import common

PIPELINE = Path(__file__).parents[1]
UNIFIED_TABLES = ["source_rows", "collector_slots", "offerings", "source_coverage", "services", "source_runs",
                  "dishes", "dish_presence"]


def file_hashes(directory: Path) -> dict[str, str]:
    return {path.relative_to(directory).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(directory.rglob("*")) if path.is_file()}


# ---------------------------------------------------------------- fail loudly (spec test 10)

def test_unknown_hall_label_stops_the_build(workspace):
    add_stanfood_day(workspace, "2025-02-05", {("moonbase", "lunch"): FOUR_DISHES})
    with pytest.raises(SystemExit, match=r"stanfood/raw/2025-02-05\.json: unknown hall label 'moonbase'"):
        build_unified_tables()


def test_unknown_meal_label_stops_the_build(workspace):
    add_stanfood_day(workspace, "2025-02-05", {("stern", "supper"): FOUR_DISHES})
    with pytest.raises(SystemExit, match=r"stanfood/raw/2025-02-05\.json: unknown meal label 'supper'"):
        build_unified_tables()


@pytest.mark.parametrize("token, message", [("GLUTEN", "unknown allergen token 'GLUTEN'"),
                                            ("pescatarian", "unknown diet tag 'pescatarian'")])
def test_unknown_tag_token_stops_the_build(workspace, token, message):
    path = workspace.data / "external-datasets/stanfood/raw/2024-11-04.json"
    day = json.loads(path.read_text())
    next(iter(day["value"]["foods"].values()))["allergens"].append(token)
    path.write_text(json.dumps(day))
    with pytest.raises(SystemExit, match=rf"stanfood/raw/2024-11-04\.json: {message}"):
        build_unified_tables()


def test_truncated_json_file_stops_the_build(workspace):
    path = workspace.data / "data/menus/2026-11-02.json"
    path.write_text(path.read_text()[:500])  # as if read while the collector was writing it
    with pytest.raises(SystemExit, match=r"data/menus/2026-11-02\.json: not valid JSON"):
        build_unified_tables()


def test_missing_source_directory_stops_the_build(workspace):
    shutil.rmtree(workspace.data / "external-datasets/stanfood")
    with pytest.raises(SystemExit, match="input directory not found.*stanfood"):
        build_unified_tables()


def test_dish_without_a_name_stops_the_build(workspace):
    path = workspace.data / "external-datasets/Deanbarrow10__savor/stanford_inventory.json"
    menu = json.loads(path.read_text())
    menu["items"][0]["name"] = "  "
    path.write_text(json.dumps(menu))
    with pytest.raises(SystemExit, match="stanford_inventory.json: a dish with an empty name"):
        build_unified_tables()


# ---------------------------------------------------------------- determinism (spec test 11)

def test_two_builds_write_identical_files(tmp_path, monkeypatch):
    hashes = []
    for name in ["first", "second"]:
        workspace = make_workspace(tmp_path / name)
        point_pipeline_at(workspace, monkeypatch)
        build_unified_tables()
        hashes.append(file_hashes(workspace.build))
    assert len(hashes[0]) == 15  # 7 source files, the slots, 1_inputs.json, and two tables each for stages 2-4
    assert hashes[0] == hashes[1]


# ---------------------------------------------------------------- read-only inputs (spec test 12)

def test_build_leaves_the_data_directory_unchanged(workspace):
    before = file_hashes(workspace.data)
    build_unified_tables()
    assert file_hashes(workspace.data) == before
    assert sorted(path.name for path in workspace.data.iterdir()) == ["data", "external-datasets"]


def test_writers_refuse_a_path_inside_the_data_directory(workspace, monkeypatch):
    inside = workspace.data / "data" / "unified"
    with pytest.raises(SystemExit, match="refusing to write inside the data directory"):
        common.write_json(inside / "x.json", {})
    with pytest.raises(SystemExit, match="refusing to write inside the data directory"):
        common.write_text(inside / "x.md", "text")
    # The table writers take their location from the build directory, so point that inside the data directory.
    monkeypatch.setenv("DINING_BUILD_DIR", str(inside))
    with pytest.raises(SystemExit, match="refusing to write inside the data directory"):
        common.write_rows("collector_slots", "1_collector_slots.parquet", [])
    con = common.connect()
    with pytest.raises(SystemExit, match="refusing to write inside the data directory"):
        common.write_table(con, "source_runs", "SELECT 1 ORDER BY 1")
    con.close()
    assert not inside.exists()


def test_build_modules_import_no_network_library():
    # Everything build.py can run. tools/pipeline/annotate/ holds the explicit, separate steps that the
    # build never runs (one of them downloads a taxonomy); tests are not part of the build.
    network = {"urllib", "http", "socket", "ssl", "ftplib", "smtplib", "requests", "httpx", "aiohttp", "urllib3", "websockets"}
    offenders = []
    for path in sorted(PIPELINE.rglob("*.py")):
        if {"annotate", "tests"} & set(path.relative_to(PIPELINE).parts):
            continue
        for node in ast.walk(ast.parse(path.read_text())):
            names = [alias.name for alias in node.names] if isinstance(node, ast.Import) else \
                    [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            offenders += [f"{path.name}: {name}" for name in names if name.split(".")[0] in network]
    assert offenders == []


# ---------------------------------------------------------------- schema (spec test 13)

def test_every_written_table_matches_schema_csv(con, built_workspace):
    schema = {}
    with open(built_workspace.reference / "schema.csv", newline="") as handle:
        for row in csv.DictReader(handle):
            assert row["provenance"] in common.PROVENANCE_CLASSES, row
            assert row["description"].strip(), row
            assert row["type"] in common.ARROW_TYPES, row
            schema.setdefault(row["table"], []).append((row["column"], row["type"]))
    for table in UNIFIED_TABLES:
        written = [(name, kind) for name, kind, *_ in con.execute(f"DESCRIBE {table}").fetchall()]
        assert written == schema[table], table
        common.check_schema(table)  # the build's own check agrees


def test_table_that_differs_from_schema_csv_stops_the_build(workspace):
    path = workspace.reference / "schema.csv"
    path.write_text(path.read_text().replace("offerings,position,INTEGER", "offerings,position,BIGINT"))
    with pytest.raises(SystemExit, match="2_offerings.parquet does not match reference/schema.csv"):
        build_unified_tables()


def test_inputs_file_lists_every_file_opened(con, built_workspace):
    inputs = json.loads((built_workspace.build / "1_inputs.json").read_text())
    data_files = file_hashes(built_workspace.data)
    listed = {entry["path"]: entry["sha256"] for entry in inputs["files"]}
    # Every fixture file is opened except NeilMin's live/ forecast.
    assert listed == {path: digest for path, digest in data_files.items() if "/live/" not in path}
    assert len(inputs["inputs_sha256"]) == 64


def test_curated_reference_files_pass_the_build_checks(tmp_path, monkeypatch):
    # The tests above run on the frozen seed schedule. This one builds with the curated files as
    # they are in tools/pipeline/reference/, so an overlap or a typo there is caught without the raw data.
    workspace = make_workspace(tmp_path)
    shutil.rmtree(workspace.reference)
    shutil.copytree(PIPELINE / "reference", workspace.reference)
    point_pipeline_at(workspace, monkeypatch)
    build_unified_tables()
