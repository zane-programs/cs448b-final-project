"""Helpers shared by the ingredient experiments (see README.md in this folder).

What is here, in the order a script uses it:

    ERA_OF_SOURCE, ERAS        which source belongs to which period ("era") of ingredient data
    OUT, TABLES, CHART_DATA    output folders, all below data/build/experiments/ingredients/
    load_versions, load_terms  the two tables build_tables.py writes (run it first)
    term_categories            what each ingredient term contains, from the pipeline's diet_terms.csv
    fold                       the experiment's spelling fold for a term ("Onions" -> "onion")
    has_two_part_allergen_note a string with a note like "( soy , wheat )" (see the comment at fold)
    sub_lists                  every bracketed sub-list of an ingredient string, at any depth
    FAMILIES, families_of      the experiment's own ingredient families (seed oil, sweetener, ...)
    DISH_TYPES, dish_type      the experiment's own dish types, from the dish name

Ported from analysis/ingredients/common.py and analysis/ingredients/ingparse.py (old table).
The old folder had its own parser (ingparse.py). It is gone: the ingredients of a version are
now the v1 leaf terms in `diet_lists.terms` (tools/pipeline/diet.py, `leaf_terms`). Two pieces of
the old parser are kept because the experiments depend on them and v1 does not do them:
- `fold` (the old `canon`): singular forms and a few spelling synonyms, so that "onions" and
  "onion" count as one ingredient. The family regexes below were written for that form.
- `sub_lists`: the old parser kept the tree of an ingredient string; v1's terms keep only the
  leaves. The oyster-sauce check in hidden_animal.py needs to know what is inside a bracket, so
  `sub_lists` walks the brackets with v1's own splitting functions.
"""
from experiments.shared import connect, menu, out_dir, extra_input  # noqa: F401  (re-exported for the scripts)

import re
import unicodedata

import pandas as pd

from pipeline.common import build_dir
from pipeline.diet import bracket_contents, split_top

# ---- eras ------------------------------------------------------------------------------------
# Ingredient strings come from three periods, each with its own sources. A comparison across
# eras is also a comparison across sources; the scripts say so where it matters.
#   entree      entree.today, Arrillaga only, 2022-05 to 2024-12 (one source)
#   scrape2025  short scrapes of the official site in 2025 (flammingfrost, kevintran, deanbarrow).
#               The old era also had maleeka (one week of November 2025), which is not in v1.
#   official26  the official site from 2026-09-15, all halls (neilmin, then this project's collector)
# Stanfood rows have no ingredients, so they belong to no era.
ERA_OF_SOURCE = {
    "entree_today": "entree",
    "flammingfrost": "scrape2025",
    "kevintran": "scrape2025",
    "deanbarrow": "scrape2025",
    "neilmin": "official26",
    "collector": "official26",
}
ERAS = ["entree", "scrape2025", "official26"]
OFFICIAL_2026 = ["neilmin", "collector"]

# ---- output folders --------------------------------------------------------------------------
OUT = out_dir("ingredients")                      # results and logs of each script
TABLES = out_dir("ingredients", "tables")         # the intermediate tables of build_tables.py
CHART_DATA = out_dir("ingredients", "chart_data") # the tables the old scripts called chart-ready


def load_versions() -> pd.DataFrame:
    """One row per recipe version (era, dish, recipe code, ingredient string). See build_tables.py."""
    path = TABLES / "versions.parquet"
    if not path.exists():
        raise SystemExit("run tools/experiments/ingredients/build_tables.py first")
    return pd.read_parquet(path)


def load_terms() -> pd.DataFrame:
    """One row per leaf term of a version, in order (version_id, position, term, folded)."""
    path = TABLES / "version_terms.parquet"
    if not path.exists():
        raise SystemExit("run tools/experiments/ingredients/build_tables.py first")
    return pd.read_parquet(path)


def term_categories() -> pd.DataFrame:
    """What each ingredient term contains, as the diet stage of the pipeline decided it.

    One row per term in data/build/diet_terms.csv, with `contains` and `may_contain` as Python
    lists of animal-source categories (data/annotations/diet/categories.csv). The decision was
    made by a lookup in Open Food Facts, a model or a person; `method` says which.
    """
    path = build_dir() / "diet_terms.csv"
    if not path.exists():
        raise SystemExit(f"{path} is missing: run `just data-build` first")
    terms = pd.read_csv(path, keep_default_na=False)
    for column in ["contains", "may_contain"]:
        terms[column] = terms[column].map(lambda text: [part for part in text.split(";") if part])
    return terms[["term", "method", "is_ingredient", "contains", "may_contain"]]


