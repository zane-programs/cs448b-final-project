"""Side datasets next to the menus: the SCOOPS portion study, the PLATES study and a 2024 nutrition snapshot.

  SCOOPS  (OSF; Stern, a smaller default meat spoon, Fall 2022 and Spring 2023): weighed meat by
          condition, meal and station, and the mix of meat types, set beside the protein mix of
          the menus (from dish names) at Stern and at all halls.
  PLATES  (OSF; Florence Moore, a "planetary plate" graphic, Jan-Feb 2020): the first rows of its
          data sheet, printed for reading.
  StanfordNutrition (davidmaemoto, a 2024 snapshot): calories and macros per dish, joined to the
          ingredient lists by dish name.

    uv run tools/experiments/ingredients/build_tables.py   # first
    uv run tools/experiments/ingredients/side_datasets.py

Needs files that are not in this repository (read with experiments.shared.extra_input, from
~/stanford-dining-data-exploration/external-datasets/ or $DINING_EXPLORATION_DIR). Only data
files are read: nothing under external-datasets/ is ever executed.

Writes side_scoops_spring_meat_types.csv, side_nutrition_2024.csv and
side_protein_mix_vs_scoops.csv in data/build/experiments/ingredients/.

Ported from analysis/ingredients/side_datasets.py (old table). Changes:
- Menu rows are `in_default_scope` and not `is_placeholder` (the old filter was service_validity
  == 'ok', which left out Arrillaga lunch and dinner from 2022-10 to 2023-04).
- Nutrition dishes are joined by v1's dish_key (pipeline.common.dish_key), not a plain lower-case.
- The protein regexes over dish names are the script's own and are kept.
- PLATES is an .xlsx file; reading it needs openpyxl, which is not in this project's environment,
  so the script says so and goes on.
"""
import json
import re

import pandas as pd

from experiments.shared import DEFAULT_SCOPE
from experiments.ingredients.common import OFFICIAL_2026, OUT, extra_input, load_versions, menu, show_all
from pipeline.common import dish_key

show_all()
SCOOPS = "external-datasets/osf-scoops-portion-nudge/weights/"

# ---- SCOOPS, Fall 2022 ----------------------------------------------------------------------------
summary = pd.read_csv(extra_input(SCOOPS + "weights_summary_2022-12-13.csv"))
print("## SCOOPS Fall 2022: weighed meat by stage, condition, meal and station")
print(summary.groupby(["stage", "condition", "meal", "station"]).agg(
    days=("date", "nunique"), lbs=("delta", "sum"), swipes=("swipes", "sum"), mean_norm=("delta_norm", "mean")).round(3))
print(summary.meat_type.value_counts().to_string())
day_weights = pd.read_csv(extra_input(SCOOPS + "day_weights_2022-12-13.csv"))
print(day_weights.groupby(["condition", "meal", "station"]).agg(
    days=("date", "nunique"), lbs=("delta", "sum"), prop=("delta_prop", "mean")).round(3))
print(day_weights.meat_type.str.strip().str.lower().value_counts().to_string())

# ---- SCOOPS, Spring 2023 --------------------------------------------------------------------------
spring = pd.read_csv(extra_input(SCOOPS + "wt_prep_combined_v2.csv"))
spring["meat_type"] = spring.meat_type.str.strip().str.lower()
print("\n## SCOOPS Spring 2023")
print(spring.groupby(["condition", "meal"]).agg(
    days=("date", "nunique"), wn_target_lunch=("weight_norm_target_lunch", "mean"),
    wn_total_lunch=("weight_norm_total_lunch", "mean"), wn_total_dinner=("weight_norm_total_dinner", "mean")).round(3))
print(spring.meat_type.value_counts().to_string())
print(spring.meal_name.value_counts().head(20).to_string())
spring.groupby("meat_type").size().to_csv(OUT / "side_scoops_spring_meat_types.csv")

# ---- PLATES -----------------------------------------------------------------------------------------
plates_path = extra_input("external-datasets/osf-plates-planetary-plate/PLATES__data.xlsx")
try:
    print("\n## PLATES (first 40 rows)")
    print(pd.read_excel(plates_path).head(40).to_string())
except ImportError as error:
    print(f"PLATES not read: {error} (an .xlsx file needs openpyxl, which this environment does not have)")

# ---- StanfordNutrition, 2024 ------------------------------------------------------------------------
with open(extra_input("external-datasets/davidmaemoto__StanfordNutrition/food_data.json")) as file:
    nutrition_json = json.load(file)


def number(text):
    found = re.search(r"[\d.]+", text or "")
    return float(found.group(0)) if found else None


rows = []
for hall, meals in nutrition_json.items():
    for meal, dishes in meals.items():
        for dish, values in dishes.items():
            fields = {value.split(":")[0].strip().lower(): value.split(":", 1)[1].strip() for value in values if ":" in value}
            rows.append(dict(hall=hall, meal=meal, dish=dish, serving=fields.get("serving size"),
                             kcal=number(fields.get("calories")), carbs_g=number(fields.get("carbs")),
                             fat_g=number(fields.get("fat")), protein_g=number(fields.get("protein"))))
