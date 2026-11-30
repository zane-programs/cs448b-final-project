"""Stages 2-4 on the unchanged fixtures: keys, the one-source-per-service rule, exclusions, dishes.

Spec tests 1, 2, 3, 7 and 8 (agents/data-pipeline.md §9.2), plus the dish table.
"""
import datetime

from conftest import rows

D = datetime.date
HALLS = {"Arrillaga", "Branner", "EVGR", "Florence Moore", "Gerhard Casper", "Lakeside", "Ricker", "Stern", "Wilbur"}


# ---------------------------------------------------------------- keys (spec tests 1 and 2)

def test_offering_key_is_unique_and_every_offering_has_its_service_and_dish(con):
    assert rows(con, "SELECT count(*) - count(DISTINCT (date, hall, meal, dish_key)) FROM offerings") == [(0,)]
    n_offerings = rows(con, "SELECT count(*) FROM offerings")
    assert n_offerings == [(149,)]
    assert rows(con, "SELECT count(*) FROM offerings JOIN services USING (date, hall, meal)") == n_offerings
    assert rows(con, "SELECT count(*) FROM offerings JOIN dishes USING (dish_key)") == n_offerings
    assert rows(con, "SELECT count(*) - count(DISTINCT (date, hall, meal)) FROM services") == [(0,)]
    assert rows(con, "SELECT count(*) - count(DISTINCT dish_key) FROM dishes") == [(0,)]
    assert rows(con, "SELECT count(*) FROM menu") == n_offerings


def test_each_service_has_one_source(con):
    assert rows(con, "SELECT max(n) FROM (SELECT count(DISTINCT source) AS n FROM offerings GROUP BY date, hall, meal)") == [(1,)]
    assert rows(con, """SELECT count(*) FROM services s JOIN offerings o USING (date, hall, meal)
                        WHERE s.source <> o.source""") == [(0,)]
    # ... and exactly one `selected` row in source_coverage
    assert rows(con, """SELECT count(*) FROM services s
                        WHERE (SELECT count(*) FROM source_coverage c
                               WHERE (c.date, c.hall, c.meal) = (s.date, s.hall, s.meal) AND c.outcome = 'selected') <> 1""") == [(0,)]


def test_halls_and_meals_are_canonical_and_keys_are_never_null(con):
    for table in ["source_rows", "offerings", "services", "source_coverage"]:
        assert {hall for (hall,) in rows(con, f"SELECT DISTINCT hall FROM {table}")} <= HALLS
        assert {meal for (meal,) in rows(con, f"SELECT DISTINCT meal FROM {table}")} <= {"Breakfast", "Lunch", "Dinner"}
        assert rows(con, f"SELECT count(*) FROM {table} WHERE date IS NULL OR hall IS NULL OR meal IS NULL") == [(0,)]
    assert rows(con, "SELECT count(*) FROM offerings WHERE dish_key IS NULL OR dish_name IS NULL OR source IS NULL") == [(0,)]


def test_position_ranks_the_dishes_of_a_service_from_one(con):
    assert rows(con, """SELECT count(*) FROM (SELECT min(position) AS first, max(position) AS last, count(DISTINCT position) AS n
                                              FROM offerings GROUP BY date, hall, meal) WHERE first <> 1 OR last <> n""") == [(0,)]


# ---------------------------------------------------------------- forecasts (spec test 3)

def test_no_offering_was_captured_before_its_day(con):
    assert rows(con, """SELECT count(*) FROM offerings
                        WHERE source IN ('collector', 'neilmin', 'kevintran') AND attributes_as_of < date""") == [(0,)]


def test_forecast_only_dates_stay_out_of_the_unified_table(con):
    for source, date in [("collector", "2026-11-03"), ("kevintran", "2025-05-08")]:
        assert rows(con, f"SELECT count(*) > 0 FROM source_rows WHERE source = '{source}' AND date = DATE '{date}'") == [(True,)]
        assert rows(con, f"SELECT count(*) FROM offerings WHERE date = DATE '{date}'") == [(0,)]
        assert rows(con, f"""SELECT DISTINCT outcome, defect_id FROM source_coverage
                             WHERE source = '{source}' AND date = DATE '{date}'""") == [("forecast", "forecast_capture")]
    assert rows(con, "SELECT count(*) FROM collector_slots WHERE date = DATE '2026-11-03' AND status = 'ok'") == [(2,)]


# ---------------------------------------------------------------- excluded defect (spec test 7)

