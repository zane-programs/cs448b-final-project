"""Stage 1: each adapter reads its source's format and applies its corrections (spec §3.2).

Expected values are counted by hand from the fixture files, which are small enough to read.
"""
import datetime
import json

import pytest

from conftest import build_unified_tables, rows
from pipeline import common
from pipeline.ingest import entree_today

D = datetime.date


# ---------------------------------------------------------------- entree.today (spec test 4)
# FoodsFinal.csv holds 39 ingredient lines dated 2024-11-02 to 2024-11-05. Lines dated 11-04 and
# 11-05 are the file's "one day late" period.

def entree(con, date, meal):
    return rows(con, f"""SELECT dish_key, position, ingredients, adjustments FROM source_rows
                         WHERE source = 'entree_today' AND date = DATE '{date}' AND meal = '{meal}'
                         ORDER BY position, dish_key""")


def test_entree_lines_from_2024_11_04_on_move_back_one_day(con):
    assert rows(con, "SELECT count(*) FROM source_rows WHERE source = 'entree_today' AND date = DATE '2024-11-05'") == [(0,)]
    lunch = entree(con, "2024-11-04", "Lunch")  # the four dishes on the lines dated 11-05
    assert [key for key, *_ in lunch] == ["moonlight lentil stew", "crispy sesame tofu", "penne pomodoro", "citrus salmon"]
    assert all(adjustments == ["entree_date_minus_1"] for *_, adjustments in lunch)


def test_entree_lines_before_the_late_period_are_unchanged(con):
    dinner = {key: (ingredients, adjustments) for key, _, ingredients, adjustments in entree(con, "2024-11-03", "Dinner")}
    # The minestrone is in the file under 11-03 (three ingredients) and again under 11-04 (one
    # ingredient), which shifts onto 11-03. The row with the earlier original date is the one kept.
    assert dinner["garden minestrone"] == ("vegetable broth, tomatoes, white beans", [])
    # The rice is only on the line dated 11-04, so it joins 11-03's dinner with the correction marked.
    assert dinner["jade fried rice"] == ("jasmine rice", ["entree_date_minus_1"])
    assert len(dinner) == 5


def test_entree_repeated_ingredient_list_is_collapsed(con):
    corn = [r for r in entree(con, "2024-11-03", "Dinner") if r[0] == "buttered sweet corn"]
    assert corn == [("buttered sweet corn", 2, "corn, butter, salt", ["entree_repeated_ingredients"])]
    assert entree_today.one_copy(["a", "b", "a", "b"]) == ["a", "b"]
    assert entree_today.one_copy(["salt", "pepper", "salt"]) == ["salt", "pepper", "salt"]  # a partial repeat is real


def test_entree_position_is_the_rank_of_index_and_collisions_are_flagged(con):
    # 2024-11-02 lunch uses Index 0, 2, 3, 5.
    assert [position for _, position, *_ in entree(con, "2024-11-02", "Lunch")] == [1, 2, 3, 4]
    # 2024-11-02 dinner has two dishes on Index 1: every row of that service is flagged, no other row is.
    dinner = entree(con, "2024-11-02", "Dinner")
    assert [(key, position) for key, position, *_ in dinner] == [
        ("crispy sesame tofu", 1), ("harbor chicken skewers", 1), ("buttered sweet corn", 2), ("hearthstone cheese pizza", 3)]
    assert all(adjustments == ["entree_index_collision"] for *_, adjustments in dinner)
    assert rows(con, """SELECT count(*) FROM source_rows WHERE list_contains(adjustments, 'entree_index_collision')""") == [(4,)]


def test_entree_fields_it_does_not_have_are_null(con):
    assert rows(con, """SELECT DISTINCT allergens, trace_allergens, is_halal, captured_on, hall
                        FROM source_rows WHERE source = 'entree_today'""") == [(None, None, None, None, "Arrillaga")]
    # A dish whose only line has a blank ingredient has no ingredient text.
    assert rows(con, "SELECT ingredients FROM source_rows WHERE dish_key = 'golden keftedes'") == [(None,)]
    # The file marks vegan dishes Vegetarian=False; vegan implies vegetarian in the common schema.
    assert rows(con, """SELECT DISTINCT is_vegetarian, is_vegan FROM source_rows
                        WHERE source = 'entree_today' AND dish_key = 'moonlight lentil stew'""") == [(True, True)]


