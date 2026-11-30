"""Stage 1 adapter: Deanbarrow10/savor (tier 1, priority 5).

One scrape of the official site kept from a hackathon project: a single service (Wilbur Lunch,
2026-02-15) with full detail.

    stanford_inventory.json =
      {day: {iso_date}, location: {value}, meal, fetched_at,
       items: [{name, ingredients, allergens[], shared_equipment_allergens[], dietary_tags[]}]}

Writes data/build/1_source_rows/deanbarrow.parquet.
"""
import datetime

from pipeline import common

SOURCE = "deanbarrow"
FILE = "external-datasets/Deanbarrow10__savor/stanford_inventory.json"


def run() -> list[dict]:
    halls = common.hall_aliases()
    inputs, rows = [], []
    menu = common.read_json(common.data_dir() / FILE, inputs)
    date = datetime.date.fromisoformat(menu["day"]["iso_date"])
    captured_on = datetime.date.fromisoformat(menu["fetched_at"][:10])

    for position, item in enumerate(menu["items"], start=1):
        tags = common.diet_tags(item["dietary_tags"], FILE)
        rows.append(common.source_row(
            halls, source=SOURCE, source_file=FILE, date=date,
            hall_label=menu["location"]["value"], meal_label=menu["meal"], position=position,
            dish_name=item["name"], ingredients=item["ingredients"],
            allergens=common.allergen_codes(item["allergens"], FILE),
            trace_allergens=common.allergen_codes(item["shared_equipment_allergens"], FILE),
            tags=common.tag_columns(tags, if_absent=False),  # every icon on the site is scraped
            captured_on=captured_on))

    common.halal_not_emitted(rows)
    common.write_source_rows(SOURCE, rows)
    return inputs


if __name__ == "__main__":
    run()
