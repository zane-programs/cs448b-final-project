"""Helpers shared by the diet experiments (vegetarian, vegan, allergen and halal options).

What is here, in the order a script uses it:

    OFFICIAL_2026, OFFICIAL_2025   SQL conditions for the official-site rows of each period
    BREAK                          the consolidated Thanksgiving 2026 schedule, left out of per-meal counts
    role_of, add_roles             the experiment's own "substantive entree" rule (one role per dish name)
    add_flags                      one True/False column per restriction (published tags, allergen codes)
    mark_standing                  entrees served at most services of a hall and meal ("standing staples")
    COMBOS, add_combos             the restrictions and combinations the per-meal counts are made for
    official_2026_rows             the official fall 2026 rows with all of the above added
    service_counts                 one row per service: how many items, entrees and rotating entrees
                                   each restriction leaves
    is_true, is_false, contains_code
                                   read a nullable tag or an allergen list without losing rows
    tag_dictionary                 a fixed vegan (or vegetarian) label per dish name, from official tags
    label_without_tags             the pipeline's final label, minus rows decided by a published tag
    codes_text                     allergen lists as 'EGG;MILK' text

Scripts in this folder, and follow-up scripts elsewhere, import them as

    from experiments.diet.common import role_of, official_2026_rows, ...

Ported from analysis/diet/common.py (old table). The role rule and the standing threshold are the
experiment's own definitions and are kept as they were (see the comments at each).
"""
import re

import pandas as pd

from experiments.shared import connect, menu, out_dir, extra_input  # noqa: F401  (re-exported for the scripts)

# ---------------------------------------------------------------------------------------------
# Periods and sources
# ---------------------------------------------------------------------------------------------
# "Official 2026" was the old sources neilmin + own_collector, which start on 2026-09-15. On the
# v1 tables that is a tier-1 source (scraped from the official site) in the term 2026 Fall, which
# also starts on 2026-09-15. The few fall-2026 services that only Stanfood lists are left out, as
# before.
OFFICIAL_2026 = "source_tier = 1 AND term = '2026 Fall'"

# "Official 2025" was flammingfrost (March 2025), kevintran (May 2025) and maleeka_sql (November
# 2025). maleeka is not a v1 source (tools/experiments/README.md), so its week is missing here.
# The condition also takes in deanbarrow's one day (2026-02-15, 19 rows), which the old list left out.
OFFICIAL_2025 = "source_tier = 1 AND date < DATE '2026-09-15'"

# Thanksgiving week 2026 ran a consolidated schedule (few halls open). The per-meal counts leave it
# out so that it does not count as many "deserts". The curated calendar (calendar_periods.csv)
# has no row for this break, so schedule_period cannot be used for it; the dates are the old ones.
BREAK = ("2026-11-21", "2026-11-29")

