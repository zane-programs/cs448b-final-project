"""Stage 1 adapter: Stanfood (tier 3, priority 7), used with permission.

Stanfood (https://stanfood.live, by Alexander Yue) is a student app that shows the dining
menus. The mirror holds the app's own day response for every date from 2024-03-10 to
2026-11-01, and it is the only source for most halls between 2024-03-27 and 2026-09-14:

    raw/YYYY-MM-DD.json =
      {"status", "value": {"rows": [[foodId, hall, meal], ...],
                           "foods": {foodId: {name, allergens[], photo}}}}

What to know when reading its rows:

  * Names, halls and meals are per day. Everything else (tags, allergens, photo) is ONE value
    per foodId, the value the app held on the day it was mirrored, repeated on every past date.
    captured_on is therefore the mirror date for every row (sources.csv attributes_snapshot_date).
  * `allergens` mixes two things: upper-case tokens are allergen codes, the others diet tags.
  * A diet tag is either present or absent. Absent does not mean "no": the app has no tags at
    all for dishes it first saw from early 2025. So a missing tag is NULL here, never False.
  * It has no ingredients, no order within a menu, and no brunch.

Days after the mirror are in data/collected/stanfood/raw/, in the same format: 2026-11-02 to
11-11 were fetched by a GitHub Action, each on its own day; later days are fetched by hand with
tools/collector/collect_stanfood.py (tools/collector/README.md). day_files() says which file is
read for a date that both folders have.

Writes data/build/1_source_rows/stanfood.parquet.
"""
import datetime

from pipeline import common

SOURCE = "stanfood"
RAW = "external-datasets/stanfood/raw"
COLLECTED_RAW = "stanfood/raw"  # under common.collected_dir()
# A summer-conference label for the same hall (2025-07-04 to 2025-07-17); halls.csv maps it.
CONFERENCE_LABEL = "florence moore (conferences only)"


def day_files(snapshot: datetime.date) -> dict[str, tuple]:
    """{date: (file, captured_on)}. THE MERGE RULE: the mirror covers dates through its snapshot
    (2026-11-01) and data/collected/ the dates after it. Where both have a date, the later
    retrieval wins, and that is always the file in data/collected/: the mirror was retrieved
    once, on the snapshot date, before anything else fetched Stanfood. The losing file is not
    opened.

    captured_on dates a row's attributes. For the mirror it is the snapshot date (every food
    carries the value the app held then). A file in data/collected/ records no retrieval time,
    so captured_on is the file's own date, or the snapshot date if that is later. That is exact
    for the days the Action fetched (each on its day). KNOWN LIMIT: a day fetched afterwards by
    hand was retrieved later than its own date, so its attributes are dated too early."""
    files = {path.stem: (path, snapshot) for path in common.sorted_files(common.data_dir() / RAW, "*.json")}
    collected = common.collected_dir() / COLLECTED_RAW
    for path in sorted(collected.glob("*.json")) if collected.is_dir() else []:
        files[path.stem] = (path, max(datetime.date.fromisoformat(path.stem), snapshot))
    return dict(sorted(files.items()))


def run() -> list[dict]:
    halls = common.hall_aliases()
    snapshot = next(row["attributes_snapshot_date"] for row in common.read_reference("sources") if row["source"] == SOURCE)
    inputs, rows = [], []
    n_duplicates = n_unknown_food = 0

    for path, captured_on in day_files(datetime.date.fromisoformat(snapshot)).values():
        response = common.read_json(path, inputs)
        source_file = common.relative_to_data(path)
        date = datetime.date.fromisoformat(path.stem)
        if response.get("status") != "success":
            common.fail(f"{source_file}: response status is {response.get('status')!r}")
        foods = response["value"]["foods"]

        kept = {}       # (foodId, hall label, meal label) -> its row; the app repeats rows
        position = {}   # (hall, meal) -> dishes kept so far
        for food_id, hall_label, meal_label in response["value"]["rows"]:
            if food_id not in foods:
                n_unknown_food += 1
                continue
            if (food_id, hall_label, meal_label) in kept:  # defect stanfood_duplicate_rows
                first = kept[(food_id, hall_label, meal_label)]
                first["adjustments"] = sorted({*first["adjustments"], "stanfood_duplicate_rows"})
                n_duplicates += 1
                continue
            food = foods[food_id]
            tokens = food["allergens"]
            service = (common.canonical_hall(hall_label, halls, source_file), common.canonical_meal(meal_label, source_file))
            position[service] = position.get(service, 0) + 1
            row = common.source_row(
                halls, source=SOURCE, source_file=source_file, date=date,
                hall_label=hall_label, meal_label=meal_label, position=position[service], dish_name=food["name"],
                allergens=common.allergen_codes([t for t in tokens if t.isupper()], source_file),
                tags=common.tag_columns(common.diet_tags([t for t in tokens if not t.isupper()], source_file), if_absent=None),
                stanfood_food_id=food_id, photo_url=food["photo"], captured_on=captured_on,
                adjustments=["stanfood_flomo_conference"] if hall_label.lower() == CONFERENCE_LABEL else [])
            kept[(food_id, hall_label, meal_label)] = row
            rows.append(row)

    common.write_source_rows(SOURCE, rows)
    print(f"  {'':<14} {n_duplicates:,} repeated rows dropped; {n_unknown_food:,} rows naming a foodId the day's foods lack")
    return inputs


if __name__ == "__main__":
    run()
