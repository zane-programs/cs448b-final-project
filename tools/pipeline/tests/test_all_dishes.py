"""Stage 7, public/data/all_dishes.csv (docs/all-dishes-csv.md).

The rules are tested one by one on hand-written rows, then the whole stage is run on the
synthetic fixtures: first with no fact tables (everything that needs them must be the
missing-data marker, never a guess), then with made-up fact tables.
"""
import csv
import datetime
import json

import pytest

from conftest import point_pipeline_at
from pipeline import all_dishes, diet
from pipeline.annotate import apply_review, ingest_model_output
from test_diet import diet_workspace  # noqa: F401  (a fixture: the synthetic data built through stage 5b)

MISSING = all_dishes.MISSING


# ---------------------------------------------------------------- the parser's notes

def test_allergen_notes_and_halal_marks_are_not_ingredients():
    text = "soy sauce (soy, wheat), [halal] beef, cheese ( milk ), tamari [soy], [NON-HALAL] chicken"
    assert diet.leaf_terms(text) == ["soy sauce", "beef", "cheese", "tamari", "chicken"]


def test_a_contains_bracket_keeps_the_item_and_adds_what_it_names():
    assert diet.leaf_terms("soup base (contains celery, mushroom), cheese (contains coconut)") == \
        ["soup base", "celery", "mushroom", "cheese (contains coconut)"]


def test_a_bracket_that_is_not_only_allergen_names_is_kept():
    assert diet.leaf_terms("mayonnaise (vegan), dry white wine (alcohol)") == ["mayonnaise (vegan)", "dry white wine (alcohol)"]
    assert diet.leaf_terms("white sauce (cream, butter, flour [wheat])") == ["cream", "butter", "flour"]


# ---------------------------------------------------------------- one ingredient list

def fact(canonical, alcohol="no", root="no", gluten="no", allergens=()):
    return {"canonical": canonical, "alcohol": alcohol, "root": root, "gluten": gluten, "allergens": list(allergens)}


TERM_FACTS = {"onions": fact("onion", root="yes"), "onion": fact("onion", root="yes"), "rice": fact("rice"),
              "soy sauce": fact("soy sauce", gluten="yes", allergens=["SOY", "WHEAT"]),
              "vegetable broth": fact("vegetable broth", root="maybe", gluten="maybe"),
              "mirin": fact("mirin", alcohol="yes"), "see packaging": fact("")}
IS_INGREDIENT = {term: term != "see packaging" for term in TERM_FACTS}


def read(text):
    return all_dishes.read_list(text, diet.leaf_terms(text), IS_INGREDIENT, TERM_FACTS)


def test_a_usable_list_gives_canonical_names_once_each_in_order():
    result = read("Rice, onions, onion, soy sauce (soy, wheat), see packaging")
    assert result["usable"] and result["ingredients"] == ["rice", "onion", "soy sauce"]
    assert (result["root"], result["gluten"], result["alcohol"]) == ("yes", "yes", "no")
    assert result["allergens"] == ["SOY", "WHEAT"]


def test_the_kitchens_allergen_notes_count():
    result = read("rice (wheat), onions [ Soy , tree nuts ]")
    assert result["allergens"] == ["SOY", "TREENUTS", "WHEAT"] and result["gluten"] == "yes"
    assert result["ingredients"] == ["rice", "onion"]


def test_a_maybe_term_makes_the_list_maybe_unless_another_term_is_yes():
    assert read("rice, vegetable broth")["root"] == "maybe"
    assert read("rice, vegetable broth, onion")["root"] == "yes"
    assert read("rice")["root"] == "no"


@pytest.mark.parametrize("text, problem", [
    ("** No Alliums: this includes onion, onions", "notice"),
    ("Please refer to dining hall chef or manager", "notice"),
    ("rice, onions) Free from the top food allergens", "notice"),
    ("rice, sauce (onion, mirin", "brackets"),
    ("Gluten Free Bread Sliced Turkey Sliced Ham Roasted Vegetables (onion, rice) Sliced Cheese", "run_on"),
    ("sliced bread, alternative milk, vegan yogurt", "notice"),
    ("rice, dragon fruit", "unannotated"),
    ("see packaging", "no_items"),
])
def test_a_list_that_fails_a_check_is_not_usable(text, problem):
    assert read(text) == {"usable": False, "problem": problem}


