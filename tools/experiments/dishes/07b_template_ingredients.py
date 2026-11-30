"""What is inside the template names? For each template name on the official site from
2026-09-15 (where rows carry ingredients and recipe codes), the number of rows, recipe codes and
distinct ingredient strings, and the most frequent ingredient strings.

    uv run tools/experiments/dishes/07b_template_ingredients.py

Ported from analysis/dishes/07b_template_ingredients.py (old table). Changes of method: rows
are the v1 default scope; the official sources are neilmin and collector (the old
own_collector); recipe_id is now recipe_code.
"""
from common import load

official = load("in_default_scope AND NOT is_placeholder AND source IN ('neilmin', 'collector')")
for name in ["craveable grains", "flavor forward legumes", "composed salad", "soup of the day",
             "seasonal vegetable board", "grilled vegan/vegetarian", "handmade pizza"]:
    dish_rows = official[official["dish_key"] == name]
    print(f"\n== {name}: {len(dish_rows)} rows, {dish_rows['recipe_code'].nunique()} recipe codes, "
          f"{dish_rows['ingredients'].nunique()} distinct ingredient strings")
    print(dish_rows["recipe_code"].value_counts().head(5).to_dict())
    for ingredients, n in dish_rows["ingredients"].value_counts().head(3).items():
        print(f"   [{n}x]", str(ingredients)[:300])