# ---------------------------------------------------------------- kevintran (spec test 6)
# Snapshot a (captured 2025-05-06) holds 5/6 and a forecast of 5/7; snapshot b (captured 05-07)
# holds 5/7 and a forecast of 5/8.

def test_kevintran_shared_dishes_are_expanded_to_every_hall_seen(con):
    halls = rows(con, """SELECT hall FROM source_rows WHERE source = 'kevintran' AND date = DATE '2025-05-06'
                         AND dish_key = 'penne pomodoro' ORDER BY hall""")
    assert halls == [("Arrillaga",), ("Branner",), ("Lakeside",), ("Stern",), ("Wilbur",)]
    # Order within a hall: its exclusive dishes, the partially shared ones, then the shared ones.
    assert rows(con, """SELECT position, dish_key FROM source_rows WHERE source = 'kevintran'
                        AND date = DATE '2025-05-06' AND hall = 'Branner' ORDER BY position""") == [
        (1, "crispy sesame tofu"), (2, "penne pomodoro"), (3, "composed garden salad"), (4, "moonlight lentil stew")]


def test_kevintran_date_in_two_snapshots_comes_from_the_later_one(con):
    assert rows(con, """SELECT DISTINCT source_file, captured_on FROM source_rows
                        WHERE source = 'kevintran' AND date = DATE '2025-05-07'""") == [
        ("external-datasets/kevintran-stanford_food/menu_20250507-1811_bbbbbbb.json", D(2025, 5, 7))]
    # Citrus Salmon is on 5/7 only in the earlier snapshot's forecast.
    assert rows(con, """SELECT count(*) FROM source_rows WHERE source = 'kevintran'
                        AND date = DATE '2025-05-07' AND dish_key = 'citrus salmon'""") == [(0,)]


def test_kevintran_vegetarian_and_vegan_are_never_reported(con):
    assert rows(con, """SELECT DISTINCT is_vegetarian, is_vegan, list_contains(adjustments, 'kevintran_veg_flags')
                        FROM source_rows WHERE source = 'kevintran'""") == [(None, None, True)]
    # Gluten-free is real, and the scraper's "None" / "None mentioned" mean an empty list.
    assert rows(con, """SELECT DISTINCT is_gluten_free, allergens, trace_allergens FROM source_rows
                        WHERE source = 'kevintran' AND dish_key = 'penne pomodoro'""") == [(True, [], [])]


def test_kevintran_block_with_a_wrong_hall_count_stops_the_build(workspace):
    path = workspace.data / "external-datasets/kevintran-stanford_food/menu_20250506-1613_aaaaaaa.json"
    snapshot = json.loads(path.read_text())
    snapshot["5/6/2025 - Tuesday"]["Lunch"]["participating_halls_count"] = 6  # the block names 5 halls
    path.write_text(json.dumps(snapshot))
    with pytest.raises(SystemExit, match="menu_20250506-1613_aaaaaaa.json.*names 5 halls but says 6"):
        build_unified_tables()


# ---------------------------------------------------------------- halal_not_emitted (shared rule)

def test_halal_is_null_on_a_source_date_of_20_rows_with_no_halal_dish(con):
    # kevintran never captured the halal icon. Its 5/6 has 20 rows, its 5/7 has 19: the rule
    # needs a full day's worth of rows before it reads "no halal dish" as "tag not published".
    assert rows(con, """SELECT date, count(*), any_value(is_halal), bool_and(list_contains(adjustments, 'halal_not_emitted'))
                        FROM source_rows WHERE source = 'kevintran' AND date <= DATE '2025-05-07'
                        GROUP BY date ORDER BY date""") == [
        (D(2025, 5, 6), 20, None, True), (D(2025, 5, 7), 19, False, False)]


def test_halal_is_kept_when_any_dish_of_the_day_is_halal():
    day = [{"date": D(2026, 10, 19), "is_halal": i == 0, "adjustments": []} for i in range(25)]
    common.halal_not_emitted(day)
    assert [row["is_halal"] for row in day] == [True] + [False] * 24
    assert all(row["adjustments"] == [] for row in day)


