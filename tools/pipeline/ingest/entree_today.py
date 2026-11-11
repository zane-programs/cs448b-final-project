"""Stage 1 adapter: entree.today (tier 2, priority 6).

An archive of Arrillaga's menus, 2022-05-11 to 2024-12, that a student site derived from the
official menu. It is the only source before 2024-03-27. One CSV, one line per ingredient:

    Ingredient,Dish,Meal,Date,Index,Vegetarian,Vegan,Gluten-Free

The hall is always Arrillaga, meals are lower-case, the lines are not sorted, and Index is the
dish's place in the official list for that meal (with gaps: the site skipped dishes that had no
ingredient list). It has no allergens and no halal tag. Three defects are handled here:

  entree_date_minus_1          lines dated 2024-11-04 or later are one day late
  entree_repeated_ingredients  a dish's whole ingredient list stored two to four times
  entree_index_collision       two dishes on one Index: two menu versions merged (flag only)

Writes data/build/1_source_rows/entree_today.parquet.
"""
import csv
import datetime
import io

from pipeline import common

SOURCE = "entree_today"
FILE = "external-datasets/entree.today/FoodsFinal.csv"
HEADER = ["Ingredient", "Dish", "Meal", "Date", "Index", "Vegetarian", "Vegan", "Gluten-Free"]
# The file is one day late from the day after the 2024 daylight-saving change (2024-11-03).
FIRST_LATE_DATE = datetime.date(2024, 11, 4)
FLAG = {"True": True, "False": False}


def one_copy(ingredients: list[str]) -> list[str]:
    """The list itself, or one copy of it when it is the same sequence repeated."""
    for length in range(1, len(ingredients) // 2 + 1):
        if len(ingredients) % length == 0 and ingredients == ingredients[:length] * (len(ingredients) // length):
            return ingredients[:length]
    return ingredients


def run() -> list[dict]:
    halls = common.hall_aliases()
    inputs = []
    text = common.read_bytes(common.data_dir() / FILE, inputs).decode("utf-8")
    reader = csv.DictReader(io.StringIO(text, newline=""))
    if reader.fieldnames != HEADER:
        common.fail(f"{FILE}: header is {reader.fieldnames}, expected {HEADER}")

    # One dish per (Date, Meal, Dish, Index), its ingredients in file order.
    dishes = {}
    for line in reader:
        key = (line["Date"], line["Meal"], line["Dish"], line["Index"])
        flags = (line["Vegetarian"], line["Vegan"], line["Gluten-Free"])
        dish = dishes.setdefault(key, {"ingredients": [], "flags": flags})
        if flags != dish["flags"] or not set(flags) <= set(FLAG):
            common.fail(f"{FILE}: unreadable or inconsistent diet flags {flags} on the lines of {key}")
        if line["Ingredient"].strip():
            dish["ingredients"].append(line["Ingredient"].strip())

    # entree_index_collision: services in which one Index holds two different dishes.
    dishes_at_index = {}
    for date_text, meal_label, dish_name, index in dishes:
        dishes_at_index.setdefault((date_text, meal_label, index), set()).add(dish_name)
    collided_services = {(date_text, meal_label) for (date_text, meal_label, _), names in dishes_at_index.items() if len(names) > 1}

    rows = []
    for (date_text, meal_label, dish_name, index), dish in dishes.items():
        original_date = datetime.date.fromisoformat(date_text)
        adjustments = []
        if (date_text, meal_label) in collided_services:
            adjustments.append("entree_index_collision")
        date = original_date
        if original_date >= FIRST_LATE_DATE:
            date = original_date - datetime.timedelta(days=1)
            adjustments.append("entree_date_minus_1")
        ingredients = one_copy(dish["ingredients"])
        if ingredients != dish["ingredients"]:
            adjustments.append("entree_repeated_ingredients")
        vegetarian, vegan, gluten_free = (FLAG[value] for value in dish["flags"])
        row = common.source_row(
            halls, source=SOURCE, source_file=FILE, date=date, hall_label="Arrillaga", meal_label=meal_label,
            position=int(index),  # replaced by a rank below
            dish_name=dish_name, ingredients=", ".join(ingredients),
            # the file marks a vegan dish Vegetarian=False; vegan implies vegetarian as everywhere else
            tags={"is_vegetarian": vegetarian or vegan, "is_vegan": vegan, "is_gluten_free": gluten_free, "is_halal": None},
            adjustments=adjustments)
        rows.append((original_date, row))

    # The shift makes the line dated 2024-11-04 land on 11-03, which the file already has (it
    # repeats that menu). Where two rows are now the same dish in the same service, the one with
    # the earlier original date stays.
    rows.sort(key=lambda pair: pair[0])
    kept, first_original_date = [], {}
    for original_date, row in rows:
        service_dish = (row["date"], row["meal"], row["dish_key"])
        if first_original_date.setdefault(service_dish, original_date) == original_date:
            kept.append(row)

    # position = dense rank of Index within the service
    services = {}
    for row in kept:
        services.setdefault((row["date"], row["meal"]), []).append(row)
    for service_rows in services.values():
        rank = {index: n for n, index in enumerate(sorted({row["position"] for row in service_rows}), start=1)}
        for row in service_rows:
            row["position"] = rank[row["position"]]

    common.write_source_rows(SOURCE, kept)
    return inputs


if __name__ == "__main__":
    run()