def test_halal_marks_are_read_from_the_text():
    assert read("[halal] rice")["says_halal"] and not read("[halal] rice")["says_not_halal"]
    assert read("[ NON-HALAL ] rice")["says_not_halal"] and not read("[non-halal] rice")["says_halal"]


# ---------------------------------------------------------------- one row

def menu_row(**changes):
    row = {"date": datetime.date(2026, 11, 3), "hall": "Wilbur", "meal": "Lunch", "is_weekend": False,
           "dish_key": "jade fried rice", "dish_name": "Jade Fried Rice", "source": "collector", "ingredients": None,
           "allergens": ["SOY"], "is_vegetarian": True, "is_vegan": False, "is_gluten_free": False, "is_halal": None,
           "recipe_code": "R1", "in_default_scope": True, "name_marker": None,
           "final_vegetarian": "yes", "final_vegetarian_basis": "own_list", "final_vegan": "no",
           "final_vegan_basis": "own_list", "det_contains": ["egg"], "review_contains": None, "n_lists": 1, "n_pork_lists": 0,
           "review_vegetarian": None, "review_vegan": None}
    return {**row, **changes}


def as_dict(row, own=None, dish=None):
    return dict(zip(all_dishes.COLUMNS, all_dishes.csv_row(row, own, dish)))


def test_labels_are_what_was_published_and_missing_is_the_marker():
    line = as_dict(menu_row())
    assert (line["labeled_veg"], line["labeled_vgn"], line["labeled_glf"], line["labeled_hal"]) == ("true", "false", "false", MISSING)
    assert (line["source"], line["data_via"], line["recipe_code"], line["labeled_allergens"]) == ("rde", "collector", "R1", '["SOY"]')
    stanfood = as_dict(menu_row(source="stanfood", is_vegan=None, is_gluten_free=None, recipe_code=None, allergens=None))
    assert (stanfood["labeled_vgn"], stanfood["labeled_glf"], stanfood["recipe_code"], stanfood["labeled_allergens"]) == (MISSING,) * 4
    assert (stanfood["source"], stanfood["data_via"]) == ("stanfood", "")


def test_no_list_is_an_empty_array_only_where_the_source_publishes_lists():
    assert as_dict(menu_row())["ingredients"] == "[]"
    assert as_dict(menu_row(source="stanfood"))["ingredients"] == MISSING
    assert as_dict(menu_row(ingredients="x"), own={"usable": False, "problem": "brackets"})["ingredients"] == MISSING
    assert as_dict(menu_row(ingredients="rice, onions"), own=read("rice, onions"))["ingredients"] == '["rice","onion"]'


def test_weekend_breakfast_and_lunch_are_brunch():
    meals = {(meal, weekend): as_dict(menu_row(meal=meal, is_weekend=weekend))["meal"]
             for meal in ("Breakfast", "Lunch", "Dinner") for weekend in (False, True)}
    assert meals == {("Breakfast", False): "breakfast", ("Lunch", False): "lunch", ("Dinner", False): "dinner",
                     ("Breakfast", True): "brunch", ("Lunch", True): "brunch", ("Dinner", True): "dinner"}


def test_inferred_veg_never_repeats_the_published_tag():
    line = as_dict(menu_row(final_vegetarian_basis="published_tag"))
    assert (line["inferred_veg"], line["inferred_meat"]) == (MISSING, MISSING)
    line = as_dict(menu_row())
    assert (line["inferred_veg"], line["inferred_meat"], line["inferred_vgn"], line["inferred_animal_products"]) == \
        ("true", "false", "false", "true")
    unknown = as_dict(menu_row(final_vegetarian="unknown", final_vegan="varies"))
    assert (unknown["inferred_veg"], unknown["inferred_vgn"]) == (MISSING, MISSING)


