"""Stage 1 adapter: this project's own collector (tier 1, priority 1).

The collector visits the official R&DE menu site several times a day and keeps one file per
menu date:

    data/menus/YYYY-MM-DD.json =
      {date, halls: {HallKey: {name, meals: {Slot: {status, latest_capture, n_distinct_versions,
                                                     captures[], items[]}}}}}

The site offers four slots per hall (Breakfast, Brunch, Lunch, Dinner) and publishes menus up
to a week ahead, so a file exists before its day and is rewritten until the day has passed.
Two tables come out of it:

    build/1_source_rows/collector.parquet   one row per dish of every slot that has a menu
    build/1_collector_slots.parquet         one row per hall x slot, with or without a menu

A slot last captured before its own date is a forecast. Its rows are written here like any
other; stage 2 leaves them out (defect forecast_capture).
"""
import datetime

from pipeline import common

SOURCE = "collector"
# The site shows this notice in the place of a menu, as if it were a dish.
CLOSED_NOTICE = "Dining Hall Closed"


def run() -> list[dict]:
    halls = common.hall_aliases()
    inputs, rows, slots = [], [], []
    # The collector writes hourly: the file list is taken once, here.
    files = common.sorted_files(common.data_dir() / "data" / "menus", "[0-9]*.json")
    for path in files:
        day = common.read_json(path, inputs)
        source_file = common.relative_to_data(path)
        date = datetime.date.fromisoformat(day["date"])
        if path.stem != day["date"]:
            common.fail(f"{source_file}: the file says its date is {day['date']}")

        for hall_key, hall_entry in day["halls"].items():
            for slot, menu in hall_entry["meals"].items():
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
