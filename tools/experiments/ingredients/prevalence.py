"""What is in everything? How common each ingredient and ingredient family is, and how long lists are.

Unit: a distinct dish (dish_key) within an era. A dish "contains" X if any of its non-placeholder
recipe versions lists X among its leaf terms. Also a serving-weighted share: the share of
in-scope menu rows (date x hall x meal x dish) whose recipe version contains X. Then list length
by dish type and, for fall 2026, by hall and meal.

    uv run tools/experiments/ingredients/build_tables.py   # first
    uv run tools/experiments/ingredients/prevalence.py

Writes data/build/experiments/ingredients/chart_data/ingredient_prevalence.csv and
family_prevalence.csv, and list_length_by_type.csv and list_length_by_hall.csv beside them in
data/build/experiments/ingredients/.

Ported from analysis/ingredients/prevalence.py (old table). Changes of method:
- An ingredient is a v1 leaf term, folded (common.fold); the old script counted every node of its
  own parse tree, heads of sub-lists included. So a "soup base (salt, sugar, ...)" whose
  sub-list is given counts here as its parts, not as "soup base". That lowers the families that
  are usually a head ("soup base", "chicken base").
- The column n_dishes_top_level is gone: v1's terms do not record depth.
- List length is n_terms (v1 leaf terms) and n_top (top-level items); the old n_all counted
  heads as well, so the old and new lengths are not on the same scale.
- The family and dish-type definitions are the old script's own (common.py), unchanged.
"""
import pandas as pd

from experiments.shared import DEFAULT_SCOPE
from experiments.ingredients.common import (CHART_DATA, OFFICIAL_2026, OUT, dish_type, family_table, load_terms,
                                            load_versions, menu, show_all)

show_all()
versions = load_versions()
versions = versions[~versions.placeholder & (versions.n_terms > 0)].copy()
terms = load_terms()
terms = terms[terms.version_id.isin(versions.version_id)]
ERAS = ["entree", "official26"]  # as in the old script: the two long periods; scrape2025 is a few weeks

# How many in-scope menu rows each version stands for: the weight of a "serving".
servings = versions.set_index("version_id").n_scope_rows

# ---- ingredient prevalence (distinct dishes, and servings) ----------------------------------------
tables = []
for era in ERAS:
    era_versions = versions[versions.era == era]
    n_dishes = era_versions.dish_key.nunique()
    n_servings = era_versions.n_scope_rows.sum()
    era_terms = terms[terms.era == era]
    dishes = era_terms.drop_duplicates(["dish_key", "folded"]).groupby("folded").dish_key.nunique()
    served = (era_terms.drop_duplicates(["version_id", "folded"])
              .assign(weight=lambda frame: frame.version_id.map(servings))
              .groupby("folded").weight.sum())
    table = pd.DataFrame({"n_dishes": dishes, "serving_rows": served}).fillna(0)
    table["share_dishes"] = table.n_dishes / n_dishes
    table["share_servings"] = table.serving_rows / n_servings
    table["era"] = era
    table["denom_dishes"] = n_dishes
    table["denom_serving_rows"] = n_servings
    tables.append(table.rename_axis("ingredient").reset_index())
ingredient_prevalence = pd.concat(tables)
ingredient_prevalence = (ingredient_prevalence[ingredient_prevalence.n_dishes >= 3]
                         .sort_values(["era", "n_dishes"], ascending=[True, False]))
ingredient_prevalence.to_csv(CHART_DATA / "ingredient_prevalence.csv", index=False, float_format="%.4f")
print("## Most common ingredients (share of distinct dishes)")
for era in ERAS:
    top = ingredient_prevalence[ingredient_prevalence.era == era].head(15)
    print(f"\n{era} ({int(top.denom_dishes.iloc[0])} dishes)")
    print(top[["ingredient", "n_dishes", "share_dishes", "share_servings"]].round(3).to_string(index=False))