def test_an_animal_product_named_by_the_dish_reviewer_makes_a_yes_from_the_lists_unknown():
    line = as_dict(menu_row(final_vegan="yes", det_contains=[], review_contains=["pork", "poultry"]))
    assert (line["inferred_veg"], line["inferred_vgn"], line["inferred_meat"], line["inferred_pork"]) == (MISSING, MISSING, MISSING, "true")
    line = as_dict(menu_row(final_vegan="yes", det_contains=[], review_contains=["egg"]))
    assert (line["inferred_veg"], line["inferred_vgn"]) == ("true", MISSING)


def test_columns_do_not_contradict_each_other():
    fish = {"pork": "no", "alcohol": "no", "root": "no", "gluten": "no", "allergens": ["FISH", "WHEAT"]}
    line = as_dict(menu_row(final_vegan="yes", det_contains=[]), dish=fish)
    assert (line["inferred_veg"], line["inferred_vgn"], line["inferred_glf"], line["inferred_hal"]) == (MISSING, MISSING, "false", MISSING)
    milk = {**fish, "allergens": ["MILK"]}
    line = as_dict(menu_row(final_vegan="yes", det_contains=[]), dish=milk)
    assert (line["inferred_veg"], line["inferred_vgn"], line["inferred_hal"]) == ("true", MISSING, MISSING)


def test_the_meat_categories_are_those_of_categories_csv():
    with open(all_dishes.common.REPO / "data" / "annotations" / "diet" / "categories.csv", newline="") as handle:
        assert {row["category"] for row in csv.DictReader(handle) if row["kind"] == "meat"} == all_dishes.MEAT


def test_facts_come_from_the_rows_own_list_and_the_dish_review():
    dish = {"pork": "no", "alcohol": "no", "root": "no", "gluten": "cannot_tell", "allergens": ["EGG"]}
    own = as_dict(menu_row(ingredients="rice, vegetable broth"), own=read("rice, vegetable broth"), dish=dish)
    # the reviewer rules out what the list only doubts (root), and its own doubt stands (gluten)
    assert (own["inferred_root"], own["inferred_glf"], own["inferred_alcohol"]) == ("false", MISSING, "false")
    assert (own["inferred_allergens"], own["inference_basis"]) == ('["EGG"]', "own_ingredients")
    # a "yes" from either side wins
    yes = as_dict(menu_row(ingredients="rice"), own=read("rice"), dish={**dish, "root": "yes"})
    assert yes["inferred_root"] == "true"
    # a "no" from the list does not outweigh the reviewer's doubt; with no review it stands
    assert as_dict(menu_row(ingredients="rice"), own=read("rice"), dish=dish)["inferred_glf"] == MISSING
    assert as_dict(menu_row(ingredients="rice"), own=read("rice"))["inferred_glf"] == "true"
    # without a usable list the dish review is all there is
    borrowed = as_dict(menu_row(source="stanfood"), dish=dish)
    assert (borrowed["inferred_root"], borrowed["inferred_allergens"], borrowed["inference_basis"]) == ("false", '["EGG"]', "dish_ingredients")
    assert as_dict(menu_row(source="stanfood", n_lists=0), dish=dish)["inference_basis"] == "dish_name"
    # a reviewer's empty allergen list means "nothing certain", so the row has no value
    assert as_dict(menu_row(source="stanfood"), dish={**dish, "allergens": []})["inferred_allergens"] == MISSING
    nothing = as_dict(menu_row(source="stanfood", n_lists=0))
    assert (nothing["inferred_root"], nothing["inferred_allergens"], nothing["inference_basis"]) == (MISSING, MISSING, "none")


