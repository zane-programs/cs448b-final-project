"""Tests for the file logic only: uv run --with pytest pytest pipeline/annotate/label_app"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import server

SPEC = server.TASKS["ingredients"]
ITEMS = [{"term": "butter", "stratum": "a"}, {"term": "gelatin", "stratum": "b"}, {"term": "tofu", "stratum": "c"}]


def label(item, **payload):
    return server.build_row("ingredients", item, payload, "tester", "2026-01-01")


def save(path, item, **payload):
    server.save_row(path, SPEC["header"], SPEC["key"], label(item, **payload))


@pytest.fixture
def out(tmp_path):
    path = tmp_path / "out.csv"
    server.ensure_output(path, SPEC["header"])
    return path


def test_resume_skips_labelled_items(out):
    save(out, ITEMS[0], contains=["dairy"])
    assert server.first_unlabelled("ingredients", ITEMS, server.read_rows(out)) == 1


def test_label_is_on_disk_after_one_call(out):
    save(out, ITEMS[0], contains=["dairy", "egg"], note="hi")
    row = server.read_rows(out)[0]
    assert row["term"] == "butter" and row["contains"] == "dairy;egg" and row["stratum"] == "a"


def test_relabelling_replaces_not_duplicates(out):
    save(out, ITEMS[0], contains=["dairy"])
    save(out, ITEMS[1], contains=["other_animal"])
    save(out, ITEMS[0], contains=[])
    rows = server.read_rows(out)
    assert [r["term"] for r in rows] == ["butter", "gelatin"]
    assert rows[0]["contains"] == ""


def test_unknown_category_is_rejected():
    with pytest.raises(ValueError):
        label(ITEMS[0], contains=["unicorn"])


def test_path_outside_repo_is_refused():
    with pytest.raises(SystemExit):
        server.safe_path("/etc/passwd")
