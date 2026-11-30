"""Where does an ingredient list mention an allergen that the row does not declare?

For each top-9 allergen: official rows (fall 2026 and the 2025 scrapes) whose ingredient list
names it (milk, butter, tofu, sesame oil, ...) while its allergen codes do not, after removing
phrases that only look like it (coconut milk, butternut, soybean oil, vegan mayo, ...). The
result is a list of candidates for reading by hand, not a list of errors.

    uv run tools/experiments/diet/03_allergen_vs_ingredients.py

Writes data/build/experiments/diet/allergen_candidates.csv and prints the most frequent
candidates per allergen.

Ported from analysis/diet/03_allergen_vs_ingredients.py (old table). Same patterns. Changes:
allergen codes are lists; the old row filter `ingredients.str.len() > 3 & has_allergen_data` was
read by Python as `len > (3 & has_allergen_data)`, so it kept any non-empty list; this one keeps
rows with an ingredient list longer than 3 characters and an allergen field, as intended. There are
no forecast rows and no maleeka rows on the v1 tables.
"""
import re

import pandas as pd

from experiments.diet.common import OFFICIAL_2025, OFFICIAL_2026, add_roles, codes_text, contains_code, menu, out_dir

pd.set_option("display.width", 250)
pd.set_option("display.max_colwidth", 260)

rows = add_roles(menu(f"({OFFICIAL_2026}) OR ({OFFICIAL_2025})"))
rows["date"] = rows["dt"].dt.strftime("%Y-%m-%d")
rows = rows[(rows["ingredients"].fillna("").str.len() > 3) & rows["allergens"].notna()]
# Stations and staples are left out: their ingredient field lists every component of a counter.
rows = rows[~rows["is_placeholder"] & ~rows["role"].isin(["station", "staple"])]

# Phrases removed before searching, because they contain an allergen word without the allergen.
NOT_THE_ALLERGEN = {
    "MILK": r"(coconut|oat|almond|soy|rice|cashew|plant|vegan|non-?dairy|dairy[- ]free|allergen[- ]free|peanut|nut|cocoa|shea|apple|sunflower|seed|sun|pea|alternative|plant[- ]based|violife|miyoko'?s?|earth balance)\s*(heavy\s*|whipping\s*|sour\s*)?(milk|butter|cream|cheese|yogurt|creamer|mozzarella|parmesan|cheddar)|butternut|butter ?beans?|cream of tartar|buttercup|\"[^\"]*\"|“[^”]*”|vegan [a-z ]{0,25}(cheese|butter|mozzarella|parmesan|cream|mayo)|cheese substitute|dairy-free [a-z ]{0,20}|non-dairy [a-z ]{0,20}|ice cream cone|cream soda|cream style corn|creamed corn",
    "EGG": r"vegan eggs?|plant[- ]powered [\"“]?eggs?|just egg|egg[- ]free|egg substitute|egg replacer|no egg|vegan mayo\w*|veganaise|vegan aioli|eggless|egg plant|\"eggs?\"|“eggs?”",
    "FISH": r"(vegan|vegetarian|plant[- ]based|mushroom|vegan-style)\s+(fish|worcestershire|caesar|anchovy)[a-z ]*|fish[- ]free|vegan caesar",
    "SHELLFISH": r"oyster mushrooms?|king oyster|(vegan|vegetarian|mushroom)\s+(oyster|shrimp)[a-z ]*|oyster crackers?",
    "SESAME": r"sesame[- ]free",
    "SOY": r"soy[- ]free|soybean oil|soy bean oil|soy lecithin",
    "WHEAT": r"buckwheat|wheat[- ]free|gluten[- ]free [a-z ]{0,30}",
    "PEANUTS": r"peanut[- ]free",
    "TREENUTS": r"nut[- ]free|nutmeg|butternut|coconut|doughnut|donut|water chestnut",
}
# Words that, once the phrases above are gone, mean the allergen is in the dish.
MEANS_THE_ALLERGEN = {
    "MILK": r"\b(milk|butter|buttermilk|cream|cheeses?|parmesan|mozzarella|cheddar|whey|casein|caseinate|yogurt|yoghurt|ghee|lactose|ricotta|feta|queso|crema|half and half|paneer|gruyere|provolone|brie|mascarpone)\b",
    "EGG": r"\b(eggs?|egg yolks?|egg whites?|mayonnaise|mayo|aioli|meringue|albumen)\b",
    "FISH": r"\b(fish sauce|anchov(y|ies)|cod|salmon|tuna|tilapia|pollock|bonito|dashi|worcestershire|caesar|fish|catfish|mahi|halibut|trout|sardines?)\b",
    "SHELLFISH": r"\b(shrimp|prawns?|crab|lobster|clams?|mussels?|oysters?|oyster sauce|scallops?|shrimp paste|crawfish)\b",
    "SESAME": r"\b(sesame|tahini|furikake|gomashio|gomasio)\b",
    "SOY": r"\b(soy|soya|soybeans?|tofu|tempeh|tamari|edamame|miso|shoyu)\b",
    "WHEAT": r"\b(wheat|panko|seitan|semolina|durum|flour tortillas?)\b",
    "PEANUTS": r"\b(peanuts?|peanut butter)\b",
    "TREENUTS": r"\b(almonds?|cashews?|walnuts?|pecans?|pistachios?|hazelnuts?|macadamia|pine nuts?|brazil nuts?)\b",
}

candidates = []
for code, pattern in MEANS_THE_ALLERGEN.items():
    text = rows["ingredients"].str.lower().str.replace(NOT_THE_ALLERGEN[code], " ", regex=True)
    # The first matching word of each row (the patterns have inner groups, so take column 0).
    match = text.str.extract("(" + pattern + ")", expand=True)[0]
    declared = contains_code(rows["allergens"], code)
    undeclared = match.notna() & ~declared
    found = rows[undeclared].assign(code=code, matched=match[undeclared])
    mentions = int(match.notna().sum())
    print(f"{code}: rows whose ingredients mention it {mentions}; of these allergen not declared {len(found)} "
          f"({len(found) / max(mentions, 1):.1%}); distinct dishes {found['dish_key'].nunique()}")
    candidates.append(found)
candidates = pd.concat(candidates)
candidates["trace_has"] = [code in list(trace) if trace is not None and not isinstance(trace, float) else False
                           for code, trace in zip(candidates["code"], candidates["trace_allergens"])]
candidates["allergens"] = codes_text(candidates["allergens"])
candidates["trace_allergens"] = codes_text(candidates["trace_allergens"])

grouped = (candidates.groupby(["code", "matched", "dish_name", "source", "ingredients", "allergens", "trace_allergens"], dropna=False)
           .agg(n=("date", "size"), first=("date", "min"), last=("date", "max"),
                halls=("hall", lambda halls: ", ".join(sorted(set(halls)))))
           .reset_index())
grouped.to_csv(out_dir("diet") / "allergen_candidates.csv", index=False)

for code, group in grouped.groupby("code"):
    print(f"\n######## {code}: {len(group)} distinct (dish, ingredient-string) combos")
    for row in group.sort_values(["n", "dish_name"], ascending=[False, True]).head(25).itertuples():
        text = row.ingredients.lower()
        position = re.search(re.escape(row.matched), text)
        start = max(0, position.start() - 70) if position else 0
        print(f" [{row.n}x {row.first}..{row.last} {row.source}] {row.dish_name} | alg={row.allergens} "
              f"trace={row.trace_allergens} | match=\"{row.matched}\" | ...{row.ingredients[start:start + 170]}...")
