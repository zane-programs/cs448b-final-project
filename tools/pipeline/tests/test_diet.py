"""Stage 5b, diet labels: spec tests 16 to 20 (agents/data-pipeline.md §9.2), on the synthetic fixtures.

fixtures/annotations/diet/ holds a tiny Open Food Facts seed (14 names), a 30-row ingredient table,
3 review verdicts and 1 owner decision, written for the invented dishes of fixtures/dining_data/.
categories.csv, policy.csv and seed/SOURCE.md are the real ones from data/annotations/diet/: they are
definitions, and the tests check the stage against them.
"""
import csv
import hashlib
import json
import shutil
from pathlib import Path

import duckdb
import pytest

from conftest import build_unified_tables, make_workspace, point_pipeline_at, rows
from pipeline import common, diet

REAL_DIET = common.REPO / "data" / "annotations" / "diet"
FIXTURE_DIET = Path(__file__).parent / "fixtures" / "annotations" / "diet"
TABLES = ["ingredient_terms.v1.csv", "dish_review.v1.csv", "owner_decisions.csv"]


def add_diet_annotations(workspace, tables=True, seed=True) -> Path:
    """The definitions, the fixture seed (or a seed with no rows) and, if asked, the three fixture tables."""
    folder = workspace.annotations / "diet"
    (folder / "seed").mkdir(parents=True)
    for name in ["categories.csv", "policy.csv", "seed/SOURCE.md"]:
        shutil.copy(REAL_DIET / name, folder / name)
    shutil.copy(FIXTURE_DIET / "seed" / "off_terms.csv", folder / "seed" / "off_terms.csv")
    if not seed:
        (folder / "seed" / "off_terms.csv").write_text(",".join(diet.FILES["off_terms"][1]) + "\n")
    for name in TABLES if tables else []:
        shutil.copy(FIXTURE_DIET / name, folder / name)
    return folder


def add_dish_without_list_or_allergens(workspace) -> None:
    """An entree.today line with no ingredient text: Jade Fried Rice at Arrillaga, dinner 2024-11-02.
    entree.today has no allergen field, so this offering has neither a list nor allergen codes."""
    path = workspace.data / "external-datasets" / "entree.today" / "FoodsFinal.csv"
    path.write_text(path.read_text() + ",Jade Fried Rice,dinner,2024-11-02,7,True,False,False\n")


def build_with_diet(workspace) -> None:
    build_unified_tables()
    diet.run()


@pytest.fixture(scope="session")
def diet_workspace(tmp_path_factory):
    workspace = make_workspace(tmp_path_factory.mktemp("diet"))
    add_dish_without_list_or_allergens(workspace)
    add_diet_annotations(workspace)
    with pytest.MonkeyPatch.context() as monkeypatch:
        point_pipeline_at(workspace, monkeypatch)
        build_with_diet(workspace)
    return workspace


@pytest.fixture
def dcon(diet_workspace, monkeypatch):
    point_pipeline_at(diet_workspace, monkeypatch)
    connection = common.connect()
    yield connection
    connection.close()