# ---------------------------------------------------------------------------------------------
# The "substantive entree" rule
# ---------------------------------------------------------------------------------------------
# Every dish name gets ONE role, from the first rule below whose pattern matches it. Only role
# "entree" counts as a real choice; placeholder, station, staple, condiment, bread, dessert,
# beverage, soup and side do not. This is the experiment's own classifier (v1 has no dish-role
# column), kept exactly as it was so that the per-meal counts mean the same thing.
#
# (rule_id, role, pattern on the lower-case dish name, reason). First match wins.
RULES = [
    ('X02', 'station', r"\b(station|bar|buffet|carving board)\b",
     'build-your-own stations: one tag for many components, cannot tell what a restricted diner can take'),
    ('S00', 'side', r"hash browns?|hash brown patt|fries$|^(?!breakfast).*fried rice$|egg noodles|chili & lime|"
                    r"chili garlic green beans|fajitas vegetables|jollof rice",
     'sides that contain an entree keyword (hash browns, steak-cut fries, garlic fried rice, chili green beans)'),
    ('E00', 'entree', r"shepherd'?s pie|sheperd'?s pie|pot pie|chicken & waffles|chicken and waffles|french toast(?! sticks)|"
                      r"eggplant parm|portobello steak|portabello mushroom-grill|tofu steak|cauliflower steak|grilled cheese|"
                      r"herb roasted chicken lemon thyme butter|\bburger\b|shawarma|egg rolls?|spring rolls?|english muffin|"
                      r"pork bun|salmon cake|biscuits & gravy|& gravy|and gravy|w/ ?gochu|(salmon|mushroom|cod|fish|tofu) meuni|shrimp alfredo|"
                      r"w/ chimichurri",
     'named mains that would otherwise hit a bread/condiment/dessert rule'),
    ('X01', 'staple', r"^(performance bar|seasonal vegetable board|farm roasted vegetable board|seasonal steamed vegetables|"
                      r"seasonal roasted vegetables|roasted vegetable board|composed salad|flavor forward legumes|craveable grains|"
                      r"soup of the day|grilled vegan/vegetarian|grilled vegan option|steel cut oatmeal|oatmeal|"
                      r"chef's choice overnight oats|seasonal fruit|assorted allergy-friendly items|mixed greens salad|"
                      r"penne pasta \(gluten-free\)|pasta|spaghetti|linguine|udon noodles|rice noodle|vermicelli noodles|"
                      r"glass noodles|white rice|congee rice porridge|chef)$|overnight oats",
     'daily generic line items: no specific recipe, or a plain base'),
    ('X03', 'beverage', r"agua fresca|smoothie|lemonade|juice|\btea\b|horchata|\bshake\b|cocoa|latte|coffee|qahwe|hot chocolate",
     'drinks'),
    ('X06', 'bread', r"(rolls?|bread|naan|pita|roti|tortillas?|buns?|biscuits?|focaccia|foccacia|cornbread|pita pocket|bagels?|"
                     r"croissants?|muffins?|scones?|toast sticks|breadsticks?|garlic knots|hush-puppies|hush puppies|"
                     r"tostada shells?|baguette|tortilla chips|totopos.*)( with (honey )?butter)?$|^(warm |assorted )",
     'breads and starch carriers'),
    ('X07', 'soup', r"\b(soup|bisque|chowder|broth|consomm[eé]|caldo)\b",
     'soups (not counted as an entree; stews/chilis/gumbos are)'),
    ('X05', 'condiment', r"^(?!.*(\b(with|over|in|and)\b|&|w/)).*(sauce|gravy|crema|aioli|chutney|relish|syrup|\(topping\)|"
                         r"topping|dressing|raita)$",
     'sauce-type names (ends in sauce/gravy/topping...) with no "with/&/and" -- even if they name a meat (peppered chicken gravy)'),
    ('E01', 'entree', r"\b(chicken|chick'?n|beef|pork|lamb|turkey|steak|tri[ -]tip|sausages?|bacon|ham|chorizo|soyrizo|"
                      r"meatballs?|salmon|cod|fish|shrimp|clams?|tuna|seafood|frutti di mare|cioppino|mahi|"
                      r"tilapia|catfish|crab|scallops?|vongole|carnitas|birria|barbacoa|brisket|pastrami|duck|ribs|"
                      r"carne asada|meatloaf|cheesesteak|pot roast|pollo|boil|salchichas|kare kare|bourguignon|patty|"
                      r"tofu|tempeh|seitan|jackfruit|falafel|impossible|beyond|gardein|plant[- ](forward|based|powered)|"
                      r"lentils?|chickpeas?|garbanzo|dal|daal|paneer|eggs?|scramble|omelet(te)?|frittata|quiche|"
                      r"shakshuka|huevos?|hot dog|corn dogs?|veggie dog|kalua|kahlua|al pastor|hongos|portobello|"
                      r"king oyster|oyster mushroom|picadillo|giniling|ropa vieja|souvlaki|gyro|kebab|kabob|lomo saltado|"
                      r"katsu|schnitzel|teriyaki|adobo|sinigang|maafe|posole|pozole|chicharr[oó]n|loco moco|poke|"
                      r"bulgogi|gy[uū]don|bibimbap|yakamein|char siu|buffalo cauliflower|ragout|gigante beans)\b",
     'protein-centred dish (animal or plant protein named)'),
    ('X04', 'dessert', r"\b(cake|cakes|cookie|cookies|brownie|brownies|pie|ice cream|sundae|pudding|panna cotta|cobbler|crisp|"
                       r"tart|churros?|donuts?|doughnuts?|cupcakes?|mousse|cheesecake|blondies?|parfait|gelato|"
                       r"sorbet|flan|tiramisu|macarons?|mochi)\b",
     'desserts'),
    ('X08', 'condiment', r"(salsa|pickles|seasoning|vinaigrette|hummus|guacamole|pesto|marinara|alfredo|ketchup|mustard|mayo|"
                         r"jam|beurre blanc|chimichurri|tzatziki|kimchi|cheese curds|sour cream|queso|nuoc cham|chow chow|"
                         r"pico de gallo|au jus|crema|stuffing|dressing)$|^pickled |^(creamy pesto|creamy marinara)$",
     'remaining condiment names (unless a pasta dish, caught by the exclusion below)'),
    ('E02', 'entree', r"\b(curry|curried|stew|chili|tagine|rag[uù]|vindaloo|masala|korma|tikka|saag|aloo|biriyani|biryani|"
                      r"jhalfrezi|jalfrezi|burritos?|tacos?|tostadas?|enchiladas?|quesadillas?|fajitas?|chilaquiles|tamales?|"
                      r"rellenos|sandwich|wrap|bowl|pizza|calzone|lasagna|ravioli|tortellini|gnocchi|mac|"
                      r"macaroni & cheese|pasta|spaghetti|linguine|penne|orecchiette|"
                      r"fettuccin[ei]|rigatoni|ziti|carbonara|risotto|paella|jambalaya|gumbo|etouffee|étouffée|poutine|"
                      r"chow mein|lo mein|yakisoba|pad thai|japchae|pancit|ramen|pho|dan dan|udon|noodles with|"
                      r"hong kong noodles|singaporean noodles|stir[- ]fry|tteokbokki|dim sum|pot stickers|"
                      r"fried rice|jollof|congri|hoppin|red beans and rice|ratatouille|caponata|cassoulet|moussaka|"
                      r"pancakes?|waffles?|crepes?|hash|strata|benedict|stuffed peppers|lumpia|samosas?|"
                      r"dumplings?|potstickers?|bao|empanadas?|pupusas?|arepas?|"
                      r"pierogi|casserole|bake|ratsherrenpfanne|tinga|mapo|plate)\b",
     'composed main-dish form (curry, taco, pasta dish, noodles, pancakes, ...)'),
    ('S99', 'side', r".*", 'everything else: vegetable, rice, potato, bean and grain sides, salads'),
]

