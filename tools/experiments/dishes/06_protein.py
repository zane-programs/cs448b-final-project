"""Which proteins do lunch and dinner dish names mention, and does the mix change by year or
hall when measured inside one source? Also the published vegan and vegetarian tags beside it,
so a change in a source's tagging can be told apart from a change in the menu.

The unit is a dish row in one source's own menus (before the pipeline keeps one source per
service). Proteins come from the name by common.proteins() (this angle's word lists).

    uv run tools/experiments/dishes/06_protein.py

Ported from analysis/dishes/06_protein.py (old table). Changes of method:
  - Each source's rows come from common.source_rows_in_scope() (forecasts left out, the default
    scope applied per source); the sources are the old script's: Stanfood, entree.today, and the
    official site as neilmin and collector (the old own_collector).
  - "any tag" is any of the published vegetarian, vegan, gluten-free or halal tags (the old
    diet_flags column, which v1 dropped).
  - The 2026 overlap keeps its old window (2026-09-15 to 11-01).
Writes chart_data/protein_monthly_by_source.csv to data/build/experiments/dishes/.
"""
import pandas as pd

from common import (ALL_PROTEINS, CHART_DATA, MEATS, PLANT_PROTEINS, any_published_tag, is_true, proteins,
                    source_rows_in_scope)

pd.set_option("display.width", 300)
pd.set_option("display.max_columns", 30)

rows = source_rows_in_scope(sources=["stanfood", "entree_today", "neilmin", "collector"])
rows = rows[rows["meal"].isin(["Lunch", "Dinner"])].copy()
protein_of = {key: proteins(key) for key in rows["dish_key"].unique()}
for protein in ALL_PROTEINS:
    rows[protein] = rows["dish_key"].map(lambda key: protein in protein_of[key])
rows["any_meat"] = rows[MEATS].any(axis=1)
rows["plant_protein"] = rows[PLANT_PROTEINS].any(axis=1)
rows["any_tag"] = any_published_tag(rows)
rows["vegan_tag"] = is_true(rows["is_vegan"])
rows["vegetarian_tag"] = is_true(rows["is_vegetarian"])


def table(frame: pd.DataFrame, by) -> pd.DataFrame:
    """% of rows naming each protein, the row count, and % of rows with each published tag."""
    groups = frame.groupby(by)
    result = groups[ALL_PROTEINS + ["any_meat", "plant_protein"]].mean().mul(100).round(2)
    result["n_rows"] = groups.size()
    result["vegan_tag_true_%"] = groups["vegan_tag"].mean().mul(100).round(2)
    result["vegetarian_tag_true_%"] = groups["vegetarian_tag"].mean().mul(100).round(2)
    result["any_tag_%"] = groups["any_tag"].mean().mul(100).round(2)
    return result


def same_services(frame: pd.DataFrame, sources: list[str]) -> pd.DataFrame:
    """Rows of services that every one of `sources` lists, so they are compared on the same meals."""
    frame = frame[frame["source"].isin(sources)]
    n_sources = frame.groupby(["date", "hall", "meal"])["source"].nunique()
    shared = n_sources[n_sources == len(sources)].index
    return frame.set_index(["date", "hall", "meal"]).loc[shared].reset_index()


print("The 25 most frequent dishes counted as beef (to check the word list):")
print(rows[rows["beef"]]["dish_key"].value_counts().head(25).to_string())

stanfood = rows[rows["source"] == "stanfood"].copy()
print("\n== Stanfood, by academic year (ay 2024 = Aug 2024 to Jul 2025), all halls ==")
print(table(stanfood, "ay").to_string())

# The same part of each year: 15 Sep to 1 Nov.
month_day = stanfood["dt"].dt.strftime("%m-%d")
autumn = stanfood[(month_day >= "09-15") & (month_day <= "11-01")]
print("\n== Stanfood, 15 Sep to 1 Nov of each year ==")
print(table(autumn, autumn["dt"].dt.year).to_string())