# ---- the spelling fold (ported from the old parser's canon) ------------------------------------
# From 2026-11-06 the collector's strings carry allergen notes in brackets: "tofu ( soy )". v1
# keeps a one-part bracket inside the term, as a qualifier, so the term is "tofu ( soy )". The fold
# removes such a bracket when every word in it is an allergen word, so that "tofu ( soy )" and
# "tofu" count as one ingredient. (A two-part note such as "( soy , wheat )" is read by v1 as a
# sub-list: its head is dropped and "soy" and "wheat" become terms. That is in diet_lists.terms
# and cannot be undone here; the README counts how many lists it affects.)
ALLERGEN_WORDS = {"milk", "egg", "eggs", "wheat", "soy", "fish", "shellfish", "tree nuts", "tree nut", "peanut",
                  "peanuts", "sesame", "gluten", "coconut", "crustacean shellfish"}
ALLERGEN_NOTE = re.compile(r"\s*[(\[]\s*([^()\[\]]*?)\s*[)\]]")

# Words whose plural is formed in a way the simple rules below get wrong.
PLURALS_ENDING_IN_IES = {"cookies", "brownies", "pies", "veggies", "smoothies", "calories", "frites"}

# A few spellings of the same ingredient, folded to one name. Kept from the old parser.
SYNONYMS = [
    (re.compile(r"^(?:canola ?(?:/|and|or)? ?olive|olive ?(?:/|and|or)? ?canola)(?: blend)?(?: oil)?(?: blend)?(?: oil)?$"),
     "canola/olive oil blend"),
    (re.compile(r"^olive canola blend oil$"), "canola/olive oil blend"),
    (re.compile(r"^(?:ground )?black pepper(?: ground)?$|^black ground pepper$"), "black pepper"),
    (re.compile(r"^garlic,? (?:minced|chopped|fresh)$|^(?:fresh|minced|chopped) garlic$"), "garlic"),
    (re.compile(r"^(?:yellow|white|red|diced|sliced|chopped|fresh) onion$"), "onion"),
    (re.compile(r"^(?:all purpose|ap) flour$|^flour, all purpose$"), "all purpose flour"),
    (re.compile(r"^natural flavoring$|^natural flavor(?:ing)?s?$"), "natural flavor"),
    (re.compile(r"^filtered water$"), "water"),
]
# Note: with '/' dropped, the family patterns below that contain '/' ("canola/olive") only ever
# match the synonym "canola/olive oil blend". That was so in the old script as well.


def singular(word: str) -> str:
    """A rough singular of one lower-case word: onions -> onion, berries -> berry, dishes -> dish."""
    if len(word) <= 3 or word.isdigit():
        return word
    if word in PLURALS_ENDING_IN_IES:
        return word[:-1]
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("oes"):
        return word[:-2]
    if word.endswith(("ches", "shes", "xes", "sses")):
        return word[:-2]
    if word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    return word


def has_two_part_allergen_note(ingredients: str) -> bool:
    """True if the string has a note like '( soy , wheat )', which v1 reads as a sub-list."""
    for item in split_top(ingredients):
        for inside in bracket_contents(item):
            parts = [part.strip().lower() for part in split_top(inside)]
            if len(parts) >= 2 and all(part in ALLERGEN_WORDS for part in parts):
                return True
    return False


def drop_allergen_notes(term: str) -> str:
    """'tofu ( soy )' -> 'tofu'; a bracket that holds anything but allergen words is kept."""
    def replace(match):
        words = [word.strip().lower() for word in match.group(1).split(",")]
        return "" if words and all(word in ALLERGEN_WORDS for word in words) else match.group(0)
    return ALLERGEN_NOTE.sub(replace, term).strip()


# Halal markers inside a term ("[ HALAL ] chicken", "pork (not halal)") are not part of the
# ingredient; the old parser removed them too. halal_marker.py reads them from the raw string.
HALAL_MARKER = re.compile(r"\[\s*halal\s*\]|[(\[]\s*(?:non|not)[- ]halal\s*[)\]]", re.I)


