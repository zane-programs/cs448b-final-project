"""Hidden animal products: dishes whose names sound plant-based but whose ingredients are not.

A name "sounds plant-based" if it has none of the animal or dish-type words in NAME_ANIMAL (the
old script's own rule, kept). An ingredient term "hides" an animal product if the pipeline's
diet stage says the term contains one of the animal-source categories (meat kinds break
vegetarian; dairy, egg and honey break vegan). Also two side checks: what is inside "oyster
sauce" when its sub-list is given, and how many grain and vegetable sides hide a meat stock or
an animal product.

    uv run tools/experiments/ingredients/build_tables.py   # first
    uv run tools/experiments/ingredients/hidden_animal.py

Writes data/build/experiments/ingredients/chart_data/hidden_animal_products.csv, and
hidden_all_hits.csv, oyster_sauce_check.csv and sides_hidden_summary.csv in
data/build/experiments/ingredients/.

Ported from analysis/ingredients/hidden_animal.py (old table). Changes of method:
- What a term contains comes from v1 (data/build/diet_terms.csv: an Open Food Facts lookup, a
  model or a person, per term), not from the old script's 15 hand-written regexes. The old
  categories (fish sauce, worcestershire, gelatin, chicken base ...) become v1's 11 categories
  (poultry, fish, other_animal, ...); the matched term is kept in the output, so "chicken soup
  base" is still visible. v1 also separates "contains" from "may contain" (for example
  "marinara sauce" may contain fish); the old regexes had no such level. Both are reported.
- This widens what counts as hidden. The old meat regexes looked only for stocks, bases, fats and
  sauces ("beef stock", "chicken soup base", "lard"); v1 flags any term that contains meat,
  including the main protein of a dish whose name the name rule does not catch ("beef" in
  Carne Asada Tacos or Gyudon). The vegetarian counts are therefore larger and not comparable
  with the old ones; read the matched terms before quoting a count.
- v1's terms are the leaves of the string: a hit inside "worcestershire sauce (vinegar,
  anchovies)" is the term "anchovies". The old "inside" column (the top-level item a hit sat
  in) is gone, because v1's terms do not record it.
- The old p_vegetarian / p_vegan columns (a name model) have no v1 equivalent; the v1 labels
  final_vegetarian / final_vegan are shown instead, next to the published tags.
"""
import re

import pandas as pd

from experiments.ingredients.common import (CHART_DATA, OUT, drop_allergen_notes, load_terms, load_versions, show_all,
                                            sub_lists, term_categories)
from pipeline.common import annotations_dir

show_all()
versions = load_versions()
versions = versions[~versions.placeholder]
terms = load_terms()
terms = terms[terms.version_id.isin(versions.version_id)]

# The old script's rule for a name that sounds plant-based: none of these words. Kept as it was:
# the result is a count of names that pass it.
NAME_ANIMAL = re.compile(
    r"chicken|beef|pork|turkey|lamb|salmon|fish|cod\b|pollock|tilapia|shrimp|tuna|steak|brisket|carnitas|bulgogi|"
    r"meat|sausage|\bham\b|bacon|duck|crab|mahi|halibut|trout|catfish|barramundi|gyro|al pastor|birria|rockfish|"
    r"scallop|mussel|clam|calamari|squid|octopus|chorizo|prosciutto|pancetta|veal|goat|anchov|oyster|bone broth|pepperoni|"
    r"salami|egg|cheese|cheesy|parm|mozz|feta|paneer|queso|ricotta|cream|butter|yogurt|honey|milk|mac and|mac &|"
    r"alfredo|caesar|ranch|aioli|mayo|tzatziki|raita|katsu|pho\b|ramen|bolognese|carbonara|pastrami|kalua|pastor|"
    r"wing|tender|nugget|patty melt|burger|hot dog|sloppy|lasagna|quiche|frittata|omelet|scramble|custard|"
    r"flan|pudding|cake|cookie|brownie|muffin|pancake|waffle|french toast|biscuit|croissant|danish|scone|pie\b|"
    r"tikka|korma|masala(?! chai)|makhani|tandoori|shawarma|souvlaki|kebab|kabob|adobo|tinga|barbacoa|machaca|"
    r"jambalaya|gumbo|paella|chowder|bisque|poke|sushi|roe|caviar|lobster|prawn|seafood|surimi|eel|bao|bun\b|dumpling|"
    r"\bribs?\b|oxtail|au jus|demi|ropa vieja|chicharr|lumpia|wonton|matzo|sinigang|doro wat|cobb|chef's salad|"
    r"station|\bbar\b|plate|pizza|panini|sandwich|board|corn dog|sundae|torta|polpette|char siu|lomo|cerdo|wedding soup|"
    r"combination soup|nuoc cham",
    re.I)
