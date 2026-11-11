"""Stage 3 and 4 rules that need services on particular dates: the hall schedule, the listing
eras, the Stanfood meal-label flag and always-on dishes (spec test 9, §4.4, §4.6).

Each test writes the Stanfood day files it needs into a private copy of the fixtures, builds,
and reads the result. The schedule is the frozen seed in fixtures/reference/.
"""
import csv
import datetime

import pytest

from conftest import FOUR_DISHES, add_stanfood_day, build_unified_tables, rows
from pipeline import build, common

D = datetime.date


def service(con, date, hall, meal, columns):
    found = rows(con, f"SELECT {columns} FROM services WHERE date = DATE '{date}' AND hall = '{hall}' AND meal = '{meal}'")
    assert len(found) == 1, f"expected one service for {date} {hall} {meal}"
    return found[0]


def add_schedule_row(workspace, **values):
    path = workspace.reference / "hall_schedule.csv"
    with open(path, newline="") as handle:
        columns = next(csv.reader(handle))
    with open(path, "a", newline="") as handle:
        csv.writer(handle, lineterminator="\n").writerow([values.get(column, "") for column in columns])


def test_schedule_status_follows_the_hall_schedule(workspace):
    add_stanfood_day(workspace, "2025-02-05", {("branner", "breakfast"): FOUR_DISHES})                # Wednesday
    add_stanfood_day(workspace, "2025-05-03", {("casper", "dinner"): FOUR_DISHES,                     # Saturday
                                               ("casper", "breakfast"): FOUR_DISHES})
    add_stanfood_day(workspace, "2025-05-04", {("stern", "breakfast"): FOUR_DISHES,                   # Sunday
                                               ("branner", "breakfast"): FOUR_DISHES})
    add_stanfood_day(workspace, "2025-07-15", {("stern", "lunch"): FOUR_DISHES})                      # Tuesday, summer
    add_stanfood_day(workspace, "2025-10-04", {("casper", "dinner"): FOUR_DISHES})                    # Saturday
    build_unified_tables()
    con = common.connect()
    columns = "schedule_period, schedule_status, schedule_basis, schedule_confidence, in_default_scope"

    # Branner's published hours never include breakfast.
    assert service(con, "2025-02-05", "Branner", "Breakfast", columns) == ("academic_year", "unscheduled", "documented", "high", False)
    # Casper served weekends through academic year 2024-25 and not from 2025-26.
    assert service(con, "2025-05-03", "Gerhard Casper", "Dinner", columns) == ("academic_year", "scheduled", "owner_report", "low", True)
    assert service(con, "2025-10-04", "Gerhard Casper", "Dinner", columns) == ("academic_year", "unscheduled", "owner_report", "low", False)
    # A schedule row whose status is `unknown` gives `unknown`, with that row's basis.
    assert service(con, "2025-05-03", "Gerhard Casper", "Breakfast", columns) == ("academic_year", "unknown", "owner_report", "low", True)
    # Weekend Breakfast is not served, but where the hall serves brunch that day it is probably the brunch.
    assert service(con, "2025-05-04", "Stern", "Breakfast", columns) == ("academic_year", "weekend_breakfast", "documented", "high", True)
    # ... which does not apply to a hall that is closed on weekends.
    assert service(con, "2025-05-04", "Branner", "Breakfast", columns)[1] == "unscheduled"
    # The seed has no summer rows. No matching row means unknown, and unknown stays in the default scope.
    assert service(con, "2025-07-15", "Stern", "Lunch", columns) == ("summer", "unknown", None, None, True)
    con.close()

    # Once the schedule states that summer, the same service is scheduled. Only stage 3 onward is re-run.
    add_schedule_row(workspace, hall="Stern", day_type="weekday", meal="Lunch", valid_from="2025-06-16", valid_to="2025-09-14",
                     period="summer", status="served", basis="documented", confidence="high", evidence="test row")
    build.run(first="3", last="4")
    con = common.connect()
    assert service(con, "2025-07-15", "Stern", "Lunch", columns) == ("summer", "scheduled", "documented", "high", True)
    con.close()


def test_overlapping_schedule_rows_stop_the_build(workspace):
    # The seed already has an open-ended "Stern weekday Lunch, academic year" row.
    add_schedule_row(workspace, hall="Stern", day_type="weekday", meal="Lunch", valid_from="2025-01-01", valid_to="2025-01-31",
                     period="academic_year", status="not_served", basis="documented", confidence="high", evidence="test row")
    with pytest.raises(SystemExit, match="hall_schedule.csv has overlapping rows.*Stern.*weekday.*Lunch"):
        build_unified_tables()


