"""How far can the official diet tags and allergen codes be trusted?

(1) Error rate: of the official fall 2026 rows tagged vegan (vegetarian), how many does the
    pipeline's label call not vegan (not vegetarian)?
(2) Under-tagging: of the entree and side rows whose own ingredient list makes them vegan
    (vegetarian), how many are not tagged so?
(3) A table of examples, each one checked by hand by reading its ingredient list (in the old
    analysis); this script finds each example again on the v1 tables and pulls the passage of the
    ingredient list that contradicts the label, verbatim.
Then: how consistently sesame oil and fish species are declared, and tags that contradict the
same row's own allergen codes.

    uv run tools/experiments/diet/07_label_trust.py

Writes data/build/experiments/diet/chart_data/label_error_examples.csv.

Ported from analysis/diet/07_label_trust.py (old table). Changes of method:
- (1) "contradicted" was label_conflict (the old classifier against the tag); it is now the
  pipeline's final label for the same diet: final_vegan = 'no' on a row tagged vegan (and the
  same for vegetarian). final_* rests on the ingredient lists, the allergen codes, a review of
  the dish, or the owner's decision, and falls back to the tag only when nothing else decides.
- (2) "own ingredient list consistent with the diet" was inferred_* = consistent_yes with basis
  'ingredients'; it is now final_* = 'yes' with final_*_basis = 'own_list'.
- (3) "classifier_flagged" is now "any v1 diet_conflict code on a matching row". The old column
  any_provisional is gone: v1 has no forecast rows. An example that no v1 row matches (its source
  or its forecast menu is not in v1) is kept with n_servings = 0 and found = False, instead of
  stopping the script.
"""
import re

import pandas as pd

from experiments.diet.common import OFFICIAL_2025, OFFICIAL_2026, add_roles, contains_code, is_true, menu, out_dir

pd.set_option("display.width", 250)

rows = add_roles(menu(f"NOT is_placeholder AND (({OFFICIAL_2026}) OR ({OFFICIAL_2025}))"))
rows["date"] = rows["dt"].dt.strftime("%Y-%m-%d")
fall_2026 = rows[rows["term"] == "2026 Fall"]  # every row here is tier 1, so this is OFFICIAL_2026

# ---------- (1) error rates and (2) under-tagging, official fall 2026
for diet, tagged in [("vegan", is_true(fall_2026["is_vegan"])),
                     ("vegetarian", is_true(fall_2026["is_vegetarian"]) | is_true(fall_2026["is_vegan"]))]:
    final = fall_2026["final_" + diet].fillna("unknown")
    contradicted = tagged & final.eq("no")
    print(f"{diet}: tagged rows {int(tagged.sum())}, dishes {fall_2026[tagged]['dish_key'].nunique()}; "
          f"contradicted by final_{diet} rows {int(contradicted.sum())} ({contradicted.sum() / tagged.sum():.2%}), "
          f"dishes {fall_2026[contradicted]['dish_key'].nunique()}")
    not_station = contradicted & ~fall_2026["role"].isin(["station"])
    print(f"   excluding stations (Breakfast Taco Bar): rows {int(not_station.sum())} ({not_station.sum() / tagged.sum():.2%}), "
          f"dishes {fall_2026[not_station]['dish_key'].nunique()}")
    entree_or_side = fall_2026["role"].isin(["entree", "side"]) & fall_2026["final_" + diet + "_basis"].fillna("none").eq("own_list")
    own_list_yes = entree_or_side & final.eq("yes")
    untagged = own_list_yes & ~tagged
    print(f"   under-tagging: entree/side rows whose own ingredient list makes them {diet}: {int(own_list_yes.sum())}; "
          f"untagged {int(untagged.sum())} ({untagged.sum() / own_list_yes.sum():.1%}); dishes {fall_2026[untagged]['dish_key'].nunique()}")