# ---------------------------------------------------------------- collector
# 2026-11-01 was captured on the day. 2026-11-02 was captured on 11-01 (forecast) and on the day.
# 2026-11-03 was last captured on 11-02, so it is a forecast.

def test_collector_slots_cover_every_hall_and_slot_with_or_without_a_menu(con):
    assert rows(con, "SELECT count(*), count(DISTINCT slot) FROM collector_slots") == [(24, 4)]  # 3 dates x 2 halls x 4 slots
    assert rows(con, "SELECT DISTINCT is_forecast FROM collector_slots WHERE date = DATE '2026-11-03'") == [(True,)]
    assert rows(con, "SELECT DISTINCT is_forecast FROM collector_slots WHERE date < DATE '2026-11-03'") == [(False,)]
    # Arrillaga's 11-02 lunch was forecast with 5 items and is empty on the day.
    assert rows(con, """SELECT status, n_items, n_captures, first_capture, latest_capture, had_menu_earlier FROM collector_slots
                        WHERE date = DATE '2026-11-02' AND hall = 'Arrillaga' AND slot = 'Lunch'""") == [
        ("empty", 0, 2, D(2026, 11, 1), D(2026, 11, 2), True)]


def test_collector_closed_notice_is_not_a_dish(con):
    assert rows(con, "SELECT count(*) FROM source_rows WHERE dish_key = 'dining hall closed'") == [(0,)]
    assert rows(con, """SELECT status, n_items FROM collector_slots
                        WHERE date = DATE '2026-11-02' AND hall = 'Florence Moore' AND slot = 'Lunch'""") == [("closed_notice", 0)]


def test_collector_rows_carry_explicit_tags_recipe_codes_and_capture_dates(con):
    assert rows(con, """SELECT position, is_vegetarian, is_vegan, is_gluten_free, is_halal, recipe_code, captured_on, allergens
                        FROM source_rows WHERE source = 'collector' AND date = DATE '2026-11-01' AND dish_key = 'buttered sweet corn'""") == [
        (2, True, False, True, False, "902002", D(2026, 11, 1), ["MILK"])]


# ---------------------------------------------------------------- neilmin, flammingfrost, deanbarrow

def test_neilmin_reads_the_archive_and_never_the_live_folder(con, built_workspace):
    assert rows(con, "SELECT count(*) FROM source_rows WHERE dish_key = 'live folder forecast dish'") == [(0,)]
    opened = [f["path"] for f in json.loads((built_workspace.build / "1_inputs.json").read_text())["files"]]
    assert not any("/live/" in path for path in opened)
    assert rows(con, """SELECT position, is_halal, is_vegetarian, recipe_code, captured_on, trace_allergens[1] FROM source_rows
                        WHERE source = 'neilmin' AND dish_key = 'smoky pork bao'""") == [
        (1, True, False, "902005", D(2026, 10, 30), "COCONUT")]
    assert rows(con, "SELECT recipe_code FROM source_rows WHERE source = 'neilmin' AND dish_key = 'chef''s choice soup'") == [(None,)]


def test_flammingfrost_takes_date_and_meal_from_the_file_name(con):
    assert rows(con, """SELECT DISTINCT date, meal, captured_on FROM source_rows WHERE source = 'flammingfrost'""") == [
        (D(2025, 3, 17), "Lunch", None)]
    assert rows(con, """SELECT hall, position, allergens, trace_allergens, is_vegan, is_halal FROM source_rows
                        WHERE source = 'flammingfrost' AND dish_key IN ('garden minestrone', 'composed garden salad')
                        ORDER BY position""") == [
        ("Stern", 1, ["WHEAT"], [], False, False), ("Stern", 3, [], [], True, True)]


def test_flammingfrost_brunch_file_with_dishes_stops_the_build(workspace):
    menus = workspace.data / "external-datasets/FlammingFrost__Dining-Hall-Explorer/data/stanford_dining_menus"
    (menus / "3-17-2025-Brunch.json").write_text((menus / "3-17-2025-Lunch.json").read_text())
    with pytest.raises(SystemExit, match="3-17-2025-Brunch.json.*not empty"):
        build_unified_tables()