def test_a_label_the_diet_stage_took_from_a_notice_is_not_used():
    notice = {"usable": False, "problem": "notice"}
    line = as_dict(menu_row(ingredients="** No Alliums"), own=notice)
    assert (line["inferred_veg"], line["inferred_vgn"]) == (MISSING, MISSING)
    line = as_dict(menu_row(ingredients="** No Alliums", review_vegetarian="yes", review_vegan="cannot_tell"), own=notice)
    assert (line["inferred_veg"], line["inferred_vgn"]) == ("true", MISSING)


def test_pork():
    meat = dict(final_vegetarian="no", final_vegan="no")
    own_list = dict(**meat, ingredients="x")
    assert as_dict(menu_row(**own_list, det_contains=["pork"]))["inferred_pork"] == "true"
    assert as_dict(menu_row())["inferred_pork"] == "false"  # vegetarian
    assert as_dict(menu_row(**meat, det_contains=["poultry"]))["inferred_pork"] == "false"
    assert as_dict(menu_row(**meat, det_contains=["meat_unspecified"]))["inferred_pork"] == MISSING  # "sausage"
    cannot_tell = {"pork": "cannot_tell", "alcohol": "no", "root": "no", "gluten": "no", "allergens": []}
    assert as_dict(menu_row(**meat, det_contains=["poultry"]), dish=cannot_tell)["inferred_pork"] == MISSING
    assert as_dict(menu_row(**meat, det_contains=[]), dish={**cannot_tell, "pork": "yes"})["inferred_pork"] == "true"
    # a row without its own list: pork in every list of the dish counts, pork in only some is not known
    assert as_dict(menu_row(**meat, det_contains=["pork"], n_lists=2, n_pork_lists=2))["inferred_pork"] == "true"
    assert as_dict(menu_row(**meat, det_contains=["pork"], n_lists=2, n_pork_lists=1))["inferred_pork"] == MISSING


def test_halal_is_only_inferred_where_ingredients_can_say():
    no_alcohol = {"pork": "no", "alcohol": "no", "root": "no", "gluten": "no", "allergens": []}
    vegan = dict(final_vegan="yes", det_contains=[])
    assert as_dict(menu_row(**vegan), dish=no_alcohol)["inferred_hal"] == "true"  # no animal product, no alcohol
    assert as_dict(menu_row(), dish=no_alcohol)["inferred_hal"] == MISSING  # egg: the halls mark some dairy and egg dishes not halal
    assert as_dict(menu_row(**vegan), dish={**no_alcohol, "alcohol": "yes"})["inferred_hal"] == "false"
    doubtful = {**read("rice"), "alcohol": "maybe"}  # as a list with vanilla extract would be
    assert as_dict(menu_row(**vegan, ingredients="x"), own=doubtful, dish=no_alcohol)["inferred_hal"] == MISSING
    meat = dict(final_vegetarian="no", final_vegan="no")
    assert as_dict(menu_row(**meat, det_contains=["pork"], ingredients="x"), dish=no_alcohol)["inferred_hal"] == "false"
    assert as_dict(menu_row(**meat, det_contains=["poultry"]), dish=no_alcohol)["inferred_hal"] == MISSING
    marked = menu_row(**meat, det_contains=["poultry"], ingredients="[halal] rice")
    assert as_dict(marked, own=read("[halal] rice"), dish=no_alcohol)["inferred_hal"] == "true"
    assert as_dict(marked, own=read("[non-halal] rice"), dish=no_alcohol)["inferred_hal"] == "false"


def test_a_name_that_says_not_halal_is_a_published_label():
    assert as_dict(menu_row(name_marker="not_halal"))["labeled_hal"] == "false"
    assert as_dict(menu_row(name_marker="not_halal", is_halal=True))["labeled_hal"] == "true"  # the tag field is kept as published


def test_only_names_in_one_case_are_recapitalized():
    assert all_dishes.display_name("LOMO DE CERDO ADOBADO") == "Lomo De Cerdo Adobado"
    assert all_dishes.display_name("chef's hot dog") == "Chef's Hot Dog"
    assert all_dishes.display_name("BiBimBap Bar") == "BiBimBap Bar"


# ---------------------------------------------------------------- the stage, on the fixtures

