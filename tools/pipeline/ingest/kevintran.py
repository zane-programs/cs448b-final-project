"""Stage 1 adapter: kevintran-git/stanford_food (tier 1, priority 4).

Six snapshots of the official site from May 2025. Each file is one scrape of a seven-day
window, with the dishes of a meal de-duplicated across halls:

    menu_YYYYMMDD-HHMM_<hash>.json =
      {"M/D/YYYY - Weekday": {Meal: {participating_halls_count,
                                     exclusive_by_hall: {hall: [dish]},
                                     partially_shared: [{details: dish, served_at: [hall]}],
                                     available_everywhere: [dish]}}}
      dish = {name, ingredients, allergens, trace_allergens, dietary_info{gluten_free, vegetarian, vegan, halal}}

Meals are Lunch and Dinner only. Three things need care:

  * A menu date appears in several snapshots. The latest snapshot that contains it is used, and
    its date is the row's captured_on. Most dates were only ever captured ahead of time; those
    rows are forecasts and stage 2 leaves them out (defect forecast_capture).
  * "available_everywhere" does not say which halls took part, so it is expanded to every hall
    named elsewhere in the same meal. The file's own participating_halls_count must agree.
  * The vegetarian and vegan flags are False on every dish in every file (a scraper bug), so
    they are written as NULL (defect kevintran_veg_flags). Gluten-free is real.

Writes data/build/1_source_rows/kevintran.parquet.
"""
import datetime
import re

from pipeline import common

SOURCE = "kevintran"
FOLDER = "external-datasets/kevintran-stanford_food"
FILE_NAME = re.compile(r"menu_(\d{4})(\d{2})(\d{2})-\d{4}_\w+\.json")


def run() -> list[dict]:
    halls = common.hall_aliases()
    inputs, rows = [], []

    # For each menu date, the latest snapshot that contains it (file names sort by capture time).
    latest = {}
    for path in common.sorted_files(common.data_dir() / FOLDER, "menu_*.json"):
        name = FILE_NAME.fullmatch(path.name)
        if not name:
            common.fail(f"{common.relative_to_data(path)}: file name is not menu_YYYYMMDD-HHMM_<hash>.json")
        captured_on = datetime.date(*map(int, name.groups()))
        for day_label, day in common.read_json(path, inputs).items():
            date = datetime.datetime.strptime(day_label.split(" - ")[0].strip(), "%m/%d/%Y").date()
            latest[date] = (common.relative_to_data(path), captured_on, day)

    for date, (source_file, captured_on, day) in sorted(latest.items()):
        for meal_label, block in day.items():
            exclusive, shared, everywhere = block["exclusive_by_hall"], block["partially_shared"], block["available_everywhere"]
            halls_seen = sorted(set(exclusive) | {hall for entry in shared for hall in entry["served_at"]})
            if len(halls_seen) != block["participating_halls_count"]:
                common.fail(f"{source_file}: {date} {meal_label} names {len(halls_seen)} halls but says "
                            f"{block['participating_halls_count']} took part; available_everywhere cannot be expanded")

            for hall_label in halls_seen:
                dishes = (exclusive.get(hall_label, [])
                          + [entry["details"] for entry in shared if hall_label in entry["served_at"]]
                          + everywhere)
                for position, dish in enumerate(dishes, start=1):
                    info = dish["dietary_info"]
                    common.diet_tags(info, source_file)  # only checks that the keys are known tags
                    rows.append(common.source_row(
                        halls, source=SOURCE, source_file=source_file, date=date,
                        hall_label=hall_label, meal_label=meal_label, position=position,
                        dish_name=dish["name"], ingredients=dish["ingredients"],
                        # "None" and "None mentioned" are the scraper's words for an empty list
                        allergens=common.allergen_codes(common.split_list(dish["allergens"]), source_file),
                        trace_allergens=common.allergen_codes(common.split_list(dish["trace_allergens"]), source_file),
                        tags={"is_vegetarian": None, "is_vegan": None,
                              "is_gluten_free": info["gluten_free"], "is_halal": info["halal"]},
                        captured_on=captured_on, adjustments=["kevintran_veg_flags"]))

    common.halal_not_emitted(rows)
    common.write_source_rows(SOURCE, rows)
    return inputs


if __name__ == "__main__":
    run()