# Months of teaching only (no summer, no December or September).
teaching = stanfood[stanfood["month"].isin([1, 2, 3, 4, 5, 10, 11])]
print("\n== Stanfood, months Jan-May and Oct-Nov only, by academic year ==")
print(table(teaching, "ay").to_string())

window_2026 = rows[(rows["dt"] >= "2026-09-15") & (rows["dt"] <= "2026-11-01")]
overlap_2026 = same_services(window_2026, ["stanfood", "neilmin"])
print(f"\n== 2026-09-15 to 11-01, services both list ({overlap_2026[['date', 'hall', 'meal']].drop_duplicates().shape[0]}): "
      "Stanfood vs neilmin ==")
print(table(overlap_2026, "source").to_string())

entree = rows[rows["source"] == "entree_today"]
print("\n== entree.today (Arrillaga only), by academic year ==")
print(table(entree, "ay").to_string())

window_2024 = rows[(rows["hall"] == "Arrillaga") & (rows["dt"] >= "2024-03-27") & (rows["dt"] <= "2024-11-03")]
overlap_2024 = same_services(window_2024, ["stanfood", "entree_today"])
print(f"\n== Arrillaga 2024-03-27 to 11-03, services both list ({overlap_2024[['date', 'hall', 'meal']].drop_duplicates().shape[0]}): "
      "Stanfood vs entree.today ==")
print(table(overlap_2024, "source").to_string())

# neilmin and the collector both copy the official site; where both list a service, count it once.
official = rows[rows["source"].isin(["neilmin", "collector"])].drop_duplicates(["date", "hall", "meal", "dish_key"])
print("\n== Official site from 2026-09-15 (neilmin and collector) ==")
print(table(official, "ay").to_string())

print("\n== Stanfood by hall, ay 2024 vs ay 2025 (% of rows) ==")
two_years = stanfood[stanfood["ay"].isin([2024, 2025])]
by_hall = two_years.groupby(["hall", "ay"])[["beef", "chicken", "pork", "fish", "plant-based meat", "tofu",
                                             "plant_protein", "any_meat"]].mean().mul(100).round(1).unstack("ay")
print(by_hall.to_string())

beef_2024 = set(stanfood[(stanfood["ay"] == 2024) & stanfood["beef"]]["dish_key"])
beef_2025 = set(stanfood[(stanfood["ay"] == 2025) & stanfood["beef"]]["dish_key"])
counts_2025 = stanfood[(stanfood["ay"] == 2025) & stanfood["beef"]]["dish_key"].value_counts()
counts_2024 = stanfood[(stanfood["ay"] == 2024) & stanfood["beef"]]["dish_key"].value_counts()
print("\nay 2025 beef dishes not listed in ay 2024 (most frequent):",
      counts_2025[[key not in beef_2024 for key in counts_2025.index]].head(20).to_dict())
print("ay 2024 beef dishes not listed in ay 2025 (most frequent):",
      counts_2024[[key not in beef_2025 for key in counts_2024.index]].head(15).to_dict())

plant_based = stanfood[stanfood["plant-based meat"]]
print("\nplant-based meat dishes by academic year (Stanfood):")
print(plant_based.groupby("ay")["dish_key"].agg(lambda keys: keys.value_counts().head(8).to_dict()).to_string())

# Monthly series per source, for a chart.
series = pd.concat([stanfood.assign(series="stanfood"), official.assign(series="official"),
                    entree.assign(series="entree_today (Arrillaga)")])
monthly = series.groupby(["series", "ym"])[ALL_PROTEINS + ["plant_protein", "any_meat"]].mean().mul(100).round(2)
monthly["n_rows"] = series.groupby(["series", "ym"]).size()
monthly.reset_index().to_csv(CHART_DATA / "protein_monthly_by_source.csv", index=False)
print(f"\nwrote {CHART_DATA / 'protein_monthly_by_source.csv'}")
