"""The explicit annotation steps around stage 5b: batches, ingesting model output (spec test 21),
the rule that the reference labels never reach a model pass, and the seed flattening.

No model is called: the "model output" here is a small hand-written batch.
"""
import ast
import csv
import json
import shutil
from pathlib import Path

import pytest

from conftest import build_unified_tables
from pipeline import common, diet
from pipeline.annotate import ingest_model_output, make_batches, seed_off
from test_diet import REAL_DIET, add_diet_annotations, read_csv

PIPELINE = Path(__file__).parents[1]

# The hand-written output for a three-term batch, in the order the prompt asks for.
ANSWERS = {
    "chives": {"term": "chives", "justification": "A herb.", "is_ingredient": True, "contains": [],
               "may_contain": [], "policy_class": None},
    "hoisin sauce": {"term": "hoisin sauce", "justification": "A soybean sauce; some brands are not plain.",
                     "is_ingredient": True, "contains": [], "may_contain": ["fish"], "policy_class": None},
    "mystery spice blend": {"term": "mystery spice blend", "justification": "A blend of spices.",
                            "is_ingredient": True, "contains": [], "may_contain": [], "policy_class": None},
}


@pytest.fixture
def batch(workspace):
    """A built fixture workspace whose ingredient worklist is cut down to three terms, made into one batch."""
    folder = add_diet_annotations(workspace)
    shutil.copytree(REAL_DIET / "prompts", folder / "prompts")
    build_unified_tables()
    diet.run()
    worklist = workspace.build / "worklists" / "ingredient_terms.todo.jsonl"
    lines = [line for line in worklist.read_text().splitlines() if json.loads(line)["term"] in ANSWERS]
    assert len(lines) == 3
    worklist.write_text("\n".join(lines) + "\n")
    make_batches.main(["ingredient"])
    run = folder / "runs" / "ingredient.v1.run1"
    return {"run": run, "in": run / "batch_001.in.jsonl", "out": run / "batch_001.out.jsonl",
            "table": folder / "ingredient_terms.v1.csv"}


def write_output(path, answers: list[dict]) -> None:
    path.write_text("".join(json.dumps(answer) + "\n" for answer in answers))


def in_order(batch) -> list[dict]:
    return [dict(ANSWERS[json.loads(line)["term"]]) for line in batch["in"].read_text().splitlines()]


# ---------------------------------------------------------------- the round trip

def test_batches_are_the_worklist_lines_with_a_run_record(batch, workspace):
    worklist = (workspace.build / "worklists" / "ingredient_terms.todo.jsonl").read_text()
    assert batch["in"].read_text() == worklist
    run = json.loads((batch["run"] / "run.json").read_text())
    assert (run["pass"], run["version"], run["run"], run["batches"], run["items"]) == ("ingredient", "v1", 1, 1, 3)


def test_an_accepted_batch_reaches_the_labels(batch, workspace):
    write_output(batch["out"], in_order(batch))
    assert ingest_model_output.main(["ingredient", "v1", "1"], today="2026-11-11") == 0
    added = {row["term"]: row for row in read_csv(batch["table"]) if row["date"] == "2026-11-11"}
    assert set(added) == set(ANSWERS)
    assert added["hoisin sauce"]["may_contain"] == "fish"
    assert added["chives"]["method"] == "llm:claude-haiku-5-5"
    assert added["chives"]["method_detail"] == "ingredient.v1.run1 batch_001"
    diet.run()
    terms = {row["term"]: row for row in read_csv(workspace.build / "diet_terms.csv")}
    assert terms["mystery spice blend"]["method"] == "llm:claude-haiku-5-5"
    con = common.connect()
    assert con.execute("SELECT list_vegetarian, list_vegan FROM diet_lists WHERE ingredients LIKE '%mystery spice%'"
                       ).fetchall() == [("yes", "yes")]   # the lentil stew's list is now fully classified
    con.close()


# ---------------------------------------------------------------- refusals (spec test 21)

def drop_key(answers):
    del answers[0]["policy_class"]


def extra_line(answers):
    answers.append({**answers[0], "term": "not asked"})


def foreign_category(answers):
    answers[0]["contains"] = ["lamb"]


def overlapping_sets(answers):
    answers[0]["contains"], answers[0]["may_contain"] = ["dairy"], ["dairy"]


def keys_out_of_order(answers):
    answers[0] = {"term": answers[0]["term"], "is_ingredient": True, "justification": "x",
                  "contains": [], "may_contain": [], "policy_class": None}


