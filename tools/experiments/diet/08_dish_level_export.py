"""A dish-level table of the official fall 2026 menus, for exploring "pick your restrictions,
see what is left at a given meal".

One row per entree or side served outside the Thanksgiving break: date, hall, meal, dish, whether
it is a side or a standing or rotating entree, its published diet tags (halal -1 where the tag was
not published that day), its declared and shared-equipment allergens, and the label issue found
by 07_label_trust.py for that dish name, if any.

    uv run tools/experiments/diet/07_label_trust.py     # first: writes the label issues read here
    uv run tools/experiments/diet/08_dish_level_export.py

Writes data/build/experiments/diet/chart_data/dishes_by_service_official2026.csv.

Ported from analysis/diet/08_dish_level_export.py (old table). The old script read the rows that
02_choice.py had left in /tmp; this one rebuilds them with common.official_2026_rows(). Allergen
lists are written as 'EGG;MILK' text. Only label issues that 07 found on the v1 tables are attached.
"""
import numpy as np
import pandas as pd

from experiments.diet.common import codes_text, official_2026_rows, out_dir

chart_data = out_dir("diet", "chart_data")
examples_file = chart_data / "label_error_examples.csv"
if not examples_file.exists():
    raise SystemExit(f"{examples_file} is missing: run tools/experiments/diet/07_label_trust.py first")

rows = official_2026_rows()
rows = rows[rows["role"].isin(["entree", "side"]) & ~rows["in_break"]]
examples = pd.read_csv(examples_file)
examples = examples[examples["found"]]
label_issue = {example.dish: f"{example.label_kind} ({example.verdict})" for example in examples.itertuples()}

table = pd.DataFrame({
    "date": rows["date"], "weekday": rows["weekday"], "hall": rows["hall"], "meal": rows["meal"], "dish": rows["dish_name"],
    "kind": np.where(rows["role"] == "side", "side", rows["entree_kind"]),
    "vegan": rows["vegan"].astype(int), "vegetarian": rows["vegetarian"].astype(int),
    "gluten_free": rows["gluten_free"].astype(int),
    "halal": np.where(rows["halal_era"], rows["halal"].astype(int), -1),
    "contains": codes_text(rows["allergens"]).fillna(""), "shared_equipment": codes_text(rows["trace_allergens"]).fillna(""),
    "label_issue": rows["dish_name"].map(label_issue).fillna(""),
})
table.sort_values(["date", "hall", "meal", "kind", "dish"]).to_csv(chart_data / "dishes_by_service_official2026.csv", index=False)
print(len(table), table["kind"].value_counts().to_dict())
