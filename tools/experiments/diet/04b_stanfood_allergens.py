"""How complete are Stanfood's allergen codes and diet tags?

For each Stanfood row whose dish name also appears in the official fall 2026 data: does Stanfood
list the allergens the official site declares for that dish (its most common allergen list), and
does it tag vegan the dishes the official site tags vegan? For all Stanfood rows, AY 2025-26
(2025-08-15 to 2026-09-14) and the fall 2026 overlap. Then the share of Stanfood rows with no vegan
tag, no gluten-free tag and no allergen, overall and by year.

    uv run tools/experiments/diet/04b_stanfood_allergens.py

Prints only.

Ported from analysis/diet/04b_stanfood_allergens.py (old table). Rows: the `menu` view, placeholders
left out, in or out of the default scope, as before. Like the old unified table, `menu` keeps a
Stanfood row only where no official source lists the service, so the fall 2026 "overlap" has
few Stanfood rows. Stanfood never states a tag is false: a missing tag is how it says nothing,
which is what "NA" counts below. The v1 column diet_tag_coverage says how to read that missing
tag (positive_only: very likely false; none: unknown); one line is added that splits by it.
Allergen codes are compared as whole codes; the old text search counted SHELLFISH as FISH.
"""
import pandas as pd

from experiments.diet.common import OFFICIAL_2026, TOP9, codes_text, contains_code, is_false, is_true, menu

pd.set_option("display.width", 250)

official = menu(f"NOT is_placeholder AND {OFFICIAL_2026}")
official["allergen_text"] = codes_text(official["allergens"]).fillna("")

# Per official dish: its most common allergen list (as text) and whether it is mostly tagged vegan.
per_dish = official.groupby("dish_key").agg(
    off_alg=("allergen_text", lambda lists: lists.mode().iat[0]),
    off_vegan=("is_vegan", lambda tags: is_true(tags).mean() > 0.5),
    n_off=("date", "size"))
stanfood_all = menu("NOT is_placeholder AND source = 'stanfood'")
stanfood_all["date"] = stanfood_all["dt"].dt.strftime("%Y-%m-%d")
stanfood = stanfood_all.merge(per_dish, left_on="dish_key", right_index=True)
print("stanfood rows matched to an official-2026 dish name:", len(stanfood), "of", len(stanfood_all))

periods = [("all stanfood", stanfood),
           ("AY25-26", stanfood[stanfood["date"].between("2025-08-15", "2026-09-14")]),
           ("overlap 2026-09-15..11-01", stanfood[stanfood["date"] >= "2026-09-15"])]
for period, subset in periods:
    per_code = []
    for code in TOP9:
        # Compare whole codes: the old text search also counted SHELLFISH as FISH.
        official_has = subset["off_alg"].str.split(";").map(lambda codes: code in codes)
        stanfood_has = contains_code(subset["allergens"], code)
        per_code.append((code, int(official_has.sum()), round((official_has & ~stanfood_has).sum() / max(official_has.sum(), 1), 3)))
    official_any = subset["off_alg"] != ""
    stanfood_none = codes_text(subset["allergens"]).fillna("") == ""
    print(period, "n", len(subset), "| official dish has >=1 allergen but Stanfood row lists none:",
          round((official_any & stanfood_none).sum() / max(official_any.sum(), 1), 3),
          "| per allergen (n official-positive rows, share missing in Stanfood):", per_code)
    vegan_dishes = subset[subset["off_vegan"]]
    print("   vegan tag: official-vegan dishes whose Stanfood row has is_vegan NA:", round(vegan_dishes["is_vegan"].isna().mean(), 3),
          "; True:", round(is_true(vegan_dishes["is_vegan"]).mean(), 3), "; False:", round(is_false(vegan_dishes["is_vegan"]).mean(), 3))
    print("   same, by diet_tag_coverage (rows, share with is_vegan NA):",
          {coverage: (len(tags), round(tags.isna().mean(), 3)) for coverage, tags in vegan_dishes.groupby("diet_tag_coverage")["is_vegan"]})

print("stanfood: is_vegan NA share", round(stanfood_all["is_vegan"].isna().mean(), 3),
      "| is_gluten_free NA", round(stanfood_all["is_gluten_free"].isna().mean(), 3),
      "| allergens empty share", round((codes_text(stanfood_all["allergens"]).fillna("") == "").mean(), 3))
print("by year NA vegan tag:", stanfood_all.groupby(stanfood_all["dt"].dt.year)["is_vegan"].apply(lambda tags: round(tags.isna().mean(), 3)).to_dict())
