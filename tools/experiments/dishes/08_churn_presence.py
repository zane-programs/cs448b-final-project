"""Two checks inside Stanfood's lunch and dinner menus:
  (a) the share of services with at least one dish whose name mentions beef, tofu, chicken,
      pork, fish or a plant-based meat, by academic year;
  (b) dish churn: how many of each academic year's dishes Stanfood had never listed before,
      and how much the two years' dish lists overlap.

    uv run tools/experiments/dishes/08_churn_presence.py

Ported from analysis/dishes/08_churn_presence.py (old table). Change of method: Stanfood's own
rows come from common.source_rows_in_scope() instead of service_validity == 'ok'. "First
listed" is still the first date in Stanfood's rows (not dishes.stanfood_first_seen, which is
the first date of Stanfood's foodId and can come from another name).
"""
import pandas as pd

from common import count_services, proteins, source_rows_in_scope

pd.set_option("display.width", 200)

stanfood = source_rows_in_scope(sources=["stanfood"])
stanfood = stanfood[stanfood["meal"].isin(["Lunch", "Dinner"])].copy()
SHOWN = ["beef", "tofu", "chicken", "pork", "fish", "plant-based meat"]
protein_of = {key: proteins(key) for key in stanfood["dish_key"].unique()}
for protein in SHOWN:
    stanfood[protein] = stanfood["dish_key"].map(lambda key: protein in protein_of[key])

# (a) A service counts once if any of its dishes names the protein.
per_service = stanfood.groupby(["ay", "date", "hall", "meal"])[SHOWN].any()
presence = per_service.groupby("ay").mean().mul(100).round(1)
presence["n_services"] = stanfood.groupby("ay").apply(count_services, include_groups=False)
print("% of lunch + dinner services with at least one dish naming the protein (Stanfood; ay 2024 = AY24-25):")
print(presence.to_string())

# (b) Churn between academic years 2024 and 2025.
first_listed = stanfood.groupby("dish_key")["dt"].min()
for year in [2024, 2025]:
    year_rows = stanfood[stanfood["ay"] == year]
    keys = year_rows["dish_key"].unique()
    new = [key for key in keys if first_listed[key] >= pd.Timestamp(f"{year}-08-01")]
    print(f"ay {year}: distinct lunch + dinner dishes {len(keys)}, first listed this year {len(new)} "
          f"({len(new) / len(keys):.2f}); share of rows that are such dishes {year_rows['dish_key'].isin(new).mean():.2f}")
previous = set(stanfood[stanfood["ay"] == 2024]["dish_key"])
current = set(stanfood[stanfood["ay"] == 2025]["dish_key"])
print(f"Jaccard of the ay 2024 and ay 2025 dish lists: {len(previous & current) / len(previous | current):.2f}; "
      f"ay 2024 dishes not listed in ay 2025: {len(previous - current)} of {len(previous)}")
