"""What can a Jain diner find on the menu? The two template lines (Craveable Grains, Flavor Forward
Legumes), whose ingredient text is the Jain rule itself, against dishes whose own ingredient
list is Jain-compliant (no meat, fish, egg or honey; no alliums; no root vegetables; no mushrooms).

1. Does the word "Jain" appear in any dish name or ingredient list?
2. When did the template lines start at each hall, and on what share of each hall and meal's
   services are they listed since 2026-02-16?
3. Official fall 2026 rows with ingredients (Thanksgiving week left out): the share that is
   compliant by its ingredient words, why the rest is not, and per hall the Jain-compliant dishes
   (not a sauce, bread, side or dessert) per lunch and dinner. Gerhard Casper's most-listed items.
4. Stricter: only dishes whose card is a fully listed recipe (no "marinara sauce", "seasoning",
   "stock" or chef's-choice text left unexpanded).
The word lists (ALLIUM, ROOT, FUNGI, ANIMAL, CAT, UNVERIFIABLE) are this experiment's own.

    uv run tools/experiments/followup/jain.py

Writes data/build/experiments/followup/chart_data/jain_by_hall_fall2026.csv.

Ported from analysis/followup/jain.py (old table). Changes of method:
- rows are in_default_scope (the old filter: service_validity ok, unknown hours or weekend
  breakfast, not a forecast); placeholders are kept, as before.
- "official fall 2026" is experiments.diet.common.OFFICIAL_2026 (a tier-1 source in the term
  2026 Fall), the same rows as the old neilmin and own_collector from 2026-09-15.
- the old search for "Jain" also read the `description` column, which v1 dropped as empty.
"""
import numpy as np
import pandas as pd

from experiments.diet.common import BREAK, OFFICIAL_2026
from experiments.followup.common import CHART_DATA, menu

pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 200)
pd.set_option("display.max_colwidth", 120)

TEMPLATES = {"craveable grains", "flavor forward legumes"}

rows = menu("in_default_scope")
rows["date"] = rows["dt"].dt.strftime("%Y-%m-%d")
rows["svc"] = rows["date"] + "|" + rows["hall"] + "|" + rows["meal"]

# 1. Any explicit mention of Jain?
for column in ["dish_name", "ingredients"]:
    mentions = rows[rows[column].fillna("").str.contains(r"\bjain", case=False, regex=True)]
    print(f"'Jain' in {column}: {len(mentions)} rows", mentions["dish_name"].unique()[:10])

# 2. Rollout of the template lines, and how often they are listed.
templates = rows[rows["dish_key"].isin(TEMPLATES)]
print("\ntemplate first date per hall:", templates.groupby("hall")["date"].min().to_dict())
since = rows[rows["date"] >= "2026-02-16"]
with_template = since[since["dish_key"].isin(TEMPLATES)].groupby(["hall", "meal"])["svc"].nunique()
presence = (with_template / since.groupby(["hall", "meal"])["svc"].nunique()).fillna(0).unstack().round(2)
print("share of services (since 2026-02-16) listing a Jain template item:")
print(presence.to_string())

# 3. Compliance by ingredient words, official fall 2026.
first, last = BREAK
official = menu(f"in_default_scope AND {OFFICIAL_2026} AND ingredients IS NOT NULL "
                f"AND date NOT BETWEEN DATE '{first}' AND DATE '{last}'")
official["date"] = official["dt"].dt.strftime("%Y-%m-%d")
official["svc"] = official["date"] + "|" + official["hall"] + "|" + official["meal"]

ALLIUM = r"\bonions?\b|garlic|shallots?|\bleeks?\b|\bchives?\b|scallions?|green onions?|spring onions?|\bramps?\b|asafoetida(?! \(hing\))"
ROOT = (r"potato|\bcarrots?\b|\bbeets?\b|beetroot|radish|daikon|turnip|parsnip|\byams?\b|cassava|yuca|taro|jicama|celeriac|rutabaga|"
        r"\bginger\b(?! powder)(?!, ground)|fresh turmeric|turmeric root|horseradish|wasabi|lotus root|burdock")
FUNGI = r"mushroom|shiitake|portobello|cremini|porcini|oyster mushroom|king oyster|enoki|maitake|truffle|\bfungi\b"
ANIMAL = (r"\bchicken|\bbeef|\bpork|\bham\b|bacon|turkey|lamb|\bfish\b|salmon|\bcod\b|shrimp|anchov|gelatin|\beggs?\b|honey|lard|"
          r"tuna|crab|clam|oyster sauce(?!.*vegetarian)")
# Allergen notes "(contains ...)" are not ingredients. A vegetable soup base itself contains
# carrots and mushroom, so its name is expanded to say so.
official["low"] = official["ingredients"].str.lower().str.replace(r"\(contains[^)]*\)", " ", regex=True)
official["low"] = official["low"].str.replace("vegetable soup base", "vegetable soup base carrots mushroom", regex=False)
for name, pattern in [("allium", ALLIUM), ("root", ROOT), ("fungi", FUNGI), ("animal", ANIMAL)]:
    official[name] = official["low"].str.contains(pattern, regex=True)
is_template = official["dish_key"].isin(TEMPLATES)
official["jain_ok"] = ~(official["allium"] | official["root"] | official["fungi"] | official["animal"]) & ~is_template
print(f"\nofficial fall 2026 dish-rows with ingredients: {len(official)}; "
      f"Jain-compliant by ingredients (excl. templates): {official['jain_ok'].mean():.1%}")
