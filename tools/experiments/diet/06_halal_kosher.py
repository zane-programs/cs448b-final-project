"""Halal (and kosher) information in the official fall 2026 menus: the published tag versus the
"[HALAL]" and "non-halal" markers typed inside ingredient lists.

Per week: the share of rows that carry a halal tag value, the share tagged halal, and the shares
with each ingredient marker. Before and after the site stopped publishing the tag: meat entrees
with the tag, with the marker, with neither, by protein. Where both exist, do tag and marker agree?
Pork dishes tagged halal, and halal-tagged dishes marked non-halal. Halal-signalled meat entrees
per lunch and dinner in each era. Stanfood's halal tag over time.

    uv run tools/experiments/diet/06_halal_kosher.py

Writes data/build/experiments/diet/chart_data/halal_signal_by_week.csv.

Ported from analysis/diet/06_halal_kosher.py (old table). Changes of method:
- "meat" was inferred_vegetarian == 'no' with no fish word in the ingredients; it is now an
  offering whose det_contains (animal-source categories from its ingredient lists and allergen
  codes) includes a land meat: beef, pork, other_red_meat, meat_unspecified or poultry.
- "pork" in a halal-tagged dish is the category pork in det_contains, not a text search.
- a "not halal" marker in the dish name is v1's name_marker = 'not_halal'.
- the tag era is read from the data (days on which some official row carries a halal value; the
  pipeline blanks the tag on days it was not published) instead of a fixed date.
- the kosher part is not reproduced: v1 dropped is_kosher (it was empty or a duplicate), so the
  old count of kosher-tagged rows cannot be made on these tables.
"""
import pandas as pd

from experiments.diet.common import OFFICIAL_2026, add_roles, is_true, menu, out_dir

pd.set_option("display.width", 250)
pd.set_option("display.max_colwidth", 120)

LAND_MEAT = {"beef", "pork", "other_red_meat", "meat_unspecified", "poultry"}


def contains_category(category_lists: pd.Series, categories: set) -> pd.Series:
    """True where a row's det_contains list shares a category with `categories`."""
    return category_lists.map(lambda listed: listed is not None and not isinstance(listed, float) and bool(categories & set(listed)))


rows = add_roles(menu(f"NOT is_placeholder AND {OFFICIAL_2026}"))
rows["date"] = rows["dt"].dt.strftime("%Y-%m-%d")
ingredients = rows["ingredients"].fillna("").str.lower()
rows["ing_halal"] = ingredients.str.contains(r"\[\s*halal\s*\]|\(\s*halal\s*\)|\bhalal (?:chicken|beef|lamb)")
rows["ing_nonhalal"] = ingredients.str.contains(r"non-?\s*halal|not halal|\*not halal\*") | rows["name_marker"].fillna("").eq("not_halal")
rows["meat"] = contains_category(rows["det_contains"], LAND_MEAT)
rows["pork"] = contains_category(rows["det_contains"], {"pork"})
rows["tag_era"] = rows.groupby("date")["is_halal"].transform(lambda tags: tags.notna().any()).astype(bool)
rows["week"] = rows["dt"].dt.to_period("W-SUN").dt.start_time.dt.strftime("%Y-%m-%d")

weekly = rows.groupby("week").agg(
    rows=("dish_name", "size"),
    halal_tag_emitted=("is_halal", lambda tags: tags.notna().mean()),
    halal_tag_true=("is_halal", lambda tags: tags.dropna().eq(True).mean()),  # share of the rows that carry a value
    ing_halal=("ing_halal", "mean"), ing_nonhalal=("ing_nonhalal", "mean"),
    src=("source", lambda sources: "/".join(sorted(set(sources))))).round(3)
print(weekly.to_string())
weekly.to_csv(out_dir("diet", "chart_data") / "halal_signal_by_week.csv")