def test_schedule_value_outside_the_vocabulary_stops_the_build(workspace):
    add_schedule_row(workspace, hall="Stern", day_type="weekday", meal="Lunch", valid_from="2031-01-01", valid_to="2031-01-31",
                     period="academic_year", status="closed", basis="documented", confidence="high", evidence="test row")
    with pytest.raises(SystemExit, match="hall_schedule.csv has a value outside its vocabulary"):
        build_unified_tables()


def test_summer_row_outside_every_summer_window_stops_the_build(workspace):
    # A service's period comes from calendar_periods.csv, so a summer row dated outside the
    # calendar's summers could never apply to anything. The seed's summer 2025 starts on 06-16.
    add_schedule_row(workspace, hall="Stern", day_type="weekday", meal="Lunch", valid_from="2025-06-10", valid_to="2025-09-14",
                     period="summer", status="served", basis="documented", confidence="high", evidence="test row")
    with pytest.raises(SystemExit, match="outside the calendar's windows.*Stern.*summer"):
        build_unified_tables()


def test_listing_era_changes_on_its_three_dates(workspace):
    boundaries = {"2024-06-23": "E0", "2024-06-24": "E1", "2025-09-19": "E1", "2025-09-20": "E2",
                  "2026-01-28": "E2", "2026-01-29": "E3"}
    for date in boundaries:
        add_stanfood_day(workspace, date, {("stern", "lunch"): FOUR_DISHES})
    build_unified_tables()
    con = common.connect()
    assert {date: service(con, date, "Stern", "Lunch", "listing_era")[0] for date in boundaries} == boundaries
    con.close()


def test_stanfood_day_with_dinner_dishes_at_breakfast_is_marked_suspect(workspace):
    # Official sources list these three at Lunch or Dinner at least five times and never at Breakfast.
    lunch_dishes = ["Penne Pomodoro", "Composed Garden Salad", "Moonlight Lentil Stew"]
    add_stanfood_day(workspace, "2025-04-07", {
        ("stern", "breakfast"): lunch_dishes + ["Test Dish One"], ("stern", "lunch"): FOUR_DISHES, ("stern", "dinner"): FOUR_DISHES,
        # Wilbur's breakfast has only two of them: below the threshold of three.
        ("wilbur", "breakfast"): lunch_dishes[:2] + ["Test Dish One", "Test Dish Two"], ("wilbur", "lunch"): FOUR_DISHES})
    build_unified_tables()
    con = common.connect()
    # The whole hall-day is marked: if the breakfast label is wrong, so are the other two.
    assert rows(con, """SELECT hall, count(*), bool_and(meal_label_suspect), bool_or(meal_label_suspect) FROM services
                        WHERE date = DATE '2025-04-07' GROUP BY hall ORDER BY hall""") == [
        ("Stern", 3, True, True), ("Wilbur", 2, False, False)]
    # Nothing in the unchanged fixtures is suspect, and a service from another source never is.
    assert rows(con, "SELECT count(*) FROM services WHERE meal_label_suspect AND date <> DATE '2025-04-07'") == [(0,)]
    con.close()


def test_always_on_needs_twenty_services_and_half_of_them(workspace):
    # October 2025 (one term, with no other fixture services): Stern lunch on 20 days, Wilbur lunch on 19.
    for day in range(1, 21):
        stern = ["Station Item"] if day <= 10 else []       # on 10 of 20 services: exactly half
        stern += ["Frequent Dish"] if day <= 9 else []      # on 9 of 20: under half
        menus = {("stern", "lunch"): stern + [f"Daily Special {day}", "Filler A", "Filler B", "Filler C"]}
        if day <= 19:
            menus[("wilbur", "lunch")] = ["Station Item", "Filler A", "Filler B", f"Daily Special {day}"]  # on 19 of 19
        add_stanfood_day(workspace, f"2025-10-{day:02d}", menus)
    build_unified_tables()
    con = common.connect()
    assert rows(con, """SELECT hall, dish_key, n_services_listed, n_services, share, is_always_on FROM dish_presence
                        WHERE term = '2025 Fall' AND dish_key IN ('station item', 'frequent dish') ORDER BY hall, dish_key""") == [
        ("Stern", "frequent dish", 9, 20, 0.45, False),
        ("Stern", "station item", 10, 20, 0.5, True),
        ("Wilbur", "station item", 19, 19, 1.0, False)]   # a cell with fewer than 20 services proves nothing
    assert rows(con, "SELECT dish_key FROM dishes WHERE ever_always_on ORDER BY 1") == [("filler a",), ("filler b",), ("filler c",), ("station item",)]
    # On the menu view the flag belongs to the hall, term and meal, not to the dish everywhere.
    assert rows(con, """SELECT hall, count(*), bool_and(is_always_on) FROM menu
                        WHERE dish_key = 'station item' GROUP BY hall ORDER BY hall""") == [("Stern", 10, True), ("Wilbur", 19, False)]
    con.close()