def fold(term: str) -> str:
    """The form in which the experiments count a v1 term.

    Allergen notes and halal markers removed, accents stripped, '&' spelled out, every other
    character that is not a letter or digit dropped (so "olive/canola" is "olive canola"), each
    word made singular, then the synonyms above. "Yellow Onions" -> "onion".
    """
    text = HALAL_MARKER.sub(" ", drop_allergen_notes(term))
    text = unicodedata.normalize("NFKD", text).lower()
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.replace("&", " and ")
    folded = " ".join(singular(word) for word in re.findall(r"[a-z0-9]+", text))
    for pattern, replacement in SYNONYMS:
        if pattern.match(folded):
            return replacement
    return folded


# ---- the bracket structure of a string -------------------------------------------------------

def sub_lists(ingredients: str, min_parts: int = 2):
    """Yield (head, parts) for every item of the string that has a bracketed sub-list, at any depth.

    'stir fry sauce (oyster sauce (water, oyster extract), tamari)' yields
        ('stir fry sauce', ['oyster sauce (water, oyster extract)', 'tamari'])
        ('oyster sauce', ['water', 'oyster extract'])
    By default a bracket needs two or more parts, as in v1's parser, where one part is a
    qualifier ("mayonnaise (vegan)"). min_parts=1 also yields one-part brackets, as the old
    parser did ("oyster sauce (contains oyster extracts)").
    """
    for item in split_top(ingredients):
        head = re.sub(r"[(\[{].*", "", item).strip().lower()
        for inside in bracket_contents(item):
            parts = split_top(inside)
            if len(parts) >= min_parts:
                yield head, [part.lower() for part in parts]
                for part in parts:
                    yield from sub_lists(part, min_parts)


# ---- the experiment's own ingredient families --------------------------------------------------
# (family, group, regex a folded term must match, regex that rules it out or None). These are the
# old script's definitions, kept as they were: the prevalence results are counts of these
# families, so changing a regex would change the result. They match folded terms (see `fold`).
BUTTER_NOT = (r"peanut|nut butter|almond|cashew|sunflower|apple butter|cocoa|shea|bean|butternut|vegan|plant|flavou?r|"
              r"buttermilk|seed butter|cookie butter|soy|butterscotch|butterhead|butter lettuce|earth balance|margarine|"
              r"tahini|substitute|alternative|dairy free|non dairy|buttery|butter cracker|butter cooky|butterfly|allergen free")