PLANT_NAME = re.compile(r"vegan|plant|tofu|tempeh|seitan|impossible|beyond|vegetable|veggie|bean|lentil|chickpea|"
                        r"mushroom|cauliflower|eggplant|jackfruit|chick'?n|meatless|quinoa", re.I)

# Which diet each v1 category breaks: a meat kind breaks vegetarian, an animal product vegan.
categories = pd.read_csv(annotations_dir() / "diet" / "categories.csv")
BREAKS = {row.category: ("vegetarian" if row.kind == "meat" else "vegan") for row in categories.itertuples()}

# ---- every term that contains, or may contain, an animal-source category ---------------------------
classified = term_categories()
certain = classified[["term", "contains"]].explode("contains").dropna().rename(columns={"contains": "category"})
certain["certainty"] = "contains"
possible = classified[["term", "may_contain"]].explode("may_contain").dropna().rename(columns={"may_contain": "category"})
possible["certainty"] = "may contain"
term_hits = pd.concat([certain, possible])
term_hits["breaks"] = term_hits.category.map(BREAKS)

hits = terms.merge(term_hits, on="term")
hits = hits.merge(versions[["version_id", "dish_name", "first_date", "last_date", "n_scope_rows", "halls",
                            "is_vegetarian", "is_vegan", "final_vegetarian", "final_vegan"]], on="version_id")
hits["name_animal"] = hits.dish_name.str.contains(NAME_ANIMAL)
hits["name_plant_marker"] = hits.dish_name.str.contains(PLANT_NAME)
hits["sounds_plant"] = ~hits.name_animal
hits.to_csv(OUT / "hidden_all_hits.csv", index=False)

# ---- per dish: names that sound plant-based --------------------------------------------------------
plant_sounding = hits[hits.sounds_plant]
keys = ["category", "breaks", "certainty", "era", "dish_key"]
# Served rows are summed over distinct versions, so a version with two matching terms counts once.
served = (plant_sounding.drop_duplicates(keys + ["version_id"])
          .groupby(keys).n_scope_rows.sum().rename("scope_rows"))
per_dish = plant_sounding.groupby(keys).agg(
    dish=("dish_name", "first"), matched=("term", lambda names: "; ".join(sorted(set(names)))),
    first_date=("first_date", "min"), last_date=("last_date", "max"),
    halls=("halls", lambda lists: ";".join(sorted(set(";".join(lists).split(";"))))),
    tagged_vegetarian=("is_vegetarian", "max"), tagged_vegan=("is_vegan", "max"),
    final_vegetarian=("final_vegetarian", "first"), final_vegan=("final_vegan", "first")).join(served).reset_index()
per_dish = per_dish.sort_values(["breaks", "certainty", "category", "scope_rows"], ascending=[False, True, True, False])
per_dish.to_csv(CHART_DATA / "hidden_animal_products.csv", index=False)

print("## Plant-sounding names whose ingredients contain an animal-source category (distinct dishes)")
print(per_dish[per_dish.certainty == "contains"].groupby(["breaks", "category", "era"]).dish_key.nunique()
      .unstack().fillna(0).astype(int).to_string())
print("\n## The same, for terms that only may contain the category")
print(per_dish[per_dish.certainty == "may contain"].groupby(["breaks", "category", "era"]).dish_key.nunique()
      .unstack().fillna(0).astype(int).to_string())