# ---------- (3) examples checked by hand in the old analysis.
# verdict: confirmed = the ingredient list contradicts the label as written; probable = the
# contradiction depends on an interpretation given in the note. label_kind = which label it is.
# (dish, label_kind, label_shown, passage that contradicts it (a pattern, verbatim), verdict, note)
EXAMPLES = [
    ('Chicken Tinga Tostada', 'vegetarian tag', 'vegetarian (+halal until 10-19)', r'chicken tinga \(chicken', 'confirmed', 'first ingredient is chicken'),
    ('Crispy Korean-Style Tempeh', 'vegan tag', 'vegan', r'honey', 'confirmed', 'honey in the gochujang glaze; recurs on the 35-day cycle'),
    ('Crispy Korean-Style Tofu', 'vegan tag', 'vegan', r'honey', 'confirmed', 'same glaze as the tempeh version'),
    ('Smoked Mushrooms & Tofu', 'vegan tag', 'vegan', r'honey', 'confirmed', ''),
    ('Creamy Tofu Tarragon', 'vegan tag', 'vegan (+halal)', r'chicken base', 'confirmed', 'Branner; "prime roots tofu" dish cooked with chicken base'),
    ('Plant-Forward Picadillo Burrito', 'vegan tag', 'vegan', r'contains egg', 'confirmed', 'the plant-forward "beef" crumbles contain egg; EGG allergen also declared'),
    ('Plant-Forward Gardein "Beef" Stew', 'vegan tag', 'vegan', r'beef soup base', 'probable', 'other plant-forward recipes say "beef style vegetable soup base"'),
    ('Garlic Noodle', 'vegetarian tag', 'vegetarian', r'oyster sauce', 'probable', 'plain "oyster sauce"; R&DE writes "vegetarian oyster sauce" elsewhere; no SHELLFISH code'),
    ('Breakfast Taco Bar', 'vegetarian tag (station)', 'vegetarian', r'pork chorizo', 'confirmed (station)', 'a build-your-own bar tagged vegetarian whose listed components include pork chorizo'),
    ('Beef Bourguignon', 'halal tag', 'halal', r'bacon, red wine', 'confirmed', 'bacon and red wine in a halal-tagged dish'),
    ('Cheesy Chicken Sausage Scramble', 'halal tag', 'halal', r'chicken apple sausage \(not halal\)', 'confirmed', 'the ingredient string itself says "not halal"'),
    ('Korean-Style Galbi Short Ribs', 'halal tag', 'halal', r'rice wine', 'probable', 'cooking wine; R&DE marks "(non-halal) mirin" in other recipes'),
    ('Gochujang-Glazed Tofu', 'halal tag', 'halal', r'mirin', 'probable', 'R&DE writes "(non-halal) mirin" in other recipes'),
    ('Yukon Potatoes with Au Jus', 'gluten-free tag', 'gluten_free (row also declares WHEAT)', r'butter, flour', 'confirmed', 'GF tag contradicts its own WHEAT allergen code (FlammingFrost scrape, Mar 2025)'),
    ('Fish & Chips', 'gluten-free tag', 'gluten_free; vegetarian; halal', r'battered cod', 'confirmed', 'maleeka scrape Nov 2025: battered cod + malt vinegar tagged gluten-free AND vegetarian'),
    ('Scallion-Ginger Fried Rice', 'gluten-free tag', 'gluten_free', r'soy sauce', 'probable', 'plain soy sauce usually contains wheat; R&DE writes "tamari" in most GF recipes; no WHEAT code'),
    ('Thai Basil Chicken', 'gluten-free tag', 'gluten_free', r'hoisin sauce', 'probable', 'hoisin + soy sauce; no WHEAT code'),
    ('Cilantro Lime Salmon', 'allergen: FISH missing', 'allergens: none declared', r'salmon', 'confirmed', 'no allergen at all declared on a salmon dish'),
    ('Tamil Nadu Fish Curry', 'allergen: FISH missing', 'MILK only', r'tilapia', 'confirmed', ''),
    ('Parmesan Crusted Tilapia', 'allergen: FISH missing', 'MILK;WHEAT', r'tilapia', 'confirmed', ''),
    ('Chicken Pad Thai (FloMo)', 'allergen: SHELLFISH only as trace', 'SHELLFISH listed only as shared-equipment', r'oyster sauce \( shellfish', 'confirmed', 'ingredient string says "(shellfish"'),
    ('Jjajang Chicken Rice Bowl', 'allergen: SHELLFISH missing', 'SESAME;SOY;WHEAT', r'oyster sauce', 'probable', 'plain "oyster sauce"'),
    ('Shrimp Makhani (FloMo)', 'allergen: TREENUTS only as trace', 'TREENUTS listed only as shared-equipment', r'cashews', 'confirmed', ''),
    ('Smothered Pork Chop', 'allergen: EGG/MILK missing', 'FISH;WHEAT (EGG only as trace, MILK nowhere)', r'egg ?, thyme, garlic, sage, milk', 'confirmed', ''),
    ('Korean Soft Tofu Egg Soup (FloMo)', 'allergen: EGG missing', 'SESAME;SOY;WHEAT', r'eggs', 'confirmed', ''),
    ('Elote', 'allergen: EGG missing', 'MILK;SOY', r'mayonnaise', 'confirmed', ''),
    ('Fish & Chips', 'allergen: MILK missing', 'FISH;WHEAT (corrected to FISH;MILK;WHEAT from 2026-11-06)', r'whey', 'confirmed', 'whey in the cod batter; fixed later'),
    ('Miso Black Cod', 'allergen: SESAME missing', 'FISH;SOY (corrected to FISH;SESAME;SOY from 2026-10-24)', r'sesame seeds', 'confirmed', 'fixed later'),
    ('Szechuan Green Beans', 'allergen: SESAME missing', 'SOY / SOY;WHEAT', r'sesame oil', 'confirmed', 'R&DE declares SESAME for sesame oil in 97% of other rows'),
    ('Korean Fried Chicken', 'allergen: SESAME missing', 'SOY;WHEAT', r'sesame oil', 'confirmed', ''),
    ('Korean Gochujang Shrimp & Veggie Stir-Fry', 'allergen: WHEAT missing/trace only', 'SESAME;SHELLFISH;SOY', r'gochujang', 'confirmed', 'later string says "gochujang ( wheat )" yet WHEAT only as trace'),
    ('Stewed Beef', 'allergen: SOY missing', 'none declared', r'tamari \( soy \)', 'confirmed', 'Arrillaga, Thanksgiving week; string says "(soy)"'),
    ('Jackfruit Carnitas', 'allergen: SOY missing', 'none declared', r'soy sauce', 'confirmed', ''),
    ('Beef & Broccoli Stir-Fry', 'allergen: EGG/SOY missing', 'none declared (all 10 codes as trace)', r'egg, tamari', 'confirmed', ''),
    ('Lemongrass Chicken', 'allergen: SOY missing (Branner only)', 'none declared at Branner; SOY at other halls', r'tamari', 'probable', 'same text as other halls; Branner may substitute coconut aminos without updating the text'),
    ('Korean Mushroom Gangjeong w/ lotus root and pepper', 'allergen: SOY/SESAME missing', 'none declared', r'Soy sauce', 'confirmed (provisional menu)', 'ingredient field is a pasted bulk recipe ("30 lb", "4 cups Soy sauce")'),
]


