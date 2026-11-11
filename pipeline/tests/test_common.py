"""The small pure helpers in common.py: name keys, terms, and the token vocabularies."""
import datetime

import pytest

from conftest import rows
from pipeline import common

D = datetime.date


# ---------------------------------------------------------------- dish names (spec §4.2)

@pytest.mark.parametrize("published, key", [
    ("  Scrambled   Eggs ", "scrambled eggs"),                       # whitespace and case
    ("Chef’s “Choice” Soup", "chef's \"choice\" soup"),              # curly quotes
    ("Ｐｈｏ Ｂａｒ", "pho bar"),                                      # full-width letters (NFKC)
    ("Gyūdon Beef", "gyūdon beef"),                                  # accents are part of the name
    ("Panini Station (Branner)", "panini station (branner)"),        # so are markers
])
def test_dish_key_folds_spelling_noise_and_nothing_else(published, key):
    assert common.dish_key(published) == key


@pytest.mark.parametrize("key, base_key, marker", [
    ("panini station (branner)", "panini station", "hall_variant"),
    ("chicken tinga *not halal*", "chicken tinga", "not_halal"),
    ("lemon brined chicken (not halal)", "lemon brined chicken", "not_halal"),
    ("halal chicken gyro", "chicken gyro", None),
    ("gyūdon beef & rice", "gyudon beef and rice", None),
    ("gluten-free waffles", "gluten free waffles", None),
    ("penne pasta (gluten-free)", "penne pasta gluten free", None),  # a parenthesis that is not a hall stays
    ("*not halal*", "not halal", "not_halal"),                       # never an empty key
])
def test_dish_base_key_groups_variants_and_name_marker_says_which(key, base_key, marker):
    assert common.dish_base_key(key) == base_key
    assert common.name_marker(key) == marker


# ---------------------------------------------------------------- terms

@pytest.mark.parametrize("date, label, start", [
    (D(2025, 1, 1), "2025 Winter", D(2025, 1, 1)), (D(2025, 3, 25), "2025 Winter", D(2025, 1, 1)),
    (D(2025, 3, 26), "2025 Spring", D(2025, 3, 26)), (D(2025, 6, 15), "2025 Spring", D(2025, 3, 26)),
    (D(2025, 6, 16), "2025 Summer", D(2025, 6, 16)), (D(2025, 9, 14), "2025 Summer", D(2025, 6, 16)),
    (D(2025, 9, 15), "2025 Fall", D(2025, 9, 15)), (D(2025, 12, 31), "2025 Fall", D(2025, 9, 15)),
])
def test_term_boundaries(date, label, start):
    assert common.term(date) == (label, start)


def test_sql_term_macros_agree_with_the_python_function(con):
    days = rows(con, """SELECT d::DATE, term(d::DATE), term_start(d::DATE)
                        FROM generate_series(DATE '2023-12-25', DATE '2025-01-05', INTERVAL 1 DAY) AS t(d)""")
    assert len(days) == 378
    assert all(common.term(day) == (label, start) for day, label, start in days)


# ---------------------------------------------------------------- vocabularies (spec §3.2)

def test_allergen_codes_are_normalized_sorted_and_checked():
    assert common.allergen_codes(["WHEAT", "milk", " TREENUT", "NUTS", "PEANUT", "TRACEALLERGENS", "None", ""], "f") == [
        "MILK", "PEANUTS", "TREENUTS", "WHEAT"]
    with pytest.raises(SystemExit, match="some/file.json: unknown allergen token 'GF'"):
        common.allergen_codes(["MILK", "GF"], "some/file.json")


def test_diet_tags_accept_the_spellings_sources_use():
    assert common.diet_tags(["Gluten Free", "gluten_free", "gluten-free", "Vegan", "HALAL", "kosher"], "f") == {
        "gluten-free", "vegan", "halal"}
    with pytest.raises(SystemExit, match="unknown diet tag 'keto'"):
        common.diet_tags(["keto"], "f")


def test_tag_columns_distinguish_false_from_unknown():
    # A source that shows every icon: a missing tag is False. Vegan implies vegetarian.
    assert common.tag_columns({"vegan"}, if_absent=False) == {
        "is_vegetarian": True, "is_vegan": True, "is_gluten_free": False, "is_halal": False}
    # Stanfood records positives only: a missing tag is unknown.
    assert common.tag_columns({"halal"}, if_absent=None) == {
        "is_vegetarian": None, "is_vegan": None, "is_gluten_free": None, "is_halal": True}


def test_hall_lookup_is_exact(workspace):
    aliases = common.hall_aliases()
    assert common.canonical_hall("FlorenceMoore", aliases, "f") == "Florence Moore"
    assert common.canonical_hall("Arrillaga Family Dining Commons", aliases, "f") == "Arrillaga"
    assert common.canonical_hall(" casper ", aliases, "f") == "Gerhard Casper"
    with pytest.raises(SystemExit, match="unknown hall label 'Stern Hall'"):  # no substring guessing
        common.canonical_hall("Stern Hall", aliases, "f")
    assert common.canonical_meal("Brunch", "f") == "Lunch"


def test_placeholder_pattern(con):
    names = ["Chef's Choice Soup", "chefs choice pasta", "Assorted Pastries", "Seasonal Fruit", "TBA",
             "Assortedly Named Dish", "Seasonal Fruits Salad", "Soup of the Day", "Grilled Chicken"]
    flagged = [name for name in names if rows(con, "SELECT is_placeholder(?)".replace("?", "'" + name.replace("'", "''") + "'"))[0][0]]
    assert flagged == names[:5]