for category in per_dish[per_dish.certainty == "contains"].category.unique():
    examples = per_dish[(per_dish.category == category) & (per_dish.certainty == "contains")]
    print(f"\n== {category} (contains)")
    print(examples.sort_values("scope_rows", ascending=False).head(12)[
        ["era", "dish", "matched", "scope_rows", "tagged_vegetarian", "tagged_vegan", "final_vegetarian",
         "final_vegan"]].to_string(index=False))

# ---- oyster sauce: when its sub-list is given, is there oyster in it? ---------------------------------
# This needs the bracket structure, which v1's leaf terms do not keep (common.sub_lists). As in
# the old script, items named "vegetarian/vegan/mushroom oyster sauce" are left out: the question
# is what a plain "oyster sauce" is made of. A one-part bracket counts too (min_parts=1), as in
# the old parser: "oyster sauce (contains oyster extracts)" answers the question. Allergen notes
# are removed first, as the old parser did: "oyster sauce ( shellfish , wheat )" is the
# collector's allergen note, not what the sauce is made of.
rows = []
for version in versions.itertuples():
    for head, parts in sub_lists(drop_allergen_notes(version.ingredients), min_parts=1):
        if re.search(r"\boyster sauce\b", head) and not re.search(r"vegetarian|vegan|mushroom", head):
            rows.append(dict(era=version.era, version_id=version.version_id, dish_key=version.dish_key, head=head,
                             n_parts=len(parts), has_oyster=any("oyster" in part for part in parts),
                             has_mushroom=any("mushroom" in part for part in parts)))
oyster = pd.DataFrame(rows, columns=["era", "version_id", "dish_key", "head", "n_parts", "has_oyster", "has_mushroom"])
oyster.to_csv(OUT / "oyster_sauce_check.csv", index=False)
print("\n## 'oyster sauce' items followed by a bracket (what it is made of)")
print(oyster.groupby("era").agg(dishes=("dish_key", "nunique"), with_oyster=("has_oyster", "sum"),
                                with_mushroom=("has_mushroom", "sum")).to_string())
print(oyster.drop_duplicates("dish_key").groupby(["has_oyster", "has_mushroom"]).size().to_string())

# ---- grain and vegetable sides (fall 2026, names without animal words) --------------------------------
sides = versions[(versions.era == "official26") & ~versions.dish_name.str.contains(NAME_ANIMAL)].copy()
sides["kind"] = None
sides.loc[sides.dish_name.str.contains(r"\brice\b|pilaf|quinoa|couscous|farro|grain|polenta|orzo|noodle", case=False),
          "kind"] = "grain side"
sides.loc[sides.kind.isna() & sides.dish_name.str.contains(
    r"broccoli|carrot|green bean|spinach|kale|cauliflower|zucchini|squash|brussel|asparagus|potato|vegetable|"
    r"bok choy|cabbage|greens|chard|corn\b|bean", case=False), "kind"] = "vegetable/bean side"
sides = sides[sides.kind.notna()]
certain_hits = hits[hits.certainty == "contains"]
categories_of_version = certain_hits.groupby("version_id").category.agg(set)
COLUMNS = ["poultry", "beef", "pork", "dairy", "honey", "egg"]
for category in COLUMNS:
    sides[category] = sides.version_id.map(lambda vid: category in categories_of_version.get(vid, set()))
sides["any_meat_category"] = sides.version_id.map(
    lambda vid: any(BREAKS[c] == "vegetarian" for c in categories_of_version.get(vid, set())))
sides["any_animal_category"] = sides.version_id.map(lambda vid: bool(categories_of_version.get(vid, set())))
per_side = sides.groupby(["kind", "dish_key"])[COLUMNS + ["any_meat_category", "any_animal_category"]].max()
summary = per_side.groupby("kind").agg(["sum", "mean"]).round(3)
print("\n## Sides (fall 2026, names without animal words): distinct dishes")
print(sides.groupby("kind").dish_key.nunique().to_string())
print(summary.T.to_string())
summary.T.to_csv(OUT / "sides_hidden_summary.csv")
