"""Where is the published "ingredients" field not a recipe for the dish served?

Six checks on every row that has an ingredient list:
1. One ingredient string used for three or more different dish names.
2. Ingredient text that is a rule, an instruction or a placeholder ("** No Alliums ...",
   "chef's choice ...", "Please refer to ...").
3. Template and standing items (Craveable Grains, Soup of the Day, Grilled Chicken, ...): how many
   different texts they carry, and their most common published tags.
4. A protein family in the NAME (common.families) that the ingredient text does not mention.
5. Recipe codes that carry four or more different dish names.
6. Dishes listed at least 10 times: the share whose ingredient text never changes.
Allergen notes such as "(milk)" are removed before strings are compared.

    uv run tools/experiments/followup/hardcoded.py

Writes data/build/experiments/followup/chart_data/shared_ingredient_strings.csv,
rule_text_ingredients.csv, template_items_ingredients.csv and name_vs_ingredient_mismatch.csv.

Ported from analysis/followup/hardcoded.py (old table). Changes of method:
- rows are every row of the v1 `menu` view with an ingredient list, as the old script read every
  row of its table; v1 has no forecast menus, so those are gone.
- the eras are those of experiments.ingredients.common.ERA_OF_SOURCE (the 2025 scrapes are
  flammingfrost, kevintran and deanbarrow; the old list also had maleeka_sql, not a v1 source).
- the tags of check 3 are the four published tags (common.tag_text) instead of the old
  `diet_flags` text, which v1 dropped; `recipe_id` is `recipe_code`.
"""
import re

import pandas as pd

from experiments.followup.common import CHART_DATA, families, menu, tag_text
from experiments.ingredients.common import ERA_OF_SOURCE

pd.set_option("display.width", 250)
pd.set_option("display.max_colwidth", 140)
pd.set_option("display.max_rows", 200)

ERA_LABEL = {"entree": "2022-24 entree.today (Arrillaga)", "scrape2025": "2025 official scrapes",
             "official26": "2026 official (all halls)"}

rows = menu("ingredients IS NOT NULL AND trim(ingredients) <> ''")
rows["date"] = rows["dt"].dt.strftime("%Y-%m-%d")
rows["era"] = rows["source"].map(ERA_OF_SOURCE).map(ERA_LABEL)


def normalize(text: str) -> str:
    """Lower case, allergen notes like "(milk)" removed, spaces collapsed, edge punctuation trimmed."""
    text = re.sub(r"\(\s*(milk|egg|wheat|soy|fish|shellfish|sesame|peanuts?|tree ?nuts?|coconut)\s*\)", "", text.lower())
    return re.sub(r"\s+", " ", text).strip(" .,")


rows["ing_norm"] = rows["ingredients"].map(normalize)
print("rows with ingredients:", len(rows), rows["era"].value_counts().to_dict())

# 1. One ingredient string, many different dishes.
by_string = rows.groupby("ing_norm").agg(
    n_dishes=("dish_key", "nunique"), n_rows=("dish_key", "size"),
    dishes=("dish_key", lambda keys: list(keys.value_counts().index[:6])),
    eras=("era", lambda eras: sorted(set(eras))))
shared = by_string[by_string["n_dishes"] >= 3].sort_values("n_dishes", ascending=False)
print("\n1) ingredient strings used by >=3 different dish names:", len(shared), "strings covering", int(shared["n_rows"].sum()), "rows")
print(shared.head(30).to_string())
shared.reset_index().head(200).to_csv(CHART_DATA / "shared_ingredient_strings.csv", index=False)

# 2. A rule, an instruction or a placeholder instead of ingredients.
RULE = (r"\*\*|\bno (?:alliums|root|mushroom|onion|garlic)\b|this includes|\bvaries\b|\bvary\b|\bask\b|"
        r"\bchef'?s? (?:choice|selection)\b|\bselection of\b|\bassorted\b|\bmay include\b|\brotating\b|"
        r"\bseasonal\b.*\b(?:selection|vegetables)\b$|\bsee (?:station|sign|menu)\b|\bplease\b|\bdaily\b")
rule_rows = rows[rows["ing_norm"].str.contains(RULE, regex=True)]
rule_dishes = rule_rows.groupby("dish_key").agg(
    rows=("date", "size"), halls=("hall", "nunique"), first=("date", "min"), last=("date", "max"),
    text=("ingredients", lambda texts: texts.iloc[0][:160]))