def matching_rows(dish: str, kind: str, passage: str) -> pd.DataFrame:
    """The rows of `dish` that carry the label in question and whose ingredients contain the passage."""
    found = rows[rows["dish_name"] == dish]
    if kind.startswith("vegan"):
        found = found[is_true(found["is_vegan"])]
    elif kind.startswith("vegetarian"):
        found = found[is_true(found["is_vegetarian"]) | is_true(found["is_vegan"])]
    elif kind.startswith("halal"):
        found = found[is_true(found["is_halal"])]
    elif kind.startswith("gluten"):
        found = found[is_true(found["is_gluten_free"])]
    found = found[found["ingredients"].fillna("").str.contains(passage, case=False, regex=True)]
    if kind.startswith("allergen"):
        code = re.findall(r"(FISH|SHELLFISH|TREENUTS|EGG|MILK|SESAME|WHEAT|SOY)", kind)[0]
        found = found[~contains_code(found["allergens"], code)]
        if "Branner" in kind:
            found = found[found["hall"] == "Branner"]
    return found


example_rows = []
for dish, kind, shown, passage, verdict, note in EXAMPLES:
    found = matching_rows(dish, kind, passage)
    record = {"dish": dish, "label_kind": kind, "label_shown": shown, "contradicting_text": "", "verdict": verdict,
              "note": note, "found": len(found) > 0, "n_servings": len(found), "first_date": None, "last_date": None,
              "halls": "", "sources": "", "diet_conflict_flagged": False}
    if len(found):
        text = found["ingredients"].iloc[0]
        position = re.search(passage, text, flags=re.I)
        start = max(0, position.start() - 45)
        record.update({
            "contradicting_text": ("…" if start else "") + text[start:position.end() + 45] + "…",
            "first_date": found["date"].min(), "last_date": found["date"].max(),
            "halls": "; ".join(sorted(set(found["hall"]))), "sources": "; ".join(sorted(set(found["source"]))),
            "diet_conflict_flagged": bool(found["diet_conflict"].map(lambda codes: len(codes) > 0).any()),
        })
    example_rows.append(record)
