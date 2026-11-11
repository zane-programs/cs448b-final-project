"""Tests for the file logic only: uv run --with pytest pytest tools/pipeline/annotate/label_app"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import server

SPEC = server.TASKS["ingredients"]
ITEMS = [{"term": "butter", "stratum": "a"}, {"term": "gelatin", "stratum": "b"}, {"term": "tofu", "stratum": "c"}]
PROPOSAL = {"is_ingredient": "true", "contains": "dairy", "may_contain": "", "unsure": "false",
            "proposed_by": "sonnet", "justification": "milk fat"}


def review(item, proposal, **payload):
    return server.build_review_row("ingredients", item, proposal, payload, "tester", "2026-01-01")


def save(path, row):
    server.save_row(path, SPEC["header"], SPEC["key"], row)


@pytest.fixture
def out(tmp_path):
    path = tmp_path / "out.csv"
    server.ensure_output(path, SPEC["header"])
    return path


def test_agree_saves_the_proposal_as_final(out):
    save(out, review(ITEMS[0], PROPOSAL, agree=True, note="ok"))
    row = server.read_rows(out)[0]
    assert row["verdict"] == "agree" and row["contains"] == "dairy" and row["reason"] == "ok"
    assert row["proposed_by"] == "sonnet" and row["reviewer"] == "tester"


def test_changed_label_is_corrected_and_keeps_proposed_columns():
    row = review(ITEMS[0], PROPOSAL, contains=["dairy", "egg"])
    assert row["verdict"] == "corrected"
    assert row["contains"] == "dairy;egg" and row["proposed_contains"] == "dairy"


def test_same_label_set_by_hand_counts_as_agree():
    assert review(ITEMS[0], PROPOSAL, contains=["dairy"])["verdict"] == "agree"


def test_missing_proposal_gives_labelled_and_agree_is_refused():
    row = review(ITEMS[1], None, contains=["other_animal"])
    assert row["verdict"] == "labelled" and row["proposed_by"] == "" and row["proposed_contains"] == ""
    with pytest.raises(ValueError):
        review(ITEMS[1], None, agree=True)


def test_resume_skips_reviewed_items(out):
    save(out, review(ITEMS[0], PROPOSAL, agree=True))
    assert server.first_unlabelled("ingredients", ITEMS, server.read_rows(out)) == 1


def test_review_is_on_disk_and_rereview_replaces(out):
    save(out, review(ITEMS[0], PROPOSAL, agree=True))
    save(out, review(ITEMS[1], None, contains=["other_animal"]))
    save(out, review(ITEMS[0], PROPOSAL, contains=[]))
    rows = server.read_rows(out)
    assert [r["term"] for r in rows] == ["butter", "gelatin"]
    assert rows[0]["verdict"] == "corrected" and rows[0]["contains"] == ""


def test_unknown_category_is_rejected():
    with pytest.raises(ValueError):
        review(ITEMS[0], PROPOSAL, contains=["unicorn"])


def test_proposals_accept_gold_and_pipeline_formats(tmp_path):
    gold = tmp_path / "gold.csv"
    gold.write_text("term,is_ingredient,contains,may_contain,unsure,annotator,date,stratum,note\n"
                    "butter,true,dairy,,false,sonnet,2026-01-01,x,milk fat\n")
    table = tmp_path / "table.csv"
    table.write_text("term,contains,method,justification,extra\nbutter,dairy,haiku,from milk,zzz\n")
    g = server.load_proposals("ingredients", gold)["butter"]
    t = server.load_proposals("ingredients", table)["butter"]
    assert (g["proposed_by"], g["justification"]) == ("sonnet", "milk fat")
    assert (t["proposed_by"], t["justification"], t["contains"]) == ("haiku", "from milk", "dairy")
    assert server.load_proposals("ingredients", tmp_path / "missing.csv") == {}


def test_path_outside_repo_is_refused():
    with pytest.raises(SystemExit):
        server.safe_path("/etc/passwd")