tag_era, marker_era = rows[rows["tag_era"]], rows[~rows["tag_era"]]
print("\ntag era:", tag_era["date"].min(), "to", tag_era["date"].max(), "| after it:", marker_era["date"].min(), "to", marker_era["date"].max())
for name, era in [("tag era", tag_era), ("after the tag", marker_era)]:
    meat_entrees = era[era["meat"] & (era["role"] == "entree")]
    neither = (~meat_entrees["ing_halal"] & ~meat_entrees["ing_nonhalal"]).mean()
    print(f"\n{name}: meat entree rows {len(meat_entrees)}; halal tag True {is_true(meat_entrees['is_halal']).mean():.3f}; "
          f"[HALAL] in ingredients {meat_entrees['ing_halal'].mean():.3f}; non-halal marker {meat_entrees['ing_nonhalal'].mean():.3f}; "
          f"neither marker {neither:.3f}")
    meat_ingredients = meat_entrees["ingredients"].fillna("").str.lower()
    proteins = ["chicken", "beef", "pork", "lamb", "turkey"]
    print("   halal-tag rate by protein:",
          {p: round(is_true(meat_entrees[meat_ingredients.str.contains(p)]["is_halal"]).mean(), 2) for p in proteins})
    print("   [HALAL] marker rate by protein:",
          {p: round(meat_entrees[meat_ingredients.str.contains(p)]["ing_halal"].mean(), 2) for p in proteins})

# Where the tag and an ingredient marker both exist, do they agree?
marked = tag_era[tag_era["ing_halal"] | tag_era["ing_nonhalal"]]
print("\ntag-era rows with an ingredient halal marker:", len(marked))
print(pd.crosstab(marked["ing_halal"], marked["is_halal"].astype(str)))
print("pork dishes tagged halal (tag era):")
print(tag_era[is_true(tag_era["is_halal"]) & tag_era["pork"]][["date", "hall", "dish_name", "ingredients"]].drop_duplicates("dish_name").to_string())
print("non-halal marker but halal tag:")
print(tag_era[is_true(tag_era["is_halal"]) & tag_era["ing_nonhalal"]][["date", "hall", "dish_name", "ingredients"]].drop_duplicates("dish_name").to_string())

print("\nmarker text variants:", ingredients.str.extract(r"(\[\s*halal\s*\]|non-?\s*halal|not halal)")[0].value_counts().to_dict())
print("first date with [HALAL] marker:", rows[rows["ing_halal"]]["date"].min(),
      " by source:", rows[rows["ing_halal"]].groupby("source")["date"].min().to_dict())
print("\nkosher: not reproduced (is_kosher is not a v1 column)")

# Halal-signalled meat entrees per lunch and dinner: the tag in its era, the marker after it.
lunch_dinner = rows[(rows["role"] == "entree") & rows["meal"].isin(["Lunch", "Dinner"]) & rows["in_default_scope"]]
lunch_dinner = lunch_dinner.assign(hm_tag=lunch_dinner["meat"] & is_true(lunch_dinner["is_halal"]),
                                   hm_ing=lunch_dinner["meat"] & lunch_dinner["ing_halal"])
per_service = lunch_dinner.groupby(["date", "hall", "meal", "tag_era"]).agg(
    meat=("meat", "sum"), hm_tag=("hm_tag", "sum"), hm_ing=("hm_ing", "sum")).reset_index()
per_service["era"] = per_service["tag_era"].map({True: "tag era", False: "marker era"})
print("\nhalal MEAT entrees per L/D service:")
print(per_service.groupby("era")[["meat", "hm_tag", "hm_ing"]].mean().round(2).to_string())
print("share of L/D services with 0 halal-marked meat entree (marker era):",
      round((per_service[per_service["era"] == "marker era"]["hm_ing"] == 0).mean(), 3),
      "| tag era with 0 halal-tagged meat entree:", round((per_service[per_service["era"] == "tag era"]["hm_tag"] == 0).mean(), 3))

stanfood = menu("NOT is_placeholder AND source = 'stanfood'", columns="date, hall, meal, position, dish_key, is_halal")
by_month = stanfood.groupby(stanfood["dt"].dt.strftime("%Y-%m"))["is_halal"].apply(lambda tags: round(is_true(tags).mean(), 3))
print("\nStanfood halal tag True share by year-month (every third month):", by_month.iloc[::3].to_dict())
