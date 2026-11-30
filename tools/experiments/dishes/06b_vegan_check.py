"""Is the drop in Stanfood's vegan share in academic year 2025 a change in the menu, or in
Stanfood's tagging?

Re-labels each Stanfood lunch and dinner row with the dish's label in the official sources
(vegan if at least half of the official rows of that dish_key are tagged vegan), then compares,
per academic year, the vegan share by that fixed label with Stanfood's own vegan tag and with
the share of rows that carry any tag at all. Also prints Stanfood's tag coverage by month, and
for dishes first listed by Stanfood from August 2025 against older ones.

    uv run tools/experiments/dishes/06b_vegan_check.py

Ported from analysis/dishes/06b_vegan_check.py (old table). Changes of method:
  - "Official" is every source_tier 1 or 2 source (collector, neilmin, flammingfrost, kevintran,
    deanbarrow, entree.today). The old list also had maleeka_sql (one week of Nov 2025), which is
    not a v1 source.
  - Rows come from common.source_rows_in_scope(): kevintran's forecast menus are left out.
  - "any tag" is any of the published vegetarian, vegan, gluten-free or halal tags (the old
    diet_flags column, which v1 dropped).
  - Added at the end: the same per-year counts split by v1's diet_tag_coverage, the pipeline's
    own reading of when a missing Stanfood tag means "no" (positive_only) or "unknown" (none).
"""
import pandas as pd

from common import any_published_tag, is_true, load, source_rows_in_scope

pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 100)

rows = source_rows_in_scope()
rows = rows[rows["meal"].isin(["Lunch", "Dinner"])]

# The dish's label in the official sources, where they state one.
official = rows[rows["source_tier"].isin([1, 2]) & rows["is_vegan"].notna()]
official_vegan = official.groupby("dish_key")["is_vegan"].mean() >= 0.5

stanfood = rows[rows["source"] == "stanfood"].copy()
stanfood["official_vegan"] = stanfood["dish_key"].map(official_vegan)
stanfood["any_tag"] = any_published_tag(stanfood)
stanfood["vegan_tag"] = is_true(stanfood["is_vegan"])

by_year = stanfood.groupby("ay")
print("Stanfood lunch + dinner rows by academic year (ay 2024 = Aug 2024 to Jul 2025):")
print(pd.DataFrame({
    "n": by_year.size(),
    "lookup_coverage_%": by_year["official_vegan"].apply(lambda labels: 100 * labels.notna().mean()).round(1),
    "vegan_by_official_lookup_%": by_year["official_vegan"].apply(
        lambda labels: 100 * labels.dropna().astype(bool).mean()).round(1),
    "stanfood_vegan_tag_%": by_year["vegan_tag"].mean().mul(100).round(1),
    "stanfood_any_tag_%": by_year["any_tag"].mean().mul(100).round(1),
}).to_string())

print("\nStanfood tag coverage by month:")
print(stanfood.groupby("ym").agg(
    n=("dish_key", "size"),
    any_tag=("any_tag", lambda tagged: round(100 * tagged.mean(), 1)),
    vegan_tag=("vegan_tag", lambda tagged: round(100 * tagged.mean(), 1)),
).to_string())

# Dishes Stanfood first lists from August 2025 against older ones, in academic year 2025.
first_listed = stanfood.groupby("dish_key")["dt"].min()
stanfood["new_from_2025_08"] = stanfood["dish_key"].map(first_listed) >= "2025-08-01"
year_2025 = stanfood[stanfood["ay"] == 2025]
print(f"\nay 2025 Stanfood rows: any-tag coverage for dishes first listed from 2025-08: "
      f"{100 * year_2025[year_2025['new_from_2025_08']]['any_tag'].mean():.1f}%, older dishes: "
      f"{100 * year_2025[~year_2025['new_from_2025_08']]['any_tag'].mean():.1f}%; "
      f"share of rows that are new dishes: {100 * year_2025['new_from_2025_08'].mean():.1f}%")

# v1's own reading of the same effect, on the rows the pipeline kept from Stanfood.
kept = load("in_default_scope AND NOT is_placeholder AND source = 'stanfood' AND meal IN ('Lunch', 'Dinner')")
kept["any_tag"] = any_published_tag(kept)
print("\nv1 diet_tag_coverage on kept Stanfood lunch + dinner rows, by academic year "
      "(rows, and % with any tag):")
coverage = kept.groupby(["ay", "diet_tag_coverage"]).agg(n=("dish_key", "size"),
                                                         any_tag_pct=("any_tag", lambda tagged: round(100 * tagged.mean(), 1)))
print(coverage.unstack("diet_tag_coverage").to_string())