def test_stanfood_evgr_artifact_is_kept_in_source_rows_and_left_out_of_offerings(con):
    assert rows(con, """SELECT dish_key FROM source_rows WHERE source = 'stanfood' AND hall = 'EVGR'
                        AND date = DATE '2026-02-10'""") == [("midnight chia pudding",)]
    assert rows(con, "SELECT count(*) FROM offerings WHERE hall = 'EVGR'") == [(0,)]
    assert rows(con, "SELECT count(*) FROM services WHERE hall = 'EVGR'") == [(0,)]
    assert rows(con, """SELECT source, n_rows, outcome, defect_id FROM source_coverage WHERE hall = 'EVGR'""") == [
        ("stanfood", 1, "excluded_defect", "stanfood_evgr_artifacts")]


# ---------------------------------------------------------------- one source per service (spec test 8)

def test_service_listed_by_two_sources_keeps_only_the_higher_priority_menu(con):
    # Arrillaga dinner 2024-11-04: entree.today lists 3 dishes, Stanfood lists 4 (one of them a pudding).
    dinner = rows(con, """SELECT dish_key, source, allergens, is_halal FROM offerings
                          WHERE date = DATE '2024-11-04' AND hall = 'Arrillaga' AND meal = 'Dinner' ORDER BY position""")
    # Nothing is copied across: Stanfood has allergens and a halal tag for the chicken, entree.today has neither.
    assert dinner == [("harbor chicken skewers", "entree_today", None, None),
                      ("hearthstone cheese pizza", "entree_today", None, None),
                      ("composed garden salad", "entree_today", None, None)]
    assert rows(con, """SELECT source, other_sources FROM services
                        WHERE date = DATE '2024-11-04' AND hall = 'Arrillaga' AND meal = 'Dinner'""") == [("entree_today", ["stanfood"])]
    assert rows(con, """SELECT source, outcome, n_rows FROM source_coverage
                        WHERE date = DATE '2024-11-04' AND hall = 'Arrillaga' AND meal = 'Dinner' ORDER BY source""") == [
        ("entree_today", "selected", 3), ("stanfood", "lower_priority", 4)]
    # The same day's breakfast is listed by Stanfood alone, so Stanfood supplies it.
    assert rows(con, """SELECT source, other_sources FROM services
                        WHERE date = DATE '2024-11-04' AND hall = 'Arrillaga' AND meal = 'Breakfast'""") == [("stanfood", [])]


def test_a_name_listed_twice_by_one_source_is_kept_once_at_its_first_position(con):
    # NeilMin's Arrillaga lunch lists the salad at orders 2 and 5 (positions 3 and 6 of 6).
    where = "date = DATE '2026-10-30' AND hall = 'Arrillaga' AND meal = 'Lunch'"
    assert rows(con, f"SELECT position FROM source_rows WHERE source = 'neilmin' AND {where} AND dish_key = 'composed garden salad' ORDER BY 1") == [(3,), (6,)]
    assert rows(con, f"SELECT position, dish_key FROM offerings WHERE {where} ORDER BY position") == [
        (1, "moonlight lentil stew"), (2, "jade fried rice"), (3, "composed garden salad"),
        (4, "penne pomodoro"), (5, "orchard honey carrots")]


def test_source_run_length_counts_consecutive_services_of_one_tier(con):
    # Stern lunches in date order: Stanfood | FlammingFrost, kevintran, kevintran | Stanfood | NeilMin.
    assert rows(con, """SELECT date, source, source_tier, source_run_length FROM services
                        WHERE hall = 'Stern' AND meal = 'Lunch' ORDER BY date""") == [
        (D(2024, 11, 4), "stanfood", 3, 1),
        (D(2025, 3, 17), "flammingfrost", 1, 3), (D(2025, 5, 6), "kevintran", 1, 3), (D(2025, 5, 7), "kevintran", 1, 3),
        (D(2026, 2, 10), "stanfood", 3, 1),
        (D(2026, 10, 30), "neilmin", 1, 1)]
    assert rows(con, """SELECT source_tier, sources, first_date, last_date, n_services FROM source_runs
                        WHERE hall = 'Stern' AND meal = 'Lunch' ORDER BY first_date""") == [
        (3, ["stanfood"], D(2024, 11, 4), D(2024, 11, 4), 1),
        (1, ["flammingfrost", "kevintran"], D(2025, 3, 17), D(2025, 5, 7), 3),
        (3, ["stanfood"], D(2026, 2, 10), D(2026, 2, 10), 1),
        (1, ["neilmin"], D(2026, 10, 30), D(2026, 10, 30), 1)]
    assert rows(con, "SELECT sum(n_services) FROM source_runs") == rows(con, "SELECT count(*) FROM services")