# A condiment-rule hit is ignored (the name falls through to E02 or S99) when the name is a pasta
# dish, so that "Pasta Marinara" is an entree and "Marinara" a condiment.
PASTA_DISH = (r"^(baked |gluten-free |cajun garlic butter |garlic herb )?(pasta|spaghetti|linguine|penne|fettuccin)"
              r"|ravioli|tortellini|gnocchi|orecchiette|chilaquiles")

_COMPILED_RULES = [(rule_id, role, re.compile(pattern)) for rule_id, role, pattern, _reason in RULES]


def role_of(dish_key: str, placeholder: bool = False) -> tuple[str, str]:
    """(rule_id, role) of one dish name, by the first matching rule. A placeholder name
    ("Chef's Choice ...", `is_placeholder` on the v1 tables) is role 'placeholder' whatever it says."""
    if placeholder:
        return "P00", "placeholder"
    name = (dish_key or "").strip().lower()
    # Hall and diet suffixes such as "(Branner)" or "(V)" say nothing about the dish's role.
    name = re.sub(r"\s*\((branner|gf|v|vg|vegan)\)$", "", name)
    for rule_id, role, pattern in _COMPILED_RULES:
        if pattern.search(name):
            if role == "condiment" and re.search(PASTA_DISH, name):
                continue
            return rule_id, role
    return "S99", "side"


def add_roles(rows: pd.DataFrame) -> pd.DataFrame:
    """Add rule_id and role to rows of the menu view (needs dish_key and is_placeholder)."""
    roles = [role_of(key, placeholder) for key, placeholder in zip(rows["dish_key"], rows["is_placeholder"])]
    rows["rule_id"] = [rule_id for rule_id, _role in roles]
    rows["role"] = [role for _rule_id, role in roles]
    return rows