def read_output(workspace) -> list[dict]:
    with open(workspace.public / "all_dishes.csv", newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == all_dishes.COLUMNS
        return list(reader)


def test_the_stage_on_the_fixtures(diet_workspace, monkeypatch):  # noqa: F811
    point_pipeline_at(diet_workspace, monkeypatch)
    all_dishes.run()
    rows = read_output(diet_workspace)

    # sorted as documented, and one row per date, meal, hall and dish
    keys = [(r["date"], all_dishes.MEAL_ORDER.index(r["meal"]), r["dining_hall"], r["dish_name"]) for r in rows]
    assert keys == sorted(keys) and len(set(keys)) == len(keys)
    # weekends have no breakfast or lunch
    assert not [r for r in rows if datetime.date.fromisoformat(r["date"]).weekday() >= 5 and r["meal"] in ("breakfast", "lunch")]
    # with no fact tables nothing is guessed
    assert {r["inferred_root"] for r in rows} == {MISSING} and {r["inference_basis"] for r in rows} <= {"dish_ingredients", "none"}
    assert {r["ingredients"] for r in rows} <= {MISSING, "[]"}
    for column in ("labeled_veg", "labeled_vgn", "labeled_glf", "labeled_hal", "inferred_veg", "inferred_vgn"):
        assert {r[column] for r in rows} <= {"true", "false", MISSING}

    # every term and dish is on a worklist; made-up facts for all of them then fill the file
    worklists = diet_workspace.build / "worklists"
    terms = [json.loads(line) for line in (worklists / "term_facts.todo.jsonl").read_text().splitlines()]
    dishes = [json.loads(line) for line in (worklists / "dish_facts.todo.jsonl").read_text().splitlines()]
    assert terms and dishes and "allergen_sets" not in dishes[0]
    folder = diet_workspace.annotations / "diet"
    (folder / all_dishes.TERM_FACTS).write_text(
        ",".join(all_dishes.FILES["term_facts"][1]) + "\n"
        + "".join(f'"{t["term"]}","{diet.fold_plural(t["term"])}",no,no,no,,test,,,,\n' for t in terms))
    (folder / all_dishes.DISH_FACTS).write_text(
        ",".join(all_dishes.FILES["dish_facts"][1]) + "\n"
        + "".join(f'"{d["dish_key"]}",no,no,yes,cannot_tell,MILK,test,,,,\n' for d in dishes))
    try:
        all_dishes.run()
        rows = read_output(diet_workspace)
        with_lists = [r for r in rows if r["inference_basis"] == "own_ingredients"]
        assert with_lists and all(json.loads(r["ingredients"]) for r in with_lists)
        assert {r["inferred_root"] for r in rows} == {"true"}  # the review's yes wins everywhere
        assert {r["inferred_allergens"] for r in rows} == {'["MILK"]'}
        assert not (worklists / "term_facts.todo.jsonl").read_text()

        # ingredients.csv has a row for every name the ingredients column uses
        with open(diet_workspace.public / "ingredients.csv", newline="") as handle:
            known = {row["ingredient"] for row in csv.DictReader(handle)}
        assert {name for r in with_lists for name in json.loads(r["ingredients"])} <= known

        all_dishes.run(check=True)
        (diet_workspace.public / "all_dishes.csv").write_text("date\n")
        with pytest.raises(SystemExit):
            all_dishes.run(check=True)
        all_dishes.run()
        (diet_workspace.public / "ingredients.csv").write_text("ingredient\n")
        with pytest.raises(SystemExit):
            all_dishes.run(check=True)
    finally:  # the workspace is shared with the diet tests
        (folder / all_dishes.TERM_FACTS).unlink()
        (folder / all_dishes.DISH_FACTS).unlink()


def test_the_ingredient_table_rolls_terms_up_to_one_name(tmp_path, monkeypatch):
    monkeypatch.setenv("DINING_BUILD_DIR", str(tmp_path))
    (tmp_path / "diet_terms.csv").write_text(
        "term,is_ingredient,contains\n"
        "dijon mustard,true,\n"
        "dijon mustard (alcohol),true,\n"
        "bacon bits,true,pork\n"
        "bacon,true,pork;other_animal\n"
        "see packaging,false,\n")

    def fact(name, alcohol="no", gluten="no"):
        return {"canonical": name, "alcohol": alcohol, "root": "no", "gluten": gluten}

    text = all_dishes.ingredients_text({
        "dijon mustard": fact("dijon mustard", alcohol="maybe"), "dijon mustard (alcohol)": fact("dijon mustard", alcohol="yes"),
        "bacon bits": fact("bacon", gluten="maybe"), "bacon": fact("bacon"), "see packaging": fact("")})
    # one row per name: categories are joined, "yes" wins, and a "maybe" with no "yes" is missing
    assert text.splitlines() == ["ingredient,contains,gluten,alcohol,root",
                                 'bacon,"[""other_animal"",""pork""]",__ZMD,false,false',
                                 "dijon mustard,[],false,true,false"]


# ---------------------------------------------------------------- a reviewer's corrections

def test_a_review_replaces_a_models_row_and_says_so(workspace):
    folder = workspace.annotations / "diet"
    (folder / "reviews").mkdir(parents=True)
    columns = all_dishes.FILES["term_facts"][1]
    (folder / all_dishes.TERM_FACTS).write_text(
        ",".join(columns) + "\n"
        "mirin,mirin,no,no,no,,llm:claude-haiku-5-5,term_facts.v1.run1 batch_001,A seasoning.,2026-11-30,\n"
        "rice,rice,no,no,no,,human,,Checked.,2026-11-30,zane\n")
    correction = {"term": "mirin", "justification": "Mirin is a rice wine.", "canonical": "mirin", "alcohol": "yes",
                  "root": "no", "gluten": "no", "allergens": []}
    (folder / "reviews" / "fix.jsonl").write_text(json.dumps(correction) + "\n")
    assert apply_review.main(["term_facts", "v1", "fix.jsonl", "--model", "claude-sonnet-5-5"], today="2026-12-01") == 0
    table = all_dishes.read_table("term_facts")
    assert table["mirin"]["alcohol"] == "yes" and table["mirin"]["method"] == "llm:claude-sonnet-5-5"
    assert table["mirin"]["method_detail"] == "review fix.jsonl; replaced llm:claude-haiku-5-5 (term_facts.v1.run1 batch_001)"

    # a person's row, an unknown key or a value outside the vocabulary: refused, and nothing is written
    before = (folder / all_dishes.TERM_FACTS).read_text()
    for bad in ({**correction, "term": "rice"}, {**correction, "term": "quinoa"}, {**correction, "alcohol": "sometimes"}):
        (folder / "reviews" / "bad.jsonl").write_text(json.dumps(bad) + "\n")
        assert apply_review.main(["term_facts", "v1", "bad.jsonl", "--model", "claude-sonnet-5-5"]) == 1
        assert (folder / all_dishes.TERM_FACTS).read_text() == before


def test_the_ingest_refuses_facts_outside_the_vocabulary():
    line = {"term": "mirin", "justification": "A rice wine.", "canonical": "mirin", "alcohol": "yes", "root": "no",
            "gluten": "no", "allergens": ["SOY"]}
    ingest_model_output.check_line("term_facts", line)
    for bad in ({"alcohol": "cannot_tell"}, {"allergens": ["NUTS"]}, {"allergens": ["SOY", "SOY"]}, {"canonical": "Mirin"}):
        with pytest.raises(ingest_model_output.Refused):
            ingest_model_output.check_line("term_facts", {**line, **bad})
    dish = {"dish_key": "x", "justification": "Plain.", "pork": "cannot_tell", "alcohol": "no", "root": "no",
            "gluten": "no", "allergens": []}
    ingest_model_output.check_line("dish_facts", dish)
    with pytest.raises(ingest_model_output.Refused):
        ingest_model_output.check_line("dish_facts", {**dish, "root": "maybe"})
