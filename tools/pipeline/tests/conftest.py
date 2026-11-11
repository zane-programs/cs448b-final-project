"""Shared fixtures: every test runs the real build on a private copy of the synthetic data tree.

fixtures/dining_data/  a tiny data directory in the real layout and file formats. Every dish name
                       is invented; no raw data is in the repository. What each file contains is
                       described next to the tests that rely on it.
fixtures/reference/    a frozen copy of the seed hall schedule and calendar (agents/data-pipeline.md
                       §4.4), so that the schedule tests check the mechanism and do not change
                       when the curated schedule in tools/pipeline/reference/ is edited.

Nothing here touches the network, the clock, or the real data directory.
"""
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from pipeline import build, common

FIXTURES = Path(__file__).parent / "fixtures"
REAL_REFERENCE = Path(__file__).parents[1] / "reference"


def make_workspace(root: Path) -> SimpleNamespace:
    """Copy the fixture data tree and the reference files into `root`; nothing is built yet."""
    workspace = SimpleNamespace(data=root / "dining_data", reference=root / "reference", build=root / "build",
                                public=root / "public_data", annotations=root / "annotations",
                            collected=root / "collected")  # the Action's archive: absent unless a test adds it
    shutil.copytree(FIXTURES / "dining_data", workspace.data)
    shutil.copytree(REAL_REFERENCE, workspace.reference)
    for file in (FIXTURES / "reference").iterdir():  # the frozen seed schedule replaces the curated one
        shutil.copy(file, workspace.reference / file.name)
    return workspace


def point_pipeline_at(workspace: SimpleNamespace, monkeypatch) -> None:
    monkeypatch.setenv("DINING_DATA_DIR", str(workspace.data))
    monkeypatch.setenv("DINING_REFERENCE_DIR", str(workspace.reference))
    monkeypatch.setenv("DINING_BUILD_DIR", str(workspace.build))
    monkeypatch.setenv("DINING_PUBLIC_DIR", str(workspace.public))
    monkeypatch.setenv("DINING_ANNOTATIONS_DIR", str(workspace.annotations))
    monkeypatch.setenv("DINING_COLLECTED_DIR", str(workspace.collected))


def build_unified_tables() -> None:
    """Stages 1-4. The later stages belong to other test modules."""
    build.run(last="4")


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """A fresh, unbuilt workspace for a test that changes the inputs before building."""
    workspace = make_workspace(tmp_path)
    point_pipeline_at(workspace, monkeypatch)
    return workspace


@pytest.fixture(scope="session")
def built_workspace(tmp_path_factory):
    """The unchanged fixtures, built once and shared by the tests that only read the result."""
    workspace = make_workspace(tmp_path_factory.mktemp("built"))
    with pytest.MonkeyPatch.context() as monkeypatch:
        point_pipeline_at(workspace, monkeypatch)
        build_unified_tables()
    return workspace


@pytest.fixture
def con(built_workspace, monkeypatch):
    """A DuckDB connection with the views of the shared build."""
    point_pipeline_at(built_workspace, monkeypatch)
    connection = common.connect()
    yield connection
    connection.close()


def rows(connection, query: str) -> list[tuple]:
    return connection.execute(query).fetchall()


def add_stanfood_day(workspace: SimpleNamespace, date: str, services: dict[tuple[str, str], list[str]]) -> None:
    """Write one Stanfood day file: {(hall label, meal label): [dish names]}. Foods carry no tags."""
    foods, day_rows = {}, []
    for (hall, meal), names in services.items():
        for name in names:
            food_id = "test-" + name.lower().replace(" ", "-")
            foods[food_id] = {"allergens": [], "name": name, "photo": None}
            day_rows.append([food_id, hall, meal])
    path = workspace.data / "external-datasets" / "stanfood" / "raw" / f"{date}.json"
    path.write_text(json.dumps({"status": "success", "value": {"favorites": [], "foods": foods, "rows": day_rows}}))


FOUR_DISHES = ["Test Dish One", "Test Dish Two", "Test Dish Three", "Test Dish Four"]