def read_csv(path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def labels(con, dish: str, where: str = "true") -> set[tuple]:
    """The distinct (det_vegetarian, det_vegan, det_basis) of a dish's offerings."""
    return set(rows(con, f"""SELECT det_vegetarian, det_vegan, det_basis FROM menu
                             WHERE dish_key = '{dish}' AND {where}"""))


# ---------------------------------------------------------------- parsing (spec test 16)

def test_a_bracket_of_several_parts_is_a_sub_list_and_one_part_is_a_qualifier():
    assert diet.leaf_terms("a, b (c, d), e (gluten-free)") == ["a", "c", "d", "e (gluten-free)"]


def test_a_leading_label_is_dropped():
    assert diet.leaf_terms("contains 2% or less of: salt, Sugar.") == ["salt", "sugar"]
    assert diet.leaf_terms("tomato sauce (tomatoes, filling: basil)") == ["tomatoes", "basil"]


def test_unbalanced_brackets_do_not_raise():
    assert diet.leaf_terms("pizza dough (wheat flour, water") == ["wheat flour", "water"]
    assert diet.leaf_terms("a), b; c]") == ["a)", "b", "c]"]
    assert diet.leaf_terms("((((") == ["(((("]


def test_any_outermost_bracket_can_hold_the_sub_list():
    # The early-sample prototype looked only at the first bracket; §6.4 says any.
    assert diet.leaf_terms("sauce (gluten-free) (tomatoes, basil)") == ["tomatoes", "basil"]


def test_terms_are_lower_cased_with_single_spaces_and_otherwise_kept():
    assert diet.leaf_terms('Plant-Based "Beef"  Crumbles, and   Garlic') == ['plant-based "beef" crumbles', "and garlic"]


def test_the_reference_sample_keys_join_the_real_data():
    """Every sampled term is a leaf of some real ingredient list, and every sampled dish is in the
    real dish table, so the reference labels join. Needs `just data-build` (stages 1-4) to have run."""
    build = common.REPO / "data" / "build"
    if not (build / "4_dishes.parquet").exists():
        pytest.skip("no data/build/ from the real data in this checkout")
    con = duckdb.connect()
    strings = con.execute(f"SELECT DISTINCT ingredients FROM read_parquet('{build}/1_source_rows/*.parquet') "
                          "WHERE ingredients IS NOT NULL").fetchall()
    terms = {term for (text,) in strings for term in diet.leaf_terms(text)}
    sample = [json.loads(line) for line in open(REAL_DIET / "gold" / "ingredient_sample.v1.jsonl", encoding="utf-8")]
    assert [item["term"] for item in sample if item["term"] not in terms] == []
    keys = {key for (key,) in con.execute(f"SELECT dish_key FROM read_parquet('{build}/4_dishes.parquet')").fetchall()}
    dishes = [json.loads(line) for line in open(REAL_DIET / "gold" / "dish_sample.v1.jsonl", encoding="utf-8")]
    assert [item["dish_key"] for item in dishes if item["dish_key"] not in keys] == []


# ---------------------------------------------------------------- the lookup (§6.3)

def test_lookup_is_whole_term_with_plural_folding_and_skips_marked_terms(diet_workspace):
    terms = {row["term"]: row for row in read_csv(diet_workspace.build / "diet_terms.csv")}
    assert terms["onions"]["method"] == "lookup:openfoodfacts"            # 'onion' with the plural folded
    assert "plural folded" in terms["onions"]["method_detail"]
    assert terms["chicken thigh"]["contains"] == "poultry"                 # from its anchor, en:poultry
    assert (terms["sugar"]["method"], terms["sugar"]["policy_class"]) == ("lookup:openfoodfacts", "refined_sugar")
    assert terms["vegetable broth"]["method"].startswith("llm:")           # the seed says maybe: not an answer
    assert terms["vegan cheese"]["method"].startswith("llm:")              # a marker: the seed is not asked
    assert terms["pork shoulder"]["method"] == "human"
    assert terms["mystery spice blend"]["method"] == ""                    # nobody has classified it


# ---------------------------------------------------------------- roll-up (spec test 17)

def test_a_list_with_poultry_is_not_vegetarian(dcon):
    assert rows(dcon, """SELECT list_vegetarian, list_vegan FROM diet_lists
                         WHERE ingredients = 'chicken thigh, garlic, lemon juice, olive oil, salt'""") == [("no", "no")]


def test_a_list_whose_only_animal_product_is_dairy_is_vegetarian_not_vegan(dcon):
    assert rows(dcon, "SELECT list_vegetarian, list_vegan, contains FROM diet_lists WHERE ingredients = 'corn, butter, salt'") \
        == [("yes", "no", ["dairy"])]


def test_the_cheese_policy_rules_on_rennet_not_the_annotators_hedge(dcon):
    # The fixture's parmesan row says "may contain other_animal" (rennet). cheese_is_vegetarian = yes
    # is the owner's ruling on exactly that doubt, so the list is vegetarian, not unknown.
    assert rows(dcon, """SELECT list_vegetarian, list_vegan, may_contain FROM diet_lists
                         WHERE ingredients LIKE '%ditalini pasta, parmesan cheese'""") == [("yes", "no", [])]


def test_an_unclassified_term_makes_the_list_unknown(dcon):
    assert rows(dcon, """SELECT list_vegetarian, list_vegan, n_unclassified FROM diet_lists
                         WHERE ingredients LIKE '%mystery spice blend%'""") == [("unknown", "unknown", 1)]


def test_flipping_honey_is_vegan_changes_exactly_the_honey_dish(workspace):
    folder = add_diet_annotations(workspace)
    build_with_diet(workspace)
    con = duckdb.connect()

    def offerings():
        return {row[:4]: row for row in con.execute(
            f"SELECT * FROM read_parquet('{workspace.build}/5_diet_offerings.parquet')").fetchall()}

    before = offerings()
    policy = folder / "policy.csv"
    policy.write_text(policy.read_text().replace("honey_is_vegan,no,", "honey_is_vegan,yes,"))
    diet.run()
    after = offerings()
    changed = {key[3] for key in before if before[key] != after[key]}
    assert changed == {"orchard honey carrots"}


# ---------------------------------------------------------------- evidence levels (spec test 18)

def test_a_dish_whose_lists_disagree_varies_at_level_2(dcon):
    # Jade Fried Rice has the lists 'jasmine rice' (vegan) and '... eggs ...' (not vegan); this
    # offering has no list of its own and no allergen codes to choose between them.
    assert labels(dcon, "jade fried rice", "ingredients IS NULL AND allergens IS NULL") == {("yes", "varies", "dish_lists")}


def test_a_definite_list_beside_an_unknown_one_is_unknown_not_varies(workspace):
    # Twilight Succotash is listed three times: as 'corn' (a plant), as 'mystery spice blend' (which
    # nobody has classified), and with no list at all. One list being hard to classify is not the
    # kitchen alternating recipes, so the third offering is unknown, not varies.
    path = workspace.data / "external-datasets" / "entree.today" / "FoodsFinal.csv"
    # (Three different services before 2024-11-04: from that date the adapter shifts entree.today's
    # dates back a day, which would fold two of these rows into one.)
    path.write_text(path.read_text() + "corn,Twilight Succotash,lunch,2024-11-02,8,False,False,False\n"
                    "mystery spice blend,Twilight Succotash,dinner,2024-11-02,8,False,False,False\n"
                    ",Twilight Succotash,dinner,2024-11-03,8,False,False,False\n")
    add_diet_annotations(workspace)
    build_with_diet(workspace)
    con = common.connect()
    assert rows(con, "SELECT list_vegetarian FROM diet_lists WHERE dish_key = 'twilight succotash' ORDER BY 1") \
        == [("unknown",), ("yes",)]
    assert labels(con, "twilight succotash", "ingredients IS NULL") == {("unknown", "unknown", "dish_lists")}
    con.close()


def test_a_note_that_is_not_an_ingredient_can_still_carry_a_category(workspace):
    # "served with fried egg" is a note, not an ingredient term, yet it does say egg.
    path = workspace.data / "external-datasets" / "entree.today" / "FoodsFinal.csv"
    path.write_text(path.read_text() + "corn,Sunrise Corn Cakes,dinner,2024-11-02,9,False,False,False\n"
                    "served with fried egg,Sunrise Corn Cakes,dinner,2024-11-02,9,False,False,False\n")
    folder = add_diet_annotations(workspace)
    table = folder / "ingredient_terms.v1.csv"
    table.write_text(table.read_text() + "served with fried egg,false,egg,,,llm:claude-haiku-5-5,fx,A serving note that names egg.,2026-11-10,\n")
    build_with_diet(workspace)
    con = common.connect()
    assert rows(con, "SELECT list_vegetarian, list_vegan, contains FROM diet_lists WHERE dish_key = 'sunrise corn cakes'") \
        == [("yes", "no", ["egg"])]
    con.close()


def test_allergen_codes_choose_among_a_dishs_lists(dcon):
    # Garden Minestrone's lists disagree on vegan (one adds parmesan). A row declaring WHEAT but not
    # MILK rules out the parmesan list, so it takes the other lists' label.
    assert rows(dcon, "SELECT list_labels_agree FROM diet_dishes WHERE dish_key = 'garden minestrone'") == [(False,)]
    assert labels(dcon, "garden minestrone", "ingredients IS NULL AND allergens = ['WHEAT']") == {("yes", "yes", "dish_lists")}


def test_a_dish_without_any_list_and_with_milk_is_not_vegan_and_unknown_for_vegetarian(dcon):
    assert labels(dcon, "vanilla cloud pudding") == {("unknown", "no", "allergens")}


# ---------------------------------------------------------------- precedence (spec test 19)

def final(con, dish: str) -> set[tuple]:
    return set(rows(con, f"""SELECT final_vegetarian, final_vegetarian_basis, final_vegan, final_vegan_basis
                             FROM menu WHERE dish_key = '{dish}'"""))


def test_an_owner_decision_beats_everything(dcon):
    # The list says turkey (not vegetarian); the owner ruled "varies" for this station.
    assert {row[0] for row in labels(dcon, "toastie station")} == {"no"}
    assert {row[:2] for row in final(dcon, "toastie station")} == {("varies", "owner")}


def test_opposite_deterministic_and_review_labels_give_no_with_a_conflict(dcon):
    # 'steel cut oats, water, salt' is vegan; the reviewer thinks the oatmeal is cooked with milk.
    assert final(dcon, "copper kettle oatmeal") == {("yes", "own_list", "no", "restrictive_of_two"),
                                                    ("yes", "dish_lists", "no", "restrictive_of_two")}
    # (it is also tagged vegan, so the final "no" contradicts the published tag as well)
    assert rows(dcon, "SELECT DISTINCT diet_conflict FROM menu WHERE dish_key = 'copper kettle oatmeal' AND is_vegan") \
        == [(["det_vs_review", "final_vs_published"],)]


def test_the_published_tag_is_used_only_when_lists_and_review_are_silent(dcon):
    assert final(dcon, "seasonal fruit") == {("yes", "published_tag", "yes", "published_tag")}
    assert final(dcon, "golden keftedes") == {("no", "review", "no", "review")}   # tagged too, but reviewed
    assert final(dcon, "craveable grain bowl") == {("unknown", "none", "unknown", "none")}  # cannot_tell, no tag


def test_a_pork_dish_tagged_halal_is_a_halal_pork_conflict(dcon, diet_workspace):
    assert rows(dcon, "SELECT DISTINCT diet_conflict FROM menu WHERE dish_key = 'smoky pork bao' AND is_halal") == [(["halal_pork"],)]
    assert rows(dcon, "SELECT DISTINCT diet_conflict FROM menu WHERE dish_key = 'smoky pork bao' AND is_halal IS NOT true") == [([],)]
    owner_rows = {(r["dish_key"], r["variable"], r["conflict"]) for r in read_csv(diet_workspace.build / "conflicts_for_owner.csv")}
    assert ("smoky pork bao", "halal", "halal_pork") in owner_rows
    assert ("orchard honey carrots", "vegan", "final_vs_published") in owner_rows   # a honey dish tagged vegan
    assert ("copper kettle oatmeal", "vegan", "det_vs_review") in owner_rows


def test_the_owner_file_has_one_row_per_dish_variable_and_conflict(diet_workspace):
    owner_rows = read_csv(diet_workspace.build / "conflicts_for_owner.csv")
    keys = [(r["dish_key"], r["variable"], r["conflict"]) for r in owner_rows]
    assert len(keys) == len(set(keys)) > 0
    assert list(owner_rows[0]) == ["dish_key", "dish_name", "variable", "conflict", "published_tag", "det_label",
                                   "det_basis", "det_contains", "review_label", "review_justification",
                                   "example_ingredients", "n_offerings", "halls", "first_date", "last_date"]


# ---------------------------------------------------------------- no annotations (spec test 20)

@pytest.mark.parametrize("tables", ["absent", "headers only"])
def test_the_build_passes_without_annotations(workspace, tables):
    # No ingredient table, review or owner decision, and a seed with no rows: only the published
    # tags and the allergen codes remain (codes can only say "no", and need no annotation).
    folder = add_diet_annotations(workspace, tables=False, seed=False)
    if tables == "headers only":
        for name in TABLES:
            (folder / name).write_text((FIXTURE_DIET / name).read_text().splitlines()[0] + "\n")
    build_with_diet(workspace)
    con = common.connect()
    assert rows(con, """SELECT DISTINCT b FROM (SELECT final_vegetarian_basis AS b FROM diet_offerings
                        UNION SELECT final_vegan_basis FROM diet_offerings) ORDER BY b""") \
        == [("allergens",), ("none",), ("published_tag",)]
    assert rows(con, """SELECT DISTINCT final_vegetarian FROM diet_offerings WHERE final_vegetarian_basis = 'allergens'
                        UNION SELECT final_vegan FROM diet_offerings WHERE final_vegan_basis = 'allergens'""") == [("no",)]
    assert rows(con, "SELECT count(*) FROM diet_offerings WHERE final_vegetarian_basis = 'none' AND final_vegetarian <> 'unknown'") == [(0,)]
    for worklist in ["ingredient_terms.todo.jsonl", "dish_review.todo.jsonl"]:
        assert (workspace.build / "worklists" / worklist).read_text().strip()


# ---------------------------------------------------------------- the stage fails loudly and is deterministic

@pytest.mark.parametrize("row, message", [
    ("lamb shank,true,lamb,,,human,x,y,2026-11-10,", "outside the vocabulary"),
    ("Corn,true,,,,human,x,y,2026-11-10,", "not lower-cased"),
    ("corn,true,,,,human,x,y,2026-11-10,", "repeated"),
    ("cream,true,dairy,dairy,,human,x,y,2026-11-10,", "overlap"),
])
def test_a_bad_ingredient_table_row_stops_the_build_and_names_the_term(workspace, row, message):
    folder = add_diet_annotations(workspace)
    path = folder / "ingredient_terms.v1.csv"
    path.write_text(path.read_text() + row + "\n")
    build_unified_tables()
    with pytest.raises(SystemExit, match=f"{message}.*{row.split(',')[0]}"):
        diet.run()


def test_a_missing_definition_or_a_changed_header_stops_the_build(workspace):
    folder = add_diet_annotations(workspace)
    build_unified_tables()
    (folder / "owner_decisions.csv").write_text("dish_key,value\n")
    with pytest.raises(SystemExit, match="owner_decisions.csv: columns"):
        diet.run()
    (folder / "policy.csv").unlink()
    with pytest.raises(SystemExit, match="policy.csv is missing"):
        diet.run()


def test_two_runs_of_the_stage_write_identical_files(diet_workspace, monkeypatch):
    point_pipeline_at(diet_workspace, monkeypatch)
    outputs = ["5_diet_lists.parquet", "5_diet_dishes.parquet", "5_diet_offerings.parquet", "diet_terms.csv",
               "conflicts_for_owner.csv", "worklists/ingredient_terms.todo.jsonl", "worklists/dish_review.todo.jsonl"]
    digest = lambda: {name: hashlib.sha256((diet_workspace.build / name).read_bytes()).hexdigest() for name in outputs}  # noqa: E731
    first = digest()
    diet.run()
    assert digest() == first


def test_the_diet_tables_match_schema_csv(dcon):
    for table in ["diet_lists", "diet_dishes", "diet_offerings"]:
        common.check_schema(table)
        assert rows(dcon, f"SELECT count(*) > 0 FROM {table}") == [(True,)]
