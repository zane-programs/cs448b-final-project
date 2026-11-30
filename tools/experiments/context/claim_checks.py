"""Do R&DE's published claims hold on the official fall 2026 menus?

Five quick checks on the official site's rows (neilmin, collector) in the term 2026 Fall, in the
default scope:
1. The vegan and vegetarian shares (claims: "over 50% vegan and 80% vegetarian" until 2026-05,
   "over 80% vegan and 85% vegetarian" from 2026-09), by published tag and by the pipeline's
   label without tags, over dish rows and over dish names.
2. Branner, "entirely free of the nine most common allergens": the share of its rows that list
   any allergen code, and which.
3. "We do not cook with alcohol in any of our recipes": rows whose ingredients name an
   alcoholic drink (wine vinegar, root beer and the like left out).
4. "All chicken served in the dining halls is certified halal": the share of chicken-named rows
   tagged halal. The site stopped publishing the tag on 2026-10-20, so the share is low by design.
5. "Any dish with pork will say so in its title or ingredient list": rows with a pork word in
   the ingredients whose name has none.

    uv run tools/experiments/context/claim_checks.py

Writes data/build/experiments/context/claim_checks.csv.

Ported from analysis/context/scripts/claim_checks.py (old table). Changes of method:
- rows are OFFICIAL_2026 (experiments.diet.common) in shared.DEFAULT_SCOPE instead of
  service_validity == 'ok', so weekend breakfasts are in; v1 has no forecast menus, and its
  menus run to the last day captured on the day.
- the tags go through shared.is_true (a missing tag counts as not tagged, as the old fillna(False)).
- "vegan share (inferred consistent_yes)" used the old rule classifier; it is now the pipeline's
  final_vegan where that label does not rest on a published tag
  (experiments.diet.common.label_without_tags), counted as a share of all rows.
- allergens are v1 lists: "lists any allergen" is a non-empty list.
"""
import pandas as pd

from experiments.diet.common import OFFICIAL_2026, label_without_tags
from experiments.shared import DEFAULT_SCOPE, is_true, menu, out_dir

rows = menu(f"{DEFAULT_SCOPE} AND {OFFICIAL_2026}")
rows["date"] = rows["dt"].dt.strftime("%Y-%m-%d")
print("official rows", len(rows), "dates", rows["date"].min(), rows["date"].max())
results = []

# 1. Vegan and vegetarian shares.
rows["vegan_without_tags"] = label_without_tags(rows, "vegan").eq(1.0)
for basis, group in [("dish-service rows", rows), ("unique dish names", rows.drop_duplicates("dish_key"))]:
    results.append(dict(check="vegan share (official label)", basis=basis, n=len(group), value=round(is_true(group["is_vegan"]).mean(), 3)))
    results.append(dict(check="vegetarian share (official label)", basis=basis, n=len(group),
                        value=round(is_true(group["is_vegetarian"]).mean(), 3)))
    results.append(dict(check="vegan share (pipeline label without tags = yes)", basis=basis, n=len(group),
                        value=round(group["vegan_without_tags"].mean(), 3)))

# 2. Branner: rows that list any allergen code.
branner = rows[rows["hall"] == "Branner"]
lists_any = branner["allergens"].map(lambda codes: codes is not None and not isinstance(codes, float) and len(codes) > 0)
results.append(dict(check="Branner rows listing any allergen", basis="dish-service rows", n=len(branner), value=round(lists_any.mean(), 3)))
print("\nBranner allergens listed (top):")
print(branner[lists_any]["allergens"].explode().value_counts().head(10).to_string())
print(branner[lists_any]["dish_name"].value_counts().head(12).to_string())

# 3. Alcohol in the ingredients. (Groups are non-capturing so that str.contains does not warn.)
ALCOHOL = (r"\b(?:wine|beer|ale|lager|sake|mirin|rum|bourbon|whiskey|whisky|vodka|brandy|sherry|marsala|tequila|liqueur|"
           r"cooking wine|shaoxing)\b")
ingredients = rows["ingredients"].fillna("")
has_alcohol = (ingredients.str.contains(ALCOHOL, case=False, regex=True)
               & ~ingredients.str.contains(r"wine vinegar|vinegar.{0,15}wine|non.?alcoholic|ginger ale|root beer|rum extract",
                                           case=False, regex=True))
results.append(dict(check="rows whose ingredients mention an alcoholic beverage (excl. vinegar)", basis="dish-service rows",
                    n=len(rows), value=int(has_alcohol.sum())))
print("\nAlcohol-ingredient dishes:")
alcohol_rows = rows[has_alcohol].assign(hit=ingredients[has_alcohol].str.extract("(?i)(" + ALCOHOL + ")")[0].str.lower())
print(alcohol_rows.groupby(["dish_name", "hit"]).size().sort_values(ascending=False).head(15).to_string())

# 4. Chicken-named dishes (not plant stand-ins) tagged halal.
chicken = rows[rows["dish_name"].str.contains(r"\bchicken\b", case=False, regex=True)
               & ~rows["dish_name"].str.contains(r"chick'?n|plant|vegan|meatless|beyond|impossible", case=False, regex=True)]
results.append(dict(check="chicken-named dishes labelled halal", basis="dish-service rows", n=len(chicken),
                    value=round(is_true(chicken["is_halal"]).mean(), 3)))

# 5. A pork word in the ingredients but not in the name.
PORK = r"\b(?:pork|bacon|ham|prosciutto|pancetta|chorizo|pepperoni|salami|lard|carnitas|sausage)\b"
pork = rows[ingredients.str.contains(PORK, case=False, regex=True)]
results.append(dict(check="rows with pork-ish ingredient whose title lacks a pork word", basis="dish-service rows", n=len(pork),
                    value=int((~pork["dish_name"].str.contains(PORK, case=False, regex=True)).sum())))

results = pd.DataFrame(results)
print("\n", results.to_string(index=False))
results.to_csv(out_dir("context") / "claim_checks.csv", index=False)