nutrition = pd.DataFrame(rows)
nutrition["dish_key"] = nutrition.dish.map(dish_key)
nutrition.to_csv(OUT / "side_nutrition_2024.csv", index=False)
print("\n## StanfordNutrition 2024")
print(nutrition.describe().round(1).to_string())
print(nutrition.dish_key.nunique(), "distinct dishes")
print(nutrition.sort_values("kcal", ascending=False).drop_duplicates("dish_key").head(10)[
    ["dish", "serving", "kcal", "fat_g", "protein_g"]].to_string())
versions = load_versions()
latest = versions.sort_values("last_date").drop_duplicates("dish_key", keep="last")[["dish_key", "n_terms"]]
joined = nutrition.drop_duplicates("dish_key").merge(latest, on="dish_key", how="left")
print(f"nutrition dishes with an ingredient list: {joined.n_terms.notna().sum()} of {len(joined)}")
print(joined[["kcal", "n_terms"]].corr(method="spearman").to_string())

# ---- the protein mix of the menus against the SCOOPS meat types ------------------------------------------
dishes = menu(f"{DEFAULT_SCOPE} AND meal IN ('Lunch', 'Dinner')", "date, hall, meal, dish_key, dish_name, source")
PROTEINS = [
    ("chicken", r"chicken|poultry"),
    ("beef", r"beef|steak|brisket|bulgogi|short rib|tri.?tip|oxtail|ropa vieja|barbacoa|carne asada|bourguignon"),
    ("pork", r"pork|carnitas|bacon|ham\b|al pastor|char siu|kalua|kahlua|chorizo|sausage|lechon|tonkatsu"),
    ("fish/seafood", r"salmon|fish|cod\b|pollock|tilapia|shrimp|tuna|basa|catfish|barramundi|mahi|halibut|trout|"
                     r"rockfish|seafood|swai|snapper"),
    ("turkey", r"turkey"),
    ("lamb", r"lamb"),
]
PLANT_ANALOGUE = re.compile(r"plant|vegan|tofu|chick'?n|beyond|impossible|gardein|meatless|\"")


def protein_of(name):
    """The first protein named in the dish name, or None (plant analogues excluded first)."""
    lowered = str(name).lower()
    if PLANT_ANALOGUE.search(lowered):
        return None
    for protein, pattern in PROTEINS:
        if re.search(pattern, lowered):
            return protein
    return None


dishes["protein"] = dishes.dish_name.map(protein_of)
official = dishes.source.isin(OFFICIAL_2026)
menus = [
    ("Arrillaga 2022-05..2023-05 (entree)", (dishes.source == "entree_today") & (dishes.dt < "2023-06-01")),
    ("Stern 2024-03..2025-06 (stanfood)", (dishes.hall == "Stern") & (dishes.source == "stanfood") & (dishes.dt < "2025-07-01")),
    ("Stern fall 2026 (official)", (dishes.hall == "Stern") & official),
    ("All halls fall 2026 (official)", official),
]
mix = []
for label, selected in menus:
    with_protein = dishes[selected & dishes.protein.notna()]
    mix.append(dict(menu=label, meat_dish_rows=len(with_protein),
                    **with_protein.protein.value_counts(normalize=True).round(3).to_dict()))
fall_trays = summary[summary.stage != "pilot"].meat_type.str.lower().replace({"fish": "fish/seafood"})
mix.append(dict(menu="SCOOPS Stern Fall 2022 weighed trays", meat_dish_rows=len(fall_trays),
                **fall_trays.value_counts(normalize=True).round(3).to_dict()))
spring_trays = spring[spring.meat_type.isin(["chicken", "beef", "pork", "fish", "turkey"])].meat_type.replace(
    {"fish": "fish/seafood"})
mix.append(dict(menu="SCOOPS Stern Spring 2023 weighed trays", meat_dish_rows=len(spring_trays),
                **spring_trays.value_counts(normalize=True).round(3).to_dict()))
mix = pd.DataFrame(mix).fillna(0)
print("\n## Protein mix: menu rows (from dish names) and SCOOPS weighed trays")
print(mix.to_string())
mix.to_csv(OUT / "side_protein_mix_vs_scoops.csv", index=False)

# ---- how often each protein is on a fall 2026 lunch or dinner menu at all -------------------------------
per_service = dishes[official].groupby(["date", "hall", "meal"]).protein.agg(lambda found: set(found.dropna()))
MAIN = ["chicken", "beef", "pork", "fish/seafood"]
print(f"\nfall 2026 lunch/dinner services: {len(per_service)}; share with at least one dish of:",
      {protein: round(per_service.map(lambda found: protein in found).mean(), 3) for protein in MAIN})
stern = per_service[per_service.index.get_level_values("hall") == "Stern"]
print(f"Stern only: {len(stern)}",
      {protein: round(stern.map(lambda found: protein in found).mean(), 3) for protein in MAIN})
