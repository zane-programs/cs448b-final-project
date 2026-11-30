"""The GitHub Action's archive (data/collected/, tools/collector/README.md) and its merge with the laptop's.

The Action writes the same file formats as the laptop's collector and the Stanfood mirror, so the
two adapters read both. These tests add a few of the Action's files to the fixture workspace and
check which archive each service is read from (agents/data-pipeline.md §3.1). Without data/collected/
every other test in this folder runs exactly as before.
"""
import datetime
import json

import pytest

from conftest import build_unified_tables, make_workspace, point_pipeline_at, rows
from pipeline import common
from pipeline.ingest import collector
from test_build_safety import file_hashes

D = datetime.date
PACIFIC = datetime.timezone(datetime.timedelta(hours=-8))  # November 2026 is standard time
DIET = {"gluten_free": False, "vegetarian": False, "vegan": False, "halal": False, "kosher": False}


def slot(collected_on: str, collected_at: str | None, dish_names: list[str]) -> dict:
    """One hall x meal of a day file, as last captured on `collected_on` (at `collected_at`, which
    only the Action's files record)."""
    items = [{"order": n, "name": name, "item_id": f"99{n}", "item_id_kind": "numeric", "description": "",
              "ingredients": "water, salt", "allergens": [], "trace_allergens": [], "mindful": "", "diet": DIET,
              "diet_combo": "", "icons": [], "css_classes": ["clsMenuItem"], "hidden_text": {}}
             for n, name in enumerate(dish_names)]
    capture = {"collected_on": collected_on, "status": "ok", "n_items": len(items), "fingerprint": "0123456789ab", "raw": None}
    if collected_at:
        capture["collected_at"] = collected_at
    return {"status": "ok", "header": "test", "latest_capture": collected_on, "n_distinct_versions": 1,
            "captures": [capture], "page_notes": [], "items": items}


def write_action_day(workspace, date: str, slots: dict) -> None:
    """The Action's file for `date`: {(hall key, meal): slot}."""
    day = {"schema_version": 1, "date": date, "weekday": "", "source": "test", "n_items": 0, "halls": {}}
    for (hall, meal), menu in slots.items():
        day["halls"].setdefault(hall, {"name": hall, "meals": {}})["meals"][meal] = menu
    path = workspace.collected / "official" / "menus" / f"{date}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(day))


def write_action_stanfood_day(workspace, date: str, dish_names: list[str]) -> None:
    foods = {f"action-{n}": {"allergens": [], "name": name, "photo": None} for n, name in enumerate(dish_names)}
    response = {"status": "success", "value": {"favorites": [], "foods": foods, "rows": [[f, "stern", "lunch"] for f in foods]}}
    path = workspace.collected / "stanfood" / "raw" / f"{date}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(response, separators=(",", ":")))


def opened_files(workspace) -> list[str]:
    return [f["path"] for f in json.loads((workspace.build / "1_inputs.json").read_text())["files"]]


# ---------------------------------------------------------------- the rule itself

def test_merge_rule_prefers_same_day_then_later_date_then_later_time(tmp_path):
    older_forecast = slot("2026-11-01", "2026-11-01T22:30:00-08:00", ["a"])
    newer_forecast = slot("2026-11-02", "2026-11-02T11:00:00-08:00", ["b"])
    same_day_morning = slot("2026-11-03", "2026-11-03T08:00:00-08:00", ["c"])
    same_day_evening = slot("2026-11-03", "2026-11-03T22:30:00-08:00", ["d"])
    shuffled = [same_day_evening, older_forecast, same_day_morning, newer_forecast]
    ranked = sorted(shuffled, key=lambda menu: collector.slot_rank(menu, D(2026, 11, 3), {}))
    assert ranked == [older_forecast, newer_forecast, same_day_morning, same_day_evening]


def write_laptop_capture_time(workspace, raw: str, time: datetime.datetime) -> None:
    """data/capture_times.csv as sync_sources.py writes it, with one row."""
    path = workspace.data / "data" / "capture_times.csv"
    path.write_text(f"raw,modified_at\n{raw},{time.astimezone(datetime.timezone.utc).isoformat()}\n")


def test_laptop_capture_time_is_its_recorded_raw_page_time(workspace):
    laptop = slot("2026-11-03", None, ["a"])
    raw = laptop["captures"][0]["raw"] = "raw/2026-11-03/Arrillaga__Lunch__c2026-11-03.html.gz"
    assert collector.laptop_capture_times([]) == {}  # no capture_times.csv in the data directory
    assert collector.capture_time(laptop, {}) == collector.UNKNOWN_TIME  # no time: earliest possible
    evening = datetime.datetime(2026, 11, 3, 23, 15, tzinfo=PACIFIC)
    write_laptop_capture_time(workspace, raw, evening)
    inputs = []
    assert collector.capture_time(laptop, collector.laptop_capture_times(inputs)) == evening
    assert [record["path"] for record in inputs] == ["data/capture_times.csv"]  # it is a recorded input


# ---------------------------------------------------------------- the collector adapter