# ---------------------------------------------------------------------------------------------
# Restriction flags
# ---------------------------------------------------------------------------------------------
TOP9 = ["MILK", "EGG", "WHEAT", "SOY", "PEANUTS", "TREENUTS", "FISH", "SHELLFISH", "SESAME"]


def is_true(tags: pd.Series) -> pd.Series:
    """True where a tag is true; False where it is false OR missing.

    The tag columns arrive as pandas nullable booleans, on which `tags == True` is <NA> (not
    False) for a missing tag, and .mean() and .sum() then skip that row silently. Every "share of
    rows tagged ..." in this folder goes through this function so that a missing tag counts as
    "not tagged", in the denominator.
    """
    return tags.eq(True).fillna(False).astype(bool)


def is_false(tags: pd.Series) -> pd.Series:
    """True where a tag is explicitly false; False where it is true or missing."""
    return tags.eq(False).fillna(False).astype(bool)


def contains_code(code_lists: pd.Series, code: str) -> pd.Series:
    """True where a row's list of allergen codes includes `code`.

    On the v1 tables allergens are lists: [] = none declared, missing = the source has no allergen
    field. A missing list counts as "does not contain", as the old scripts did with empty text;
    every official fall 2026 row has the field, so this matters only for other sources.
    """
    return code_lists.map(lambda codes: codes is not None and not isinstance(codes, float) and code in list(codes))


def add_flags(rows: pd.DataFrame) -> pd.DataFrame:
    """One True/False column per restriction: what a student filtering the menu would see.

    Diet flags are the published tags (is_vegan, ...), not the pipeline's own labels, because the
    question is what the menu offers by its own labels. A tag that is not true is read as "no"; that
    is right only where diet_tag_coverage is 'explicit', which holds for every official-site source
    these scripts read (not for Stanfood or kevintran). The allergen flags use the declared codes.
    """
    for code in TOP9 + ["COCONUT"]:
        rows["has_" + code.lower()] = contains_code(rows["allergens"], code)
        rows["trace_" + code.lower()] = contains_code(rows["trace_allergens"], code)
    rows["vegan"] = is_true(rows["is_vegan"])
    rows["vegetarian"] = is_true(rows["is_vegetarian"]) | is_true(rows["is_vegan"])
    rows["gluten_free"] = is_true(rows["is_gluten_free"])
    rows["halal"] = is_true(rows["is_halal"])
    rows["dairy_free"] = ~rows["has_milk"]
    rows["egg_free"] = ~rows["has_egg"]
    rows["nut_free"] = ~(rows["has_peanuts"] | rows["has_treenuts"])
    rows["nut_free_strict"] = rows["nut_free"] & ~(rows["trace_peanuts"] | rows["trace_treenuts"])
    rows["soy_free"] = ~rows["has_soy"]
    rows["sesame_free"] = ~rows["has_sesame"]
    rows["seafood_free"] = ~(rows["has_fish"] | rows["has_shellfish"])
    rows["wheat_free"] = ~rows["has_wheat"]
    rows["top9_free"] = ~rows[["has_" + code.lower() for code in TOP9]].any(axis=1)
    rows["top9_free_strict"] = rows["top9_free"] & ~rows[["trace_" + code.lower() for code in TOP9]].any(axis=1)
    # "Ingredient-checked" vegan: tagged vegan, and the label built from the row's ingredient lists
    # and allergen codes alone (det_vegan, which never looks at the tag) does not say "no". The old
    # table used its rule classifier (inferred_vegan) here.
    rows["vegan_verified"] = rows["vegan"] & rows["det_vegan"].fillna("unknown").ne("no")
    return rows


# ---------------------------------------------------------------------------------------------
# Standing staples
# ---------------------------------------------------------------------------------------------
# An entree listed at STANDING_SHARE or more of a hall and meal's services in the rows given is a
# "standing staple" (Pasta Marinara, Grilled Chicken, Scrambled Eggs), counted apart from the
# "rotating" entrees. This is the experiment's own rule, not v1's is_always_on (at least half of a
# hall, term and meal's services): 02b_robustness.py varies the threshold, and the per-meal counts
# were defined with 30%.
STANDING_SHARE = 0.30