# ---------------------------------------------------------------- services: calendar and flags

def test_service_calendar_columns(con):
    assert rows(con, """SELECT weekday, is_weekend, term, term_start, listing_era, schedule_period FROM services
                        WHERE date = DATE '2024-11-02' AND meal = 'Lunch'""") == [
        ("Saturday", True, "2024 Fall", D(2024, 9, 15), "E1", "academic_year")]


def test_a_menu_of_three_dishes_is_a_fragment_and_out_of_the_default_scope(con):
    # Arrillaga dinner 2024-11-04 has 3 dishes; its lunch has 4.
    assert rows(con, """SELECT meal, n_offerings, is_fragment, schedule_status, in_default_scope FROM services
                        WHERE date = DATE '2024-11-04' AND hall = 'Arrillaga' AND meal <> 'Breakfast' ORDER BY meal""") == [
        ("Dinner", 3, True, "scheduled", False), ("Lunch", 4, False, "scheduled", True)]


def test_placeholders_are_counted_per_service_whatever_the_apostrophe(con):
    # Stern lunch 2024-11-04 (Stanfood) spells it "Chef’s Choice Soup"; NeilMin spells it "Chef's".
    assert rows(con, "SELECT n_placeholders FROM services WHERE date = DATE '2024-11-04' AND hall = 'Stern'") == [(1,)]
    assert rows(con, "SELECT dish_key FROM dishes WHERE is_placeholder ORDER BY 1") == [("chef's choice soup",), ("seasonal fruit",)]
    assert rows(con, "SELECT sum(n_placeholders) FROM services") == rows(con, "SELECT count(*) FROM menu WHERE is_placeholder")


# ---------------------------------------------------------------- dishes

def test_dish_row_summarises_where_the_name_is_listed(con):
    # Orchard Honey Carrots: NeilMin (Arrillaga 2026-10-30), Deanbarrow (Wilbur 2026-02-15), collector (Florence Moore 2026-11-01).
    assert rows(con, """SELECT dish_name, n_offerings, n_dates, n_halls, first_date, last_date, sources, seen_in_official,
                               n_ingredient_lists, recipe_codes, stanfood_first_seen
                        FROM dishes WHERE dish_key = 'orchard honey carrots'""") == [
        ("Orchard Honey Carrots", 3, 3, 3, D(2026, 2, 15), D(2026, 11, 1), ["collector", "deanbarrow", "neilmin"], True,
         1, ["902003"], None)]


def test_dish_facts_come_from_every_source_row_kept_or_not(con):
    # The minestrone has three ingredient strings: entree.today's, NeilMin's (with cheese), FlammingFrost's (without).
    assert rows(con, "SELECT n_ingredient_lists FROM dishes WHERE dish_key = 'garden minestrone'") == [(3,)]
    # The pudding is listed by Stanfood alone, first on 2024-11-04, although its kept offerings start in 2026.
    assert rows(con, """SELECT seen_in_official, n_ingredient_lists, stanfood_first_seen, first_date
                        FROM dishes WHERE dish_key = 'vanilla cloud pudding'""") == [(False, 0, D(2024, 11, 4), D(2026, 2, 10))]


def test_dish_name_is_the_most_frequent_spelling(con):
    # Kept offerings spell it "Chef's Choice Soup" twice (NeilMin, collector) and "Chef’s Choice Soup" once (Stanfood).
    assert rows(con, "SELECT dish_name FROM dishes WHERE dish_key = 'chef''s choice soup'") == [("Chef's Choice Soup",)]


def test_name_markers_and_base_keys(con):
    assert rows(con, """SELECT dish_key, dish_base_key, name_marker FROM dishes
                        WHERE name_marker IS NOT NULL OR dish_key = 'toastie station' ORDER BY dish_key""") == [
        ("ember beef stew *not halal*", "ember beef stew", "not_halal"),
        ("toastie station", "toastie station", None),
        ("toastie station (branner)", "toastie station", "hall_variant")]


def test_photos_stay_in_the_build_tables(con):
    assert rows(con, "SELECT count(*) FROM dishes WHERE photo_url LIKE '%convex.cloud%'") == [(2,)]  # oatmeal and pizza
    assert "photo_url" not in [name for name, *_ in rows(con, "DESCRIBE menu")]