def test_action_same_day_capture_replaces_a_laptop_forecast(workspace):
    # The laptop's last capture of 11-03 was made on 11-02 (a forecast). The Action captured
    # Arrillaga's lunch on the day; its dinner only as an older forecast than the laptop's.
    write_action_day(workspace, "2026-11-03", {
        ("Arrillaga", "Lunch"): slot("2026-11-03", "2026-11-03T11:00:05-08:00", ["Action Same Day Dish"]),
        ("Arrillaga", "Dinner"): slot("2026-11-01", "2026-11-01T22:30:00-08:00", ["Action Stale Forecast Dish"]),
    })
    build_unified_tables()
    con = common.connect()
    assert rows(con, """SELECT slot, is_forecast, latest_capture FROM collector_slots
                        WHERE date = DATE '2026-11-03' AND hall = 'Arrillaga' AND slot IN ('Lunch', 'Dinner') ORDER BY slot""") == [
        ("Dinner", True, D(2026, 11, 2)), ("Lunch", False, D(2026, 11, 3))]
    assert rows(con, """SELECT meal, source_file, dish_key FROM source_rows WHERE source = 'collector'
                        AND date = DATE '2026-11-03' AND hall = 'Arrillaga' AND position = 1 ORDER BY meal""") == [
        ("Dinner", "data/menus/2026-11-03.json", "citrus salmon"),
        ("Lunch", "collected/official/menus/2026-11-03.json", "action same day dish")]
    # A same-day capture is counted: the service now comes from the collector.
    assert rows(con, """SELECT source, dish_key FROM offerings
                        WHERE date = DATE '2026-11-03' AND hall = 'Arrillaga' AND meal = 'Lunch'""") == [
        ("collector", "action same day dish")]
    con.close()
    # Both files of the date were opened; the other dates come from the laptop alone.
    assert {"data/menus/2026-11-03.json", "collected/official/menus/2026-11-03.json"} <= set(opened_files(workspace))


@pytest.mark.parametrize("laptop_page_time, kept", [
    (datetime.datetime(2026, 11, 2, 23, 15, tzinfo=PACIFIC), "copper kettle oatmeal"),   # laptop's is later
    (datetime.datetime(2026, 11, 2, 8, 0, tzinfo=PACIFIC), "action noon dish"),          # Action's is later
    (None, "action noon dish"),                                                           # laptop's time unknown
])
def test_of_two_same_day_captures_the_later_wins(workspace, laptop_page_time, kept):
    write_action_day(workspace, "2026-11-02", {
        ("Arrillaga", "Breakfast"): slot("2026-11-02", "2026-11-02T12:00:00-08:00", ["Action Noon Dish"])})
    if laptop_page_time:
        write_laptop_capture_time(workspace, "raw/2026-11-02/Arrillaga__Breakfast__c2026-11-02.html.gz", laptop_page_time)
    build_unified_tables()
    con = common.connect()
    assert rows(con, """SELECT dish_key FROM source_rows WHERE source = 'collector' AND date = DATE '2026-11-02'
                        AND hall = 'Arrillaga' AND meal = 'Breakfast' AND position = 1""") == [(kept,)]
    con.close()


# ---------------------------------------------------------------- the Stanfood adapter

def test_stanfood_days_after_the_mirror_come_from_the_action(workspace):
    write_action_stanfood_day(workspace, "2026-11-05", ["Action Stanfood Dish", "Second Action Dish"])
    write_action_stanfood_day(workspace, "2026-10-30", ["Refetched Stanfood Dish"])  # the mirror has this date too
    build_unified_tables()
    con = common.connect()
    assert rows(con, """SELECT date, source_file, captured_on, count(*) FROM source_rows WHERE source = 'stanfood'
                        AND date IN (DATE '2026-10-30', DATE '2026-11-05') GROUP BY ALL ORDER BY date""") == [
        # the later retrieval wins; its attributes are dated no earlier than the mirror's snapshot
        (D(2026, 10, 30), "collected/stanfood/raw/2026-10-30.json", D(2026, 11, 1), 1),
        (D(2026, 11, 5), "collected/stanfood/raw/2026-11-05.json", D(2026, 11, 5), 2)]
    con.close()
    opened = opened_files(workspace)
    assert "external-datasets/stanfood/raw/2026-10-30.json" not in opened
    assert {"collected/stanfood/raw/2026-10-30.json", "collected/stanfood/raw/2026-11-05.json"} <= set(opened)


# ---------------------------------------------------------------- absent or empty

def test_an_empty_collected_folder_changes_nothing(tmp_path, monkeypatch):
    hashes = []
    for name, make_empty_folders in [("absent", False), ("empty", True)]:
        workspace = make_workspace(tmp_path / name)
        if make_empty_folders:
            (workspace.collected / "official" / "menus").mkdir(parents=True)
            (workspace.collected / "stanfood" / "raw").mkdir(parents=True)
        point_pipeline_at(workspace, monkeypatch)
        build_unified_tables()
        hashes.append(file_hashes(workspace.build))
    assert hashes[0] == hashes[1]
