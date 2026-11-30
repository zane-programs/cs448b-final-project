"""Stage 1 adapter: this project's own collector (tier 1, priority 1).

The collector visits the official R&DE menu site several times a day and keeps one file per
menu date:

    data/menus/YYYY-MM-DD.json =
      {date, halls: {HallKey: {name, meals: {Slot: {status, latest_capture, n_distinct_versions,
                                                     captures[], items[]}}}}}

The site offers four slots per hall (Breakfast, Brunch, Lunch, Dinner) and publishes menus up
to a week ahead, so a file exists before its day and is rewritten until the day has passed.
Two tables come out of it:

    data/build/1_source_rows/collector.parquet   one row per dish of every slot that has a menu
    data/build/1_collector_slots.parquet         one row per hall x slot, with or without a menu

A slot last captured before its own date is a forecast. Its rows are written here like any
other; stage 2 leaves them out (defect forecast_capture).

The same files come from two archives: the laptop collector's (data/menus/ in the data directory)
and data/collected/official/menus/, which a GitHub Action gathered on 2026-11-10 and 11-11 before
it was retired (tools/collector/README.md). Where both have a date, each hall x slot comes whole
from one of them, by slot_rank() below.
"""
import csv
import datetime
import io

from pipeline import common

SOURCE = "collector"
# The site shows this notice in the place of a menu, as if it were a dish.
CLOSED_NOTICE = "Dining Hall Closed"
UNKNOWN_TIME = datetime.datetime.min.replace(tzinfo=datetime.timezone.utc)


def laptop_capture_times(inputs: list) -> dict[str, datetime.datetime]:
    """{raw page, as a capture names it: when that page was written}, from data/capture_times.csv
    in the data directory. The laptop collector's files record only the date of a capture; it
    rewrites a slot's raw page at every capture, so the page's modification time is the capture
    time. The pages themselves are not in the repository (71 MB of HTML), and git does not keep
    file times, so sync_sources.py writes the times to that file when it copies the menus."""
    path = common.data_dir() / "data" / "capture_times.csv"
    if not path.exists():
        return {}
    text = common.read_bytes(path, inputs).decode("utf-8")
    return {row["raw"]: datetime.datetime.fromisoformat(row["modified_at"]) for row in csv.DictReader(io.StringIO(text))}


def capture_time(menu: dict, laptop_times: dict) -> datetime.datetime:
    """When a slot's latest capture was made. The Action's files record it (collected_at); for the
    laptop's it is looked up in laptop_capture_times(). Unknown counts as the earliest time."""
    latest = next(c for c in menu["captures"] if c["collected_on"] == menu["latest_capture"])
    if "collected_at" in latest:
        return datetime.datetime.fromisoformat(latest["collected_at"])
    return laptop_times.get(latest.get("raw"), UNKNOWN_TIME)


def slot_rank(menu: dict, date: datetime.date, laptop_times: dict) -> tuple:
    """THE MERGE RULE, used only when both archives captured the same date x hall x slot.
    The higher rank is kept:
      1. a capture made on the menu's own date beats a forecast;
      2. then the later capture date (the more recent of two forecasts);
      3. then the later capture time (the later of two same-day captures).
    The slot is taken whole (menu, captures[], counts); the archives are never mixed within a
    slot. On a full tie the laptop's is kept."""
    latest = menu["latest_capture"]
    return (latest == date.isoformat(), latest, capture_time(menu, laptop_times))


def day_files() -> dict[str, list]:
    """{date: [(archive folder, file)]}, the laptop's first. The collectors write several times a
    day, so the file lists are taken once, here."""
    laptop, action = common.data_dir() / "data", common.collected_dir() / "official"
    archives = [laptop, action] if (action / "menus").is_dir() else [laptop]  # data/collected/ is optional
    by_date = {}
    for archive in archives:
        for path in common.sorted_files(archive / "menus", "[0-9]*.json"):
            by_date.setdefault(path.stem, []).append((archive, path))
    return dict(sorted(by_date.items()))


def run() -> list[dict]:
    halls = common.hall_aliases()
    inputs, rows, slots = [], [], []
    laptop_times = laptop_capture_times(inputs)
    for files in day_files().values():
        found = {}  # (hall key, slot) -> [(menu, source file)], in file order
        for archive, path in files:
            day = common.read_json(path, inputs)
            source_file = common.relative_to_data(path)
            date = datetime.date.fromisoformat(day["date"])
            if path.stem != day["date"]:
                common.fail(f"{source_file}: the file says its date is {day['date']}")
            for hall_key, hall_entry in day["halls"].items():
                for slot, menu in hall_entry["meals"].items():
                    found.setdefault((hall_key, slot), []).append((menu, source_file))

        for (hall_key, slot), candidates in found.items():
            # One archive: its slot. Both: the rule above (max keeps the first, the laptop's, on a tie).
            menu, source_file = candidates[0] if len(candidates) == 1 else \
                max(candidates, key=lambda c: slot_rank(c[0], date, laptop_times))
            items, status = menu["items"], menu["status"]
            if status not in ("ok", "empty") or (status == "empty") != (len(items) == 0):
                common.fail(f"{source_file}: {hall_key} {slot} has status {status!r} with {len(items)} items")
            if any(item["name"].strip() == CLOSED_NOTICE for item in items):
                if len(items) > 1:
                    common.fail(f"{source_file}: {hall_key} {slot} lists the closed notice next to other items")
                items, status = [], "closed_notice"  # defect collector_closed_notice

            latest = datetime.date.fromisoformat(menu["latest_capture"])
            capture_days = [capture["collected_on"] for capture in menu["captures"]]
            slots.append({
                "date": date, "hall": common.canonical_hall(hall_key, halls, source_file), "slot": slot,
                "status": status, "n_items": len(items), "n_captures": len(capture_days),
                "n_distinct_versions": menu["n_distinct_versions"],
                "first_capture": datetime.date.fromisoformat(min(capture_days)), "latest_capture": latest,
                "is_forecast": latest < date,
                # a menu that was forecast and then vanished from the site
                "had_menu_earlier": status == "empty" and any(c["n_items"] >= 2 for c in menu["captures"]),
            })

            for position, item in enumerate(items, start=1):
                tags = common.diet_tags([tag for tag, value in item["diet"].items() if value], source_file)
                rows.append(common.source_row(
                    halls, source=SOURCE, source_file=source_file, date=date,
                    hall_label=hall_key, meal_label=slot, position=position, dish_name=item["name"],
                    ingredients=item["ingredients"],
                    allergens=common.allergen_codes(item["allergens"], source_file),
                    trace_allergens=common.allergen_codes(item["trace_allergens"], source_file),
                    tags=common.tag_columns(tags, if_absent=False),  # the site's icons are all recorded
                    recipe_code=item["item_id"], captured_on=latest))

    common.halal_not_emitted(rows)
    common.write_source_rows(SOURCE, rows)
    hall_order = {row["hall"]: int(row["sort_order"]) for row in common.read_reference("halls")}
    slots.sort(key=lambda s: (s["date"], hall_order[s["hall"]], s["slot"]))
    common.write_rows("collector_slots", common.TABLES["collector_slots"], slots)
    return inputs


if __name__ == "__main__":
    run()