# ---- family prevalence ---------------------------------------------------------------------------
term_families = terms.merge(family_table(terms.folded), on="folded")
tables = []
for era in ERAS:
    era_versions = versions[versions.era == era]
    n_dishes, n_servings = era_versions.dish_key.nunique(), era_versions.n_scope_rows.sum()
    era_terms = term_families[term_families.era == era]
    dishes = era_terms.groupby(["family", "group"]).dish_key.nunique()
    served = (era_terms.drop_duplicates(["version_id", "family"])
              .assign(weight=lambda frame: frame.version_id.map(servings))
              .groupby(["family", "group"]).weight.sum())
    examples = (era_terms.merge(era_versions[["version_id", "dish_name"]], on="version_id")
                .groupby("family").dish_name.agg(lambda names: " | ".join(names.value_counts().index[:4])))
    matched = era_terms.groupby("family").folded.agg(lambda names: " | ".join(names.value_counts().index[:4]))
    table = pd.DataFrame({"n_dishes": dishes, "serving_rows": served}).reset_index()
    table["share_dishes"] = table.n_dishes / n_dishes
    table["share_servings"] = table.serving_rows / n_servings
    table["era"], table["denom_dishes"], table["denom_serving_rows"] = era, n_dishes, n_servings
    table["example_dishes"] = table.family.map(examples)
    table["matched_ingredient_names"] = table.family.map(matched)
    tables.append(table)
family_prevalence = pd.concat(tables).sort_values(["group", "family", "era"])
family_prevalence.to_csv(CHART_DATA / "family_prevalence.csv", index=False, float_format="%.4f")
print("\n## Families: share of distinct dishes")
print(family_prevalence.pivot_table(index=["group", "family"], columns="era", values="share_dishes").round(3).to_string())
print("\n## Families: number of distinct dishes")
print(family_prevalence.pivot_table(index=["group", "family"], columns="era", values="n_dishes").to_string())

# ---- list length by dish type --------------------------------------------------------------------
versions["dish_type"] = versions.dish_name.map(dish_type)
by_type = versions.groupby(["era", "dish_type"]).agg(
    dishes=("dish_key", "nunique"), versions=("version_id", "size"),
    median_terms=("n_terms", "median"), mean_terms=("n_terms", "mean"),
    median_top=("n_top", "median"), share_with_sub_list=("has_sub_list", "mean")).round(2)
print("\n## List length by dish type (n_terms = v1 leaf terms; n_top = top-level items)")
print(by_type.to_string())
by_type.to_csv(OUT / "list_length_by_type.csv")

# ---- list length by hall and meal, fall 2026 (weighted by menu rows) --------------------------------
sources = ", ".join(f"'{source}'" for source in OFFICIAL_2026)
rows = menu(f"{DEFAULT_SCOPE} AND ingredients IS NOT NULL AND source IN ({sources})",
            "date, hall, meal, dish_key, coalesce(recipe_code, '') AS recipe_code, ingredients")
official = versions[versions.era == "official26"][["dish_key", "recipe_code", "ingredients", "n_terms", "n_top",
                                                   "has_sub_list", "dish_type"]]
rows = rows.merge(official, on=["dish_key", "recipe_code", "ingredients"], how="inner")
print(f"\nfall 2026 in-scope rows with a non-placeholder version: {len(rows)}")
by_hall = rows.groupby("hall").agg(
    rows=("dish_key", "size"), distinct_dishes=("dish_key", "nunique"),
    mean_terms=("n_terms", "mean"), median_terms=("n_terms", "median"), mean_top=("n_top", "mean"),
    share_with_sub_list=("has_sub_list", "mean"),
    share_15plus=("n_terms", lambda lengths: (lengths >= 15).mean())).round(3)
print(by_hall.sort_values("mean_terms").to_string())
by_hall.to_csv(OUT / "list_length_by_hall.csv")
print(rows.groupby("meal").n_terms.agg(["size", "mean", "median"]).round(2).to_string())

# ---- the longest lists, and dishes whose list is a single term -------------------------------------
for era, how_many in [("official26", 15), ("entree", 10)]:
    longest = versions[versions.era == era].sort_values("n_terms", ascending=False).drop_duplicates("dish_key")
    print(f"\n## Longest lists, {era}")
    print(longest.head(how_many)[["dish_name", "n_terms", "n_top", "halls"]].to_string(index=False))
for era in ERAS:
    latest = versions[versions.era == era].sort_values("last_date").drop_duplicates("dish_key", keep="last")
    print(f"{era}: dishes whose latest list is one term: {(latest.n_terms == 1).sum()} of {len(latest)}; "
          f"median terms {latest.n_terms.median()}")