examples = pd.DataFrame(example_rows)
examples.to_csv(out_dir("diet", "chart_data") / "label_error_examples.csv", index=False)
print(examples[["dish", "label_kind", "verdict", "found", "n_servings", "first_date", "last_date", "halls", "diet_conflict_flagged"]].to_string())
confirmed = examples[examples["verdict"].str.startswith("confirmed") & examples["found"]]
print("\nverified (confirmed) examples found on v1, by kind:", confirmed.groupby(confirmed["label_kind"].str.split(":").str[0]).size().to_dict())
print("examples not found on the v1 tables:", examples.loc[~examples["found"], "dish"].tolist())

# How consistently is sesame oil declared as SESAME, and a named fish as FISH?
not_counter = fall_2026[~fall_2026["role"].isin(["station", "staple"])]
counter_ingredients = not_counter["ingredients"].fillna("").str.lower()
sesame_oil = not_counter[counter_ingredients.str.contains("sesame oil")]
print("rows listing sesame oil:", len(sesame_oil), "; with SESAME declared:", round(contains_code(sesame_oil["allergens"], "SESAME").mean(), 3))
fish = not_counter[counter_ingredients.str.contains(r"\b(?:salmon|cod|tilapia|catfish|tuna|pollock)\b")]
print("rows listing a fish species:", len(fish), "; FISH declared:", round(contains_code(fish["allergens"], "FISH").mean(), 3))

# Tags that contradict the same row's own allergen codes (no classifier involved).
for name, group in [("official 2026", fall_2026), ("official 2025 scrapes", rows[rows["term"] != "2026 Fall"])]:
    gluten_free_with_wheat = is_true(group["is_gluten_free"]) & contains_code(group["allergens"], "WHEAT")
    vegan_with_milk_or_egg = is_true(group["is_vegan"]) & (contains_code(group["allergens"], "MILK") | contains_code(group["allergens"], "EGG"))
    vegetarian_with_seafood = ((is_true(group["is_vegetarian"]) | is_true(group["is_vegan"]))
                               & (contains_code(group["allergens"], "FISH") | contains_code(group["allergens"], "SHELLFISH")))
    print(f"{name}: GF-tagged rows declaring WHEAT {int(gluten_free_with_wheat.sum())} of {int(is_true(group['is_gluten_free']).sum())} "
          f"{sorted(set(group[gluten_free_with_wheat]['dish_name']))[:6]}; vegan-tagged declaring MILK/EGG {int(vegan_with_milk_or_egg.sum())} "
          f"of {int(is_true(group['is_vegan']).sum())} {sorted(set(group[vegan_with_milk_or_egg]['dish_name']))[:8]}; "
          f"vegetarian-tagged declaring FISH/SHELLFISH {int(vegetarian_with_seafood.sum())} {sorted(set(group[vegetarian_with_seafood]['dish_name']))[:8]}")
