"""Stage 1 adapter: FlammingFrost/Dining-Hall-Explorer (tier 1, priority 3).

A scrape of the official site for 13 dates, 2025-03-17 to 2025-03-29, one file per date and
meal slot:

    M-D-YYYY-<Meal>.json =
      {hall full name: [{dish_name, ingredients, allergens, trace_allergens, dietary_icons[]}]}

The date and the meal come from the file name. The files carry no capture time, so these rows
cannot be tested for being forecasts and are treated as captured on the day (captured_on is
NULL; sources.csv records capture_date_known = false).

Writes data/build/1_source_rows/flammingfrost.parquet.
"""
import datetime
import re

from pipeline import common

SOURCE = "flammingfrost"
MENUS = "external-datasets/FlammingFrost__Dining-Hall-Explorer/data/stanford_dining_menus"
FILE_NAME = re.compile(r"(\d{1,2})-(\d{1,2})-(\d{4})-(\w+)\.json")


def run() -> list[dict]:
    halls = common.hall_aliases()
    inputs, rows = [], []
    for path in common.sorted_files(common.data_dir() / MENUS, "*.json"):
        source_file = common.relative_to_data(path)
        name = FILE_NAME.fullmatch(path.name)
        if not name:
            common.fail(f"{source_file}: file name is not M-D-YYYY-<Meal>.json")
        month, day, year, meal_label = name.groups()
        date = datetime.date(int(year), int(month), int(day))
        menus = common.read_json(path, inputs)

        # R&DE's Brunch slot is always empty (weekend brunch is filed under Lunch), and so are
        # all 13 Brunch files. A Brunch file with dishes would land in the same service as the
        # Lunch file, so it stops the build instead of being merged silently.
        if meal_label == "Brunch" and any(menus.values()):
            common.fail(f"{source_file}: a Brunch file that is not empty")

        for hall_label, dishes in menus.items():
            for position, dish in enumerate(dishes, start=1):
                tags = common.diet_tags(dish["dietary_icons"], source_file)
                rows.append(common.source_row(
                    halls, source=SOURCE, source_file=source_file, date=date,
                    hall_label=hall_label, meal_label=meal_label, position=position,
                    dish_name=dish["dish_name"], ingredients=dish["ingredients"],
                    allergens=common.allergen_codes(common.split_list(dish["allergens"]), source_file),
                    trace_allergens=common.allergen_codes(common.split_list(dish["trace_allergens"]), source_file),
                    tags=common.tag_columns(tags, if_absent=False)))  # every icon on the site is scraped

    common.halal_not_emitted(rows)
    common.write_source_rows(SOURCE, rows)
    return inputs


if __name__ == "__main__":
    run()
