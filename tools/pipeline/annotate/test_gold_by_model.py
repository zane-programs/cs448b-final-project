import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import gold_by_model as g  # noqa: E402


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


@pytest.fixture
def gold(tmp_path):
    write_jsonl(tmp_path / "ingredient_sample.v1.jsonl", [
        {"term": "butter", "n_occurrences": 3, "examples": ["butter, salt"], "stratum": "s1"},
        {"term": "salt", "n_occurrences": 9, "examples": ["salt"], "stratum": "s2"},
    ])
    write_jsonl(tmp_path / "dish_sample.v1.jsonl", [
        {"dish_key": "pasta", "dish_name": "Pasta", "halls": ["Stern"], "meals": ["Lunch"],
         "n_offerings": 1, "first_date": "2025-01-01", "last_date": "2025-01-01",
         "ingredient_lists": [], "allergen_sets": [], "stratum": "no_list"},
    ])
    return tmp_path


def answer(term, contains=(), may_contain=(), is_ingredient=True):
    return {"term": term, "justification": "x", "is_ingredient": is_ingredient,
            "contains": list(contains), "may_contain": list(may_contain), "unsure": False}


def test_batch_files_never_contain_stratum(gold):
    g.prepare(gold)
    files = list(g.run_dir(gold).glob("*.in.jsonl"))
    assert files
    assert all("stratum" not in f.read_text() for f in files)
    with pytest.raises(SystemExit):
        g.prepare(gold)  # refuses to overwrite


def test_out_of_vocabulary_category_rejects_batch(gold):
    g.prepare(gold)
    out = g.batch_path(gold, "ingredients", 1, "out")
    write_jsonl(out, [answer("butter", ["milk"]), answer("salt")])
    with pytest.raises(g.BatchRejected):
        g.load_answers("ingredients", g.batch_path(gold, "ingredients", 1, "in"), out)
    assert g.ingest(gold) > 0
    assert not (gold / "ingredient_gold.v1.sonnet.csv").exists()


def test_merge_keeps_owner_rows_and_adds_only_missing(gold):
    g.prepare(gold)
    write_jsonl(g.batch_path(gold, "ingredients", 1, "out"),
                [answer("butter", ["dairy"]), answer("salt")])
    write_jsonl(g.batch_path(gold, "dishes", 1, "out"),
                [{"dish_key": "pasta", "justification": "x", "contains": [],
                  "vegetarian": "cannot_tell", "vegan": "cannot_tell"}])
    assert g.ingest(gold, today="2026-11-10") == 0
    owner = gold / "ingredient_gold.v1.csv"
    owner_text = ("term,is_ingredient,contains,may_contain,unsure,annotator,date,stratum,note\r\n"
                  "butter,true,,,false,human,2026-11-09,s1,mine\r\n")
    owner.write_bytes(owner_text.encode())
    g.merge(gold, apply=True)
    after = owner.read_bytes()
    assert after.startswith(owner_text.encode())
    rows = g.read_csv(owner)
    assert [r["term"] for r in rows] == ["butter", "salt"]
    assert rows[0]["annotator"] == "human" and rows[1]["annotator"] == g.ANNOTATOR
    assert len(g.read_csv(gold / "dish_gold.v1.csv")) == 1
    g.merge(gold, apply=True)  # idempotent
    assert owner.read_bytes() == after