FAMILIES = [
    # fats
    ("canola oil (any, incl. blends)", "fat", r"\bcanola\b", None),
    ("canola/olive oil blend", "fat", r"^canola/olive oil blend$", None),
    ("olive oil (any, incl. blends)", "fat", r"\bolive\b.*\boil\b|\boil\b.*\bolive\b|canola/olive", r"olive$"),
    ("extra virgin olive oil", "fat", r"extra virgin olive", None),
    ("soybean oil", "fat", r"\bsoy(?:bean)? oil\b|\bsoybean oil\b", None),
    ("sunflower oil", "fat", r"\bsunflower oil\b|\bsunflower\b$|high oleic sunflower", r"seed$|seed butter"),
    ("palm oil", "fat", r"\bpalm (?:fruit |kernel )?oil\b|\bpalm\b$", None),
    ("cottonseed oil", "fat", r"cottonseed", None),
    ("corn oil", "fat", r"\bcorn oil\b", None),
    ("coconut oil", "fat", r"\bcoconut oil\b", None),
    ("sesame oil", "fat", r"\bsesame (?:seed )?oil\b", None),
    ("generic 'vegetable oil'", "fat", r"^vegetable oil|\bvegetable oil\b|^oil$|^frying oil|^fry oil", None),
    ("butter", "fat", r"\bbutter\b", BUTTER_NOT),
    ("ghee", "fat", r"\bghee\b", None),
    ("lard", "fat", r"\blard\b", None),
    ("margarine / vegan butter", "fat", r"margarine|vegan butter|plant butter|earth balance|buttery spread", None),
    # the "seed oil" umbrella
    ("any 'seed oil' (canola/soy/sunflower/cottonseed/corn/safflower/grapeseed/rice bran/vegetable)", "fat_umbrella",
     r"\bcanola\b|\bsoy(?:bean)? oil\b|sunflower oil|cottonseed|\bcorn oil\b|safflower|grapeseed|rice bran oil|"
     r"vegetable oil|^oil$", None),
    # sweeteners
    ("sugar (any 'sugar' word)", "sweetener", r"\bsugar\b", r"sugar snap|no sugar|sugar free|sugar cookie dough$"),
    ("cane sugar", "sweetener", r"\bcane sugar\b|\bcane juice\b|evaporated cane", None),
    ("brown sugar", "sweetener", r"\bbrown sugar\b", None),
    ("honey", "sweetener", r"\bhoney\b", r"honeydew|honeycrisp|honey crisp|vegan honey|bee free"),
    ("corn syrup (incl. HFCS)", "sweetener", r"\bcorn syrup\b", None),
    ("high fructose corn syrup", "sweetener", r"high fructose", None),
    ("dextrose", "sweetener", r"\bdextrose\b", None),
    ("maple syrup", "sweetener", r"\bmaple\b", r"maple flavou?r"),
    ("agave", "sweetener", r"\bagave\b", None),
    ("molasses", "sweetener", r"\bmolasse?s?\b", None),
    ("any added sweetener", "sweetener_umbrella",
     r"\bsugar\b|\bhoney\b|corn syrup|dextrose|\bmaple syrup\b|\bagave\b|molasse|tapioca syrup|rice syrup|"
     r"invert syrup|fructose|maltodextrin|glucose|sucrose|\bsyrup\b", r"sugar snap|no sugar|sugar free|honeydew"),
    # flavour bases and umami
    ("'soup base' / bouillon (any)", "flavor_base", r"\bbase\b|bouillon", r"pizza base|base sauce|cream base|tea base|"
     r"smoothie base|acai base|dough base|crust"),
    ("vegetable soup base", "flavor_base", r"vegetable (?:soup )?base|veg(?:etable)? base", None),
    ("chicken base", "flavor_base", r"chicken (?:soup |flavou?r(?:ed)? )?base|chicken bouillon", r"no chicken|chicken style|vegan|chickn"),
    ("beef base", "flavor_base", r"beef (?:soup |flavou?r(?:ed)? )?base|beef bouillon", r"style|vegan|no beef"),
    ("'natural flavor(s)'", "flavor_base", r"natural (?:and artificial )?flavou?r|natural smoke flavou?r", None),
    ("'artificial flavor(s)'", "flavor_base", r"artificial (?:\w+ )?flavou?r|natural and artificial", None),
    ("MSG (monosodium glutamate)", "flavor_base", r"monosodium glutamate|\bmsg\b", r"no msg|msg free|without msg"),
    ("yeast extract / autolyzed yeast", "flavor_base", r"yeast extract|autolyzed yeast", None),
    ("hydrolyzed protein", "flavor_base", r"hydrolyzed", None),
    ("disodium inosinate/guanylate", "flavor_base", r"inosinate|guanylate", None),
    ("'mushroom seasoning'", "flavor_base", r"^mushroom seasoning", None),
    # salt
    ("salt (any)", "salt", r"\bsalt\b", r"salted? (?:cod|fish|egg|pork)|saltine|salt pork"),
    ("kosher salt", "salt", r"kosher salt", None),
    ("sea salt", "salt", r"sea salt", None),
    # additives
    ("xanthan gum", "additive", r"xanthan", None),
    ("carrageenan", "additive", r"carrageenan", None),
    ("mono/diglycerides", "additive", r"monoglyceride|diglyceride|mono and diglyceride", None),
    ("caramel color", "additive", r"caramel colou?r", None),
    ("modified food starch", "additive", r"modified (?:food |corn |potato |tapioca )?starch", None),
    ("citric acid", "additive", r"citric acid", None),
    ("sodium benzoate / potassium sorbate", "additive", r"benzoate|sorbate", None),
    ("artificial dyes (Red 40, Yellow 5/6, Blue 1)", "additive", r"\bred 40\b|\bred no 40\b|\byellow [56]\b|\byellow no [56]\b|"
     r"\bblue 1\b|\bblue no 1\b|red 3\b|fd and c|fd&c|\blake\b", None),
    # aromatics and other everyday ingredients
    ("garlic (any form)", "aromatic", r"\bgarlic\b", None),
    ("onion (any form)", "aromatic", r"\bonion\b", None),
    ("black pepper / 'pepper'", "aromatic", r"^(?:ground |cracked )?(?:black )?pepper$|black pepper", None),
    ("ginger", "aromatic", r"\bginger\b", r"gingerbread|ginger ale|ginger snap"),
    ("cilantro", "aromatic", r"\bcilantro\b", None),
    ("lemon juice", "aromatic", r"lemon juice", None),
    ("tamari / soy sauce", "aromatic", r"\btamari\b|soy sauce", None),
    ("water", "other", r"^water$", None),
]
FAMILY_PATTERNS = [(family, group, re.compile(include), re.compile(exclude) if exclude else None)
                   for family, group, include, exclude in FAMILIES]


