"""Which official fall 2026 dishes list an ingredient that a student avoiding pork, beef or alcohol
would not expect from the dish name? And where does "kosher" appear?

Three checks on the official site's rows from 2026-09-15 that have an ingredient list:
pork, lard or gelatin in a dish whose name has no pork word; beef stock, base or fat in a dish
whose name has no beef word; any alcohol (the Dining FAQ says "we do not cook with alcohol").
For each: dishes, servings and meals, and the most-listed dishes with the matched word and their
most common published tags. Then the rows that mention "kosher" in their name or ingredients.

    uv run tools/experiments/followup/hidden.py

Prints only.

Ported from analysis/followup/hidden.py (old table). Changes of method:
- "official fall 2026" is a tier-1 source from 2026-09-15 (neilmin, collector), every row of the
  v1 `menu` view as in the old script (no scope filter); v1 has no forecast menus.
- the tags shown are the four published tags (common.tag_text) instead of the old `diet_flags`.
- not reproduced: the count of kosher-TAGGED rows. v1 dropped `is_kosher` (no source fills it,
  per the mapping in ../README.md), so only the text search for "kosher" remains. The old count
  also searched the `description` column, which v1 dropped as empty.
"""
import re

import pandas as pd

from experiments.followup.common import menu, tag_text

pd.set_option("display.width", 250)
pd.set_option("display.max_colwidth", 110)
pd.set_option("display.max_rows", 100)

rows = menu("source_tier = 1 AND date >= DATE '2026-09-15' AND ingredients IS NOT NULL")
rows["date"] = rows["dt"].dt.strftime("%Y-%m-%d")
rows["tags"] = tag_text(rows)
lowered = rows["ingredients"].str.lower()
name = rows["dish_key"]

# (label, pattern in the ingredients, pattern in the name that makes the ingredient expected)
CHECKS = [
    ("pork/lard/gelatin, name has no pork word",
     r"\bpork\b|bacon(?! bits \(soy)|\bham\b|\blard\b|pancetta|prosciutto|gelatin|andouille|pepperoni|salami|chorizo(?!.*soy)",
     r"pork|bacon|\bham\b|pancetta|prosciutto|andouille|pepperoni|salami|chorizo|sausage|carnitas|char siu|hot dog|corn dog|"
     r"jambalaya|gumbo|meat lover|cuban|banh mi|bratwurst|kielbasa|marshmallow|gummy|jell"),
    ("beef stock/base/fat, name has no beef word",
     r"beef (?:soup )?base|beef stock|beef broth|beef fat|beef tallow|beef bouillon|veal stock|demi[- ]?glace",
     r"beef|steak|burger|brisket|short rib|meatball|bolognese|ragu|chili|picadillo|meatloaf|bulgogi|barbacoa|birria|pho|gyro|"
     r"bourguignon|stroganoff|oxtail|french dip|loco moco|cheesesteak|salisbury|keftede|kofta|pot roast|ropa vieja|lomo|gyu"),
    ("alcohol (FAQ: 'we do not cook with alcohol')",
     r"\bwine\b(?! vinegar)|\bsherry\b(?! vinegar)|shaoxing|\bmirin\b(?! seasoning)|\bsake\b|\bbeer\b|bourbon|\brum\b|brandy|"
     r"cognac|\bmarsala\b|vodka|whiskey|liqueur|kahlua",
     r"$^"),  # matches no name: every alcohol counts
]
for label, in_ingredients, in_name in CHECKS:
    # "beef-style vegetable" soup base has no beef.
    found = rows[lowered.str.contains(in_ingredients, regex=True) & ~name.str.contains(in_name, regex=True)
                 & ~lowered.str.contains(r"beef[- ]style vegetable", regex=True)]
    by_dish = found.groupby("dish_key").agg(
        n=("date", "size"), halls=("hall", "nunique"),
        hit=("ingredients", lambda texts: re.search(in_ingredients, texts.iloc[0].lower()).group(0)),
        labels=("tags", lambda tags: tags.mode().iloc[0] if len(tags) else ""))
    meals = (found["date"] + found["hall"] + found["meal"]).nunique()
    print(f"\n== {label}: {found['dish_key'].nunique()} dishes, {len(found)} servings, {meals} meals")
    print(by_dish.sort_values("n", ascending=False).head(15).to_string())

# Kosher: the tag is not a v1 column, so only the word in names and ingredients can be counted.
print("\nkosher-tagged rows: not reproduced (is_kosher is not a v1 column)")
every_row = menu("true", columns="dish_name, ingredients")
mentions = every_row["dish_name"].str.contains("kosher", case=False) | every_row["ingredients"].fillna("").str.contains("kosher", case=False)
print("rows mentioning kosher in name/ingredients:", int(mentions.sum()))