def answered_twice(answers):
    answers[1] = dict(answers[0])


def not_json(answers):
    answers[0] = "{not json"


@pytest.mark.parametrize("spoil, message", [
    (drop_key, "has keys"), (extra_line, "not asked"), (foreign_category, "outside the vocabulary"),
    (overlapping_sets, "overlap"), (keys_out_of_order, "in that order"), (answered_twice, "answered twice"),
    (not_json, "not valid JSON")])
def test_a_spoiled_batch_is_refused_whole_and_the_refusal_names_the_problem(batch, capsys, spoil, message):
    answers = in_order(batch)
    spoil(answers)   # only one line is spoiled; the other two are fine and must not be ingested either
    batch["out"].write_text("".join((a if isinstance(a, str) else json.dumps(a)) + "\n" for a in answers))
    before = batch["table"].read_bytes()
    assert ingest_model_output.main(["ingredient", "v1", "1"], today="2026-11-11") == 1
    printed = capsys.readouterr().out
    assert "REFUSED   batch_001.out.jsonl" in printed and message in printed
    assert batch["table"].read_bytes() == before


def test_a_human_row_is_never_overwritten(batch):
    with open(batch["table"], "a", newline="", encoding="utf-8") as handle:
        handle.write("chives,true,,,,human,ZS,Checked by hand.,2026-11-10,\n")
    write_output(batch["out"], in_order(batch))
    assert ingest_model_output.main(["ingredient", "v1", "1"], today="2026-11-11") == 0
    chives = [row for row in read_csv(batch["table"]) if row["term"] == "chives"]
    assert [(row["method"], row["justification"]) for row in chives] == [("human", "Checked by hand.")]


def test_a_second_ingest_appends_nothing(batch):
    write_output(batch["out"], in_order(batch))
    ingest_model_output.main(["ingredient", "v1", "1"], today="2026-11-11")
    after_first = batch["table"].read_bytes()
    ingest_model_output.main(["ingredient", "v1", "1"], today="2026-11-12")
    assert batch["table"].read_bytes() == after_first


def test_a_changed_prompt_stops_the_ingest(batch, workspace):
    write_output(batch["out"], in_order(batch))
    prompt = workspace.annotations / "diet" / "prompts" / "ingredient.v1.md"
    prompt.write_text(prompt.read_text() + "\nOne more instruction.\n")
    with pytest.raises(SystemExit, match="changed after the batches were made"):
        ingest_model_output.main(["ingredient", "v1", "1"])


def test_the_repeat_run_takes_a_fixed_tenth_of_run_1(workspace):
    folder = add_diet_annotations(workspace, tables=False, seed=False)
    shutil.copytree(REAL_DIET / "prompts", folder / "prompts")
    build_unified_tables()
    diet.run()
    make_batches.main(["ingredient"])
    first = [json.loads(line) for path in sorted((folder / "runs" / "ingredient.v1.run1").glob("*.in.jsonl"))
             for line in path.read_text().splitlines()]
    for path in (folder / "runs" / "ingredient.v1.run1").glob("*.in.jsonl"):
        path.with_name(path.name.replace(".in.", ".out.")).write_text("")
    make_batches.main(["ingredient", "--repeat"])
    repeat = [json.loads(line) for line in (folder / "runs" / "ingredient.v1.run2" / "batch_001.in.jsonl").read_text().splitlines()]
    assert len(repeat) == round(len(first) * 0.1) > 0
    assert all(item in first for item in repeat)


# ---------------------------------------------------------------- the reference labels stay out of the model passes