def families_of(folded_term: str) -> list[tuple[str, str]]:
    """The (family, group) pairs a folded term belongs to; often none, sometimes several."""
    found = []
    for family, group, include, exclude in FAMILY_PATTERNS:
        if include.search(folded_term) and not (exclude and exclude.search(folded_term)):
            found.append((family, group))
    return found


def family_table(folded_terms) -> pd.DataFrame:
    """One row per (folded term, family, group) for the given terms."""
    rows = [(term, family, group) for term in set(folded_terms) for family, group in families_of(term)]
    return pd.DataFrame(rows, columns=["folded", "family", "group"])


# ---- the experiment's own dish types ---------------------------------------------------------
# From the dish name, first match wins. The old script's definition, kept as it was.
DISH_TYPES = [
    ("dessert", r"cake|cookie|brownie|\bpie\b|pudding|cobbler|crisp\b|crumble|tart\b|cupcake|muffin|scone|donut|"
     r"doughnut|blondie|churro|bread pudding|cheesecake|panna cotta|mousse|ice cream|sorbet|gelato|lemon bars?|"
     r"dessert|sweet roll|cinnamon roll|danish|croissant|macaron|tiramisu|flan|baklava|mochi"),
    ("breakfast", r"pancake|waffle|french toast|oatmeal|\boats?\b|granola|scramble|scrambled|omelet|frittata|"
     r"hash brown|breakfast|\beggs?\b|bacon|sausage link|grits|congee|chilaquiles|shakshuka|biscuit|bagel"),
    ("soup", r"soup|chowder|bisque|stew|chili\b|pozole|posole|pho\b|ramen|gumbo|dal\b|dahl|potage|caldo"),
    ("salad/cold", r"salad|slaw|hummus|dip\b|salsa|tzatziki|raita|pickle|kimchi|guacamole"),
    ("sauce/condiment", r"sauce|dressing|gravy|aioli|vinaigrette|chutney|relish|syrup|jam\b|butter$|spread|pesto|"
     r"condiment|topping|crema|mayo|ketchup"),
    ("bread/grain side", r"\brice\b|pilaf|quinoa|couscous|farro|bulgur|grain|polenta|bread|roll\b|tortilla|naan|pita|"
     r"focaccia|pasta|noodle|orzo|lo mein"),
    ("animal-protein entree", r"chicken|beef|pork|turkey|lamb|salmon|fish|cod|pollock|tilapia|shrimp|tuna|steak|"
     r"brisket|carnitas|bulgogi|meatball|sausage|ham\b|bacon|duck|crab|mahi|halibut|trout|catfish|barramundi|"
     r"gyro|al pastor|birria|tikka|rockfish|scallop|mussel|clam|calamari|squid|octopus|chorizo|prosciutto|veal|goat\b"),
    ("plant-protein entree", r"tofu|tempeh|seitan|beyond|impossible|lentil|chickpea|falafel|bean|jackfruit|"
     r"chick'?n|plant based|vegan|edamame"),
    ("vegetable side", r"broccoli|carrot|green bean|spinach|kale|cauliflower|zucchini|squash|brussels|asparagus|"
     r"potato|yam|vegetable|veggie|corn\b|bok choy|cabbage|eggplant|mushroom|pepper|beet|greens|chard|okra|peas\b|"
     r"succotash|ratatouille|fries|tots"),
]
DISH_TYPE_PATTERNS = [(dish_type_name, re.compile(pattern, re.I)) for dish_type_name, pattern in DISH_TYPES]


def dish_type(name: str) -> str:
    lowered = str(name).lower()
    for dish_type_name, pattern in DISH_TYPE_PATTERNS:
        if pattern.search(lowered):
            return dish_type_name
    return "other"


def show_all():
    """Wide, long pandas printing for the logs."""
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 40)
    pd.set_option("display.max_colwidth", 90)
    pd.set_option("display.max_rows", 500)