def mark_standing(rows: pd.DataFrame, share: float = STANDING_SHARE) -> pd.DataFrame:
    """Add `standing` (bool) and `entree_kind` ('standing' / 'rotating' / 'not_entree').

    Shares are taken over all the rows passed in, per hall and meal, counting services by date.
    """
    entrees = rows[rows["role"] == "entree"]
    services_per_hall_meal = rows.groupby(["hall", "meal"])["date"].nunique().rename("n_services")
    listed = entrees.groupby(["hall", "meal", "dish_key"])["date"].nunique().rename("n_listed").reset_index()
    listed = listed.merge(services_per_hall_meal.reset_index(), on=["hall", "meal"])
    listed["standing"] = listed["n_listed"] / listed["n_services"] >= share
    rows = rows.drop(columns=["standing", "entree_kind"], errors="ignore")
    rows = rows.merge(listed[["hall", "meal", "dish_key", "standing"]], on=["hall", "meal", "dish_key"], how="left")
    rows["standing"] = rows["standing"].fillna(False).astype(bool)
    rows["entree_kind"] = "not_entree"
    rows.loc[(rows["role"] == "entree") & rows["standing"], "entree_kind"] = "standing"
    rows.loc[(rows["role"] == "entree") & ~rows["standing"], "entree_kind"] = "rotating"
    return rows


# ---------------------------------------------------------------------------------------------
# Restriction combinations
# ---------------------------------------------------------------------------------------------
COMBOS = {
    "any": "No restriction",
    "vegetarian": "Vegetarian",
    "vegan": "Vegan",
    "vegan_verified": "Vegan (ingredient-checked)",
    "gluten_free": "Gluten-free",
    "dairy_free": "Dairy-free",
    "gf_df": "Gluten-free + dairy-free",
    "vegan_gf": "Vegan + gluten-free",
    "vegan_nutfree": "Vegan + nut-free",
    "vegan_soyfree": "Vegan + soy-free",
    "vegan_gf_soyfree": "Vegan + GF + soy-free",
    "veg_eggfree": "Vegetarian + egg-free",
    "gf_df_eggfree": "GF + dairy-free + egg-free",
    "egg_free": "Egg-free",
    "nut_free": "Nut-free (declared)",
    "nut_free_strict": "Nut-free incl. shared equipment",
    "soy_free": "Soy-free",
    "sesame_free": "Sesame-free",
    "seafood_free": "Fish & shellfish-free",
    "wheat_free": "Wheat-free (allergen)",
    "top9_free": "Free of all top-9 allergens",
    "top9_free_strict": "Top-9-free incl. shared equipment",
    "halal": "Halal (tag; while it was published)",
    "halal_gf": "Halal + gluten-free (while the tag was published)",
}
HALAL_COMBOS = ["halal", "halal_gf"]


def add_combos(rows: pd.DataFrame) -> pd.DataFrame:
    """The combined restrictions of COMBOS (needs add_flags first)."""
    rows["gf_df"] = rows["gluten_free"] & rows["dairy_free"]
    rows["vegan_gf"] = rows["vegan"] & rows["gluten_free"]
    rows["vegan_nutfree"] = rows["vegan"] & rows["nut_free"]
    rows["veg_eggfree"] = rows["vegetarian"] & rows["egg_free"]
    rows["halal_gf"] = rows["halal"] & rows["gluten_free"]
    rows["gf_df_eggfree"] = rows["gf_df"] & rows["egg_free"]
    rows["vegan_soyfree"] = rows["vegan"] & rows["soy_free"]
    rows["vegan_gf_soyfree"] = rows["vegan_gf"] & rows["soy_free"]
    rows["any"] = True
    return rows