print("\n2) ingredient text that is a rule/instruction/placeholder:", len(rule_dishes), "dishes,", int(rule_dishes["rows"].sum()), "rows")
print(rule_dishes.sort_values("rows", ascending=False).head(25).to_string())
rule_dishes.reset_index().to_csv(CHART_DATA / "rule_text_ingredients.csv", index=False)

# 3. Template items: does their text ever change (the food behind them does), and how are they tagged?
TEMPLATES = ["craveable grains", "flavor forward legumes", "grilled vegan/vegetarian", "grilled vegan option", "soup of the day",
             "composed salad", "seasonal vegetable board", "seasonal steamed vegetables", "roasted vegetable board", "chef's choice",
             "grilled chicken", "burger bar", "pasta marinara", "penne pasta (gluten-free)"]
template_rows = []
for key in TEMPLATES:
    listed = rows[rows["dish_key"] == key]
    if listed.empty:
        continue
    tags = tag_text(listed).value_counts(normalize=True)
    template_rows.append(dict(
        dish=key, rows=len(listed), distinct_ingredient_texts=listed["ing_norm"].nunique(),
        most_common_share=round(listed["ing_norm"].value_counts(normalize=True).iloc[0], 3),
        top_label=tags.index[0], top_label_share=round(tags.iloc[0], 3),
        example=listed["ingredients"].value_counts().index[0][:120]))
templates = pd.DataFrame(template_rows)
print("\n3) template / standing items")
print(templates.to_string(index=False))
templates.to_csv(CHART_DATA / "template_items_ingredients.csv", index=False)

# 4. The name says a protein that the ingredient list does not contain (copied or generic recipe cards).
official = rows[rows["source_tier"].isin([1, 2])].copy()  # every source with ingredient lists
family_of_key = {key: families(key) for key in official["dish_key"].unique()}
official["fams"] = official["dish_key"].map(family_of_key)
INGREDIENT_WORDS = {
    "chicken": r"chicken|\bhen\b",
    "beef": r"beef|steak|brisket|tri tip|chuck|sirloin|veal|oxtail",
    "pork": r"pork|ham\b|bacon|chorizo|sausage|pepperoni|carnitas|prosciutto|salami",
    "turkey": r"turkey",
    "seafood": r"fish|salmon|cod|tilapia|basa|pollock|catfish|swai|shrimp|tuna|clam|crab|mussel|scallop|squid|calamari|"
               r"anchov|lobster|trout|halibut|mahi",
}
mismatches = []
for family, words in INGREDIENT_WORDS.items():
    named = official[official["fams"].map(lambda found, family=family: family in found)]
    missing = named[~named["ing_norm"].str.contains(words, regex=True)]
    for key, dish_rows in missing.groupby("dish_key"):
        mismatches.append(dict(family=family, dish=key, rows=len(dish_rows), of_rows=int((named["dish_key"] == key).sum()),
                               example_ingredients=dish_rows["ingredients"].iloc[0][:150]))
mismatches = pd.DataFrame(mismatches).sort_values("rows", ascending=False)
print("\n4) protein in the NAME but not in the ingredient list:", mismatches["dish"].nunique(), "dishes,", int(mismatches["rows"].sum()), "rows")
print(mismatches.head(30).to_string(index=False))
mismatches.to_csv(CHART_DATA / "name_vs_ingredient_mismatch.csv", index=False)

# 5. A recipe code reused for unrelated names (placeholder codes).
codes = rows[rows["recipe_code"].notna()].groupby("recipe_code").agg(
    n_names=("dish_key", "nunique"), names=("dish_key", lambda keys: list(keys.value_counts().index[:5])), rows=("date", "size"))
print("\n5) recipe codes carrying >=4 different dish names")
print(codes[codes["n_names"] >= 4].sort_values("n_names", ascending=False).head(15).to_string())

# 6. Frozen cards: dishes listed at least 10 times whose ingredient text never changes.
per_dish = rows.groupby(["era", "dish_key"]).agg(
    rows=("date", "size"), texts=("ing_norm", "nunique"),
    span=("dt", lambda dates: (dates.max() - dates.min()).days))
frequent = per_dish[per_dish["rows"] >= 10]
print("\n6) dishes served >=10 times: share with ONE unchanging ingredient text")
print(frequent.groupby(level="era").apply(lambda era: pd.Series({
    "dishes": len(era), "one_text": round((era["texts"] == 1).mean(), 3), "median_span_days": era["span"].median()})).to_string())