print("why not compliant (share of rows, non-template):",
      {name: round(official[~is_template][name].mean(), 3) for name in ["allium", "root", "fungi", "animal"]})

# A "dish" is not a sauce, bread, side, breakfast item or dessert (the experiment's own word list).
CAT = (r"sauce|dressing|vinaigrette|salsa|chutney|relish|syrup|jam|butter$|ketchup|mustard|mayo|aioli|gravy|"
       r"^(?:white|brown|steamed|jasmine) rice$|bread|roll|tortilla|bun$|^pita|naan|cracker|crouton|oatmeal|granola|yogurt|fruit|"
       r"bar$|station|cereal|milk|juice|coffee|tea|cookie|brownie|cake|pie$|pudding|ice cream|waffle|pancake|toast")
official["kind"] = np.where(official["dish_key"].str.contains(CAT, regex=True), "side/condiment/bread/dessert", "dish")
lunch_dinner = official[official["meal"] != "Breakfast"].copy()
is_dish = lunch_dinner["kind"] == "dish"
lunch_dinner["template_row"] = lunch_dinner["dish_key"].isin(TEMPLATES)
lunch_dinner["jain_dish_key"] = lunch_dinner["dish_key"].where(is_dish & lunch_dinner["jain_ok"])
lunch_dinner["jain_item_key"] = lunch_dinner["dish_key"].where(lunch_dinner["jain_ok"])
per_service = lunch_dinner.groupby(["hall", "svc"]).agg(
    templates=("template_row", "sum"), jain_dishes=("jain_dish_key", "nunique"),
    all_jain_items=("jain_item_key", "nunique"), items=("dish_key", "nunique"))
by_hall = per_service.groupby(level="hall").agg(
    meals=("items", "size"), templates_per_meal=("templates", "mean"), jain_dishes_per_meal=("jain_dishes", "mean"),
    meals_with_zero_jain_dish=("jain_dishes", lambda counts: (counts == 0).mean()),
    all_jain_items=("all_jain_items", "mean"), items=("items", "mean")).round(2)
print("\n== lunch/dinner, Fall 2026: Jain options per meal by hall (dish = not a sauce/bread/side/dessert)")
print(by_hall.to_string())
by_hall.to_csv(CHART_DATA / "jain_by_hall_fall2026.csv")

compliant = lunch_dinner[is_dish & lunch_dinner["jain_ok"]]
print("\nmost-served Jain-compliant dishes:")
print(compliant.groupby("dish_key").agg(n=("date", "size"), halls=("hall", lambda halls: sorted(set(halls))), ing=("ingredients", "first"))
      .sort_values("n", ascending=False).head(25).to_string())
casper = lunch_dinner[lunch_dinner["hall"] == "Gerhard Casper"]
print("\n== Casper lunch/dinner Fall 2026: most-served items and compliance")
casper_items = casper.groupby("dish_key").agg(n=("date", "size"), ok=("jain_ok", "mean"), allium=("allium", "mean"),
                                              root=("root", "mean"), fungi=("fungi", "mean"), animal=("animal", "mean"))
print(casper_items.sort_values("n", ascending=False).head(40).round(2).to_string())

# 4. Stricter: only cards that are a fully listed recipe (no compound item left unexpanded).
UNVERIFIABLE = (r"seasonal (?:roasted |steamed )?vegetables|marinara sauce \((?:soy|milk|wheat)\)|chef'?s choice|please refer|^not listed|"
                r"marinara sauce(?! \()|tomato sauce(?! \()|pesto(?! \()|salsa(?! \()|curry (?:sauce|paste)(?! \()|\bseasoning\b(?! \()|"
                r"spice (?:blend|mix)(?! \()|natural flavou?r|\bstock\b|\bbroth\b|soup base|\bspices\b")
lunch_dinner["verifiable"] = (~lunch_dinner["low"].str.contains(UNVERIFIABLE, regex=True)
                              & ~lunch_dinner["low"].str.contains(r"\*\* no alliums", regex=True))
is_dish = lunch_dinner["kind"] == "dish"
lunch_dinner["verified_key"] = lunch_dinner["dish_key"].where(is_dish & lunch_dinner["jain_ok"] & lunch_dinner["verifiable"])
verified = lunch_dinner.groupby(["hall", "svc"])["verified_key"].nunique()
strict = verified.groupby(level="hall").agg(verified_jain_dishes_per_meal="mean", meals_with_none=lambda counts: (counts == 0).mean(),
                                            meals="size").round(2)
print("\n== STRICT: verifiably Jain-compliant main dishes per lunch/dinner (fully listed recipe, no alliums/roots/fungi/animal)")
print(strict.to_string())
print("overall:", round(verified.mean(), 2), "per meal;", round((verified == 0).mean(), 3), "of meals have none")
verified_rows = lunch_dinner[lunch_dinner["verified_key"].notna()]
print(verified_rows.groupby("dish_key").agg(n=("date", "size"), ing=("ingredients", "first")).sort_values("n", ascending=False).head(15).to_string())
non_template_dishes = lunch_dinner[~lunch_dinner["dish_key"].isin(TEMPLATES) & is_dish]
print("\nunverifiable share of non-template lunch/dinner dish rows:", round(1 - non_template_dishes["verifiable"].mean(), 3))