def official_2026_rows() -> pd.DataFrame:
    """Official fall 2026 rows in the default scope (placeholders kept, as role 'placeholder'), with
    roles, restriction flags, standing staples, combinations, and two service facts:

      in_break    the date is in BREAK (Thanksgiving week)
      halal_era   the official site published the halal tag that day. The pipeline sets is_halal
                  to missing on every row of a day on which no dish carried it (it stopped on
                  2026-10-20), so a day is in the era if any of its rows has a value.
    """
    rows = menu(f"in_default_scope AND {OFFICIAL_2026}")
    rows = mark_standing(add_flags(add_roles(rows)))
    rows = add_combos(rows)
    rows["date"] = rows["dt"].dt.strftime("%Y-%m-%d")  # text dates, so they sort and compare as in the old scripts
    rows["in_break"] = rows["date"].between(*BREAK)
    rows["halal_era"] = rows.groupby("date")["is_halal"].transform(lambda tags: tags.notna().any()).astype(bool)
    return rows


SERVICE_KEYS = ["date", "weekday", "hall", "meal", "in_break", "halal_era"]


def service_counts(rows: pd.DataFrame) -> pd.DataFrame:
    """One row per service (date x hall x meal) of rows from official_2026_rows():

      n_items, n_entree, n_rotating         non-placeholder items, entrees, rotating entrees
      rot_<combo>, all_<combo>, items_<combo>
                                            how many rotating entrees / entrees of any kind / items
                                            the restriction leaves. Halal counts are missing (NaN)
                                            outside the halal era.
    """
    items = rows[rows["role"] != "placeholder"]
    entrees = rows[rows["role"] == "entree"]
    rotating = rows[rows["entree_kind"] == "rotating"]
    services = items.groupby(SERVICE_KEYS).size().rename("n_items").to_frame()
    services["n_entree"] = entrees.groupby(SERVICE_KEYS).size()
    services["n_rotating"] = rotating.groupby(SERVICE_KEYS).size()
    for combo in COMBOS:
        services["rot_" + combo] = rotating.groupby(SERVICE_KEYS)[combo].sum()
        services["all_" + combo] = entrees.groupby(SERVICE_KEYS)[combo].sum()
        services["items_" + combo] = items.groupby(SERVICE_KEYS)[combo].sum()
    services = services.fillna(0).reset_index()
    for combo in HALAL_COMBOS:
        for prefix in ["rot_", "all_", "items_"]:
            services.loc[~services["halal_era"], prefix + combo] = float("nan")
    return services


def tag_dictionary(rows: pd.DataFrame, tag_column: str = "is_vegan") -> pd.Series:
    """A fixed label per dish name, for trends that must not depend on which source a row came
    from: 1.0 if the official rows (tier 1 or 2) among `rows` that state the tag mostly say true,
    else 0.0. Only rows whose tag is explicit (diet_tag_coverage) count. Map it onto dish_key; a
    name no official source tagged gets NaN."""
    stated = rows[rows["source_tier"].isin([1, 2]) & (rows["diet_tag_coverage"] == "explicit") & rows[tag_column].notna()]
    share_true = stated[tag_column].astype(float).groupby(stated["dish_key"]).mean()
    return (share_true >= 0.5).astype(float)


def label_without_tags(rows: pd.DataFrame, diet: str = "vegan") -> pd.Series:
    """The pipeline's final label as a number (yes = 1.0, no = 0.0), but only where it does not
    rest on a published tag; NaN otherwise (and for varies / unknown).

    For trends across sources, where the question is whether a source's own tagging moves the
    numbers. final_<diet> comes from, in order: the owner's decision, the ingredient lists and
    allergen codes, a review of the dish written without seeing the tags, and only last the
    published tag (basis 'published_tag'), which can be a Stanfood tag. Those last rows are left
    out. det_<diet> alone is not used: it is 'unknown' for about half of the tagged-vegan
    entrees (a term it cannot classify), so its yes/no share leans towards 'no'.
    """
    usable = rows[f"final_{diet}_basis"].fillna("none").ne("published_tag")
    return rows[f"final_{diet}"].map({"yes": 1.0, "no": 0.0}).where(usable)


def codes_text(code_lists: pd.Series) -> pd.Series:
    """Allergen lists as 'EGG;MILK' text for CSV output and printing ('' = none, missing kept missing)."""
    return code_lists.map(lambda codes: None if codes is None or isinstance(codes, float) else ";".join(codes))