def test_deanbarrow_is_one_service(con):
    assert rows(con, """SELECT date, hall, meal, count(*), any_value(captured_on) FROM source_rows
                        WHERE source = 'deanbarrow' GROUP BY ALL""") == [(D(2026, 2, 15), "Wilbur", "Lunch", 4, D(2026, 2, 15))]


# ---------------------------------------------------------------- stanfood (spec test 5)

def test_stanfood_tags_are_true_or_unknown_and_allergens_are_always_a_list(con):
    assert rows(con, """SELECT count(*) FROM source_rows WHERE source = 'stanfood'
                        AND (is_vegetarian = false OR is_vegan = false OR is_gluten_free = false OR is_halal = false
                             OR allergens IS NULL)""") == [(0,)]
    # The app's one list mixes allergen codes (upper case) and diet tags: EGG, MILK, vegetarian, gluten-free, halal.
    assert rows(con, """SELECT DISTINCT allergens, is_vegetarian, is_vegan, is_gluten_free, is_halal FROM source_rows
                        WHERE source = 'stanfood' AND dish_key = 'sunrise scramble'""") == [(["EGG", "MILK"], True, None, True, True)]


def test_stanfood_repeated_rows_keep_the_first(con):
    breakfast = rows(con, """SELECT position, dish_key, adjustments FROM source_rows WHERE source = 'stanfood'
                             AND date = DATE '2024-11-04' AND hall = 'Arrillaga' AND meal = 'Breakfast' ORDER BY position""")
    assert breakfast == [(1, "copper kettle oatmeal", ["stanfood_duplicate_rows"]), (2, "sunrise scramble", []),
                         (3, "seasonal fruit", []), (4, "buttermilk griddle cakes", [])]


def test_stanfood_conference_label_is_florence_moore(con):
    assert rows(con, """SELECT DISTINCT hall, hall_label_raw, adjustments FROM source_rows
                        WHERE source = 'stanfood' AND date = DATE '2026-02-10' AND hall = 'Florence Moore'""") == [
        ("Florence Moore", "florence moore (conferences only)", ["stanfood_flomo_conference"])]


def test_stanfood_attributes_are_dated_to_the_snapshot(con):
    assert rows(con, "SELECT DISTINCT captured_on FROM source_rows WHERE source = 'stanfood'") == [(D(2026, 11, 1),)]
    assert rows(con, "SELECT DISTINCT attributes_as_of FROM offerings WHERE source = 'stanfood'") == [(D(2026, 11, 1),)]


def test_stanfood_tag_coverage_follows_the_first_date_of_the_food_id(con):
    # Stern lunch 2026-02-10: two foods the app has known since 2024-11-04, two it first lists that day.
    assert rows(con, """SELECT dish_key, diet_tag_coverage FROM offerings
                        WHERE date = DATE '2026-02-10' AND hall = 'Stern' ORDER BY position""") == [
        ("garden minestrone", "positive_only"), ("craveable grain bowl", "none"),
        ("lantern noodle soup", "none"), ("vanilla cloud pudding", "positive_only")]
    # In general: 'none' exactly when the foodId first appears on or after 2025-01-25.
    assert rows(con, """
        WITH first_seen AS (SELECT stanfood_food_id, min(date) AS first_date FROM source_rows WHERE source = 'stanfood' GROUP BY 1)
        SELECT count(*) FROM offerings o
        JOIN source_rows r ON r.source = 'stanfood' AND (r.date, r.hall, r.meal, r.dish_key) = (o.date, o.hall, o.meal, o.dish_key)
        JOIN first_seen f USING (stanfood_food_id)
        WHERE o.source = 'stanfood' AND (o.diet_tag_coverage = 'none') <> (f.first_date >= DATE '2025-01-25')""") == [(0,)]


def test_other_sources_state_false_tags(con):
    assert rows(con, """SELECT DISTINCT source, diet_tag_coverage FROM offerings WHERE source <> 'stanfood' ORDER BY 1""") == [
        ("collector", "explicit"), ("deanbarrow", "explicit"), ("entree_today", "explicit"),
        ("flammingfrost", "explicit"), ("kevintran", "none"), ("neilmin", "explicit")]