def test_nothing_from_the_gold_folder_reaches_a_worklist_or_batch(workspace):
    """A check set the labeller has seen checks nothing. Gold files that sample fixture items, with
    a recognisable string in every field, are put where the real ones live; after a build and
    both batch steps, that string appears in no worklist and no batch, and every batch line has
    only the fields of the reviewer's view."""
    folder = add_diet_annotations(workspace, tables=False)
    shutil.copytree(REAL_DIET / "prompts", folder / "prompts")
    gold = folder / "gold"
    gold.mkdir()
    (gold / "ingredient_sample.v1.jsonl").write_text(json.dumps(
        {"term": "hoisin sauce", "n_occurrences": 1, "examples": ["GOLD-SENTINEL example"], "stratum": "GOLD-SENTINEL"}) + "\n")
    (gold / "dish_sample.v1.jsonl").write_text(json.dumps(
        {"dish_key": "craveable grain bowl", "dish_name": "GOLD-SENTINEL", "stratum": "GOLD-SENTINEL"}) + "\n")
    (gold / "ingredient_gold.v1.csv").write_text(
        "term,is_ingredient,contains,may_contain,unsure,annotator,date,stratum,note\n"
        "hoisin sauce,true,fish,,false,owner,2026-11-10,GOLD-SENTINEL,GOLD-SENTINEL note\n")
    (gold / "dish_gold.v1.csv").write_text(
        "dish_key,vegetarian,vegan,contains,annotator,date,stratum,note\n"
        "craveable grain bowl,yes,no,dairy,owner,2026-11-10,GOLD-SENTINEL,GOLD-SENTINEL note\n")
    build_unified_tables()
    diet.run()
    make_batches.main(["ingredient"])
    make_batches.main(["dish_review"])
    written = [*sorted((workspace.build / "worklists").glob("*")), *sorted((folder / "runs").rglob("*.jsonl"))]
    assert len(written) >= 4
    for path in written:
        assert "GOLD-SENTINEL" not in path.read_text(), path
    for path in (folder / "runs").rglob("*.in.jsonl"):
        pass_name = path.parent.name.split(".")[0]
        for line in path.read_text().splitlines():
            assert list(json.loads(line)) == make_batches.PASSES[pass_name]["fields"]


def test_the_prompts_carry_no_reference_label():
    """No owner note or Sonnet justification from the gold folder appears in a prompt. The prompts
    are the spec's text and do name some sampled terms as examples; diet_checks.py reports those
    terms apart from the accuracy figures. This is the list, so that a change to it is noticed."""
    gold = REAL_DIET / "gold"
    notes = [row["note"] for name in ["ingredient_gold.v1.csv", "ingredient_gold.v1.sonnet.csv", "dish_gold.v1.csv"]
             for row in read_csv(gold / name) if len(row["note"]) > 20]
    prompts = " ".join((REAL_DIET / "prompts" / name).read_text() for name in ["ingredient.v1.md", "dish_review.v1.md"])
    assert notes and [note for note in notes if note in prompts] == []
    from pipeline.checks import diet_checks
    assert diet_checks.prompt_quoted_terms() == {"baked chicken", "butternut squash", "deli meats", "lamb", "mirin",
                                                 "pasta", "vegetable soup base"}


# ---------------------------------------------------------------- the network, and the seed

def test_only_seed_off_uses_the_network():
    network = {"urllib", "http", "socket", "ssl", "ftplib", "smtplib", "requests", "httpx", "aiohttp", "urllib3"}
    users = []
    for path in [*sorted((PIPELINE / "annotate").glob("*.py")), PIPELINE / "diet.py", *sorted((PIPELINE / "checks").glob("*.py"))]:
        for node in ast.walk(ast.parse(path.read_text())):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                    [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            if any(name.split(".")[0] in network for name in names):
                users.append(path.name)
    # (label_app/, a server on 127.0.0.1 that is not part of this lane, is a folder of its own and not listed here)
    assert sorted(set(users)) == ["seed_off.py"]


TAXONOMY = """
en:Meat

< en:Meat
en:Poultry

< en:Poultry
en:Chicken thigh, chicken thighs

en:Cheese

< en:Cheese
en:Cheddar cheese
vegetarian:en: maybe

en:Sugar
vegan:en: maybe

< en:Sugar
en:Cane sugar

en:Plant
vegetarian:en: yes
vegan:en: yes

< en:Plant
en:Leek
vegan:en: no

< en:Plant
< en:Sugar
en:Odd syrup
"""


def test_the_seed_takes_categories_from_anchors_and_the_strictest_inherited_value():
    rows = {row["name_norm"]: row for row in seed_off.flatten(TAXONOMY, "ingredients")}
    assert (rows["chicken thighs"]["anchor"], rows["chicken thighs"]["contains"]) == ("en:poultry", "poultry")
    assert (rows["cheddar cheese"]["contains"], rows["cheddar cheese"]["policy_class"]) == ("dairy", "cheese")
    assert rows["cane sugar"]["policy_class"] == "refined_sugar"
    assert (rows["leek"]["vegetarian"], rows["leek"]["vegan"]) == ("yes", "no")      # own value beats the parent's
    assert rows["odd syrup"]["vegan"] == "maybe"                                       # maybe beats yes among parents
    assert rows["odd syrup"]["vegetarian"] == "yes"


def test_the_committed_seed_has_the_documented_columns():
    with open(REAL_DIET / "seed" / "off_terms.csv", newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == seed_off.COLUMNS
        assert sum(1 for _ in reader) > 9000
