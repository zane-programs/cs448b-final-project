"""Stage 1 adapter: NeilMin/better-stanford-dining-menu (tier 1, priority 2).

A daily scrape of the official site, 2026-09-15 to 2026-10-31, with the same fields the
collector has (names, ingredients, allergens, tags, recipe codes):

    archive/YYYY/MM/YYYY-MM-DD.json =
      {date, scraped_at, halls: {hallkey: {Meal: [{name, ingredients, allergens[], trace_allergens[],
                                                   tags[], order, recipe_id?}]}}}

Only archive/ is read: it holds the menu as scraped on the day. The repository's live/ folder
holds forecasts of the coming week and is ignored, and no git history is read.

Writes data/build/1_source_rows/neilmin.parquet.
"""
import datetime

from pipeline import common

SOURCE = "neilmin"
ARCHIVE = "external-datasets/NeilMin__better-stanford-dining-menu/repo/data/menus/archive"


def run() -> list[dict]:
    halls = common.hall_aliases()
    inputs, rows = [], []
    for path in common.sorted_files(common.data_dir() / ARCHIVE, "*/*/*.json"):
        day = common.read_json(path, inputs)
        source_file = common.relative_to_data(path)
        date = datetime.date.fromisoformat(day["date"])
        if path.stem != day["date"]:
            common.fail(f"{source_file}: the file says its date is {day['date']}")
        captured_on = datetime.date.fromisoformat(day["scraped_at"][:10])  # the scraper's local date

        for hall_key, meals in day["halls"].items():
            for meal_label, items in meals.items():
                for item in items:
                    tags = common.diet_tags(item["tags"], source_file)
                    rows.append(common.source_row(
                        halls, source=SOURCE, source_file=source_file, date=date,
                        hall_label=hall_key, meal_label=meal_label, position=item["order"] + 1,
                        dish_name=item["name"], ingredients=item["ingredients"],
                        allergens=common.allergen_codes(item["allergens"], source_file),
                        trace_allergens=common.allergen_codes(item["trace_allergens"], source_file),
                        tags=common.tag_columns(tags, if_absent=False),  # every icon on the site is scraped
                        recipe_code=item.get("recipe_id"), captured_on=captured_on))

    common.halal_not_emitted(rows)
    common.write_source_rows(SOURCE, rows)
    return inputs


if __name__ == "__main__":
    run()
