"""Stage 7: public/data/all_dishes.csv, one row per dish listed at one date, hall and meal.

The file is described for its readers in docs/all-dishes-csv.md: every column, the missing-data
marker and how each inferred value is made. This module is the rules themselves, top to bottom:

    1. the two annotation tables it reads (term_facts, dish_facts) and their vocabularies
    2. an ingredient list: is it usable, and what do its terms say together
    3. one menu row -> one CSV row
    4. the worklists (what is still to annotate) and the stage's run()

    uv run tools/pipeline/all_dishes.py           write the file
    uv run tools/pipeline/build.py --check        also fails if the file on disk differs

Reads   the build tables through common.connect() (the `menu` view, `dishes`, `diet_dishes`,
        `diet_lists`), data/build/diet_terms.csv, data/annotations/diet/term_facts.v1.csv and
        dish_facts.v1.csv
Writes  public/data/all_dishes.csv, the same bytes compressed as public/data/all_dishes.csv.gz
        (the copy the deployed site serves: see compressed() below),
        data/build/worklists/term_facts.todo.jsonl and dish_facts.todo.jsonl

No model is called here and nothing uses the network. The judgements were made once, by models
and reviewed by other models (tools/pipeline/README.md, "Dish facts"), and are stored in the two
annotation tables. With those tables empty the stage still runs: every value that needs them is
the missing-data marker, and the worklists list everything.
"""
import csv
import gzip
import io
import json
import re
import sys

from pipeline import common, diet, export

# The one marker for "this value is not available for this row". It is not false, not zero and
# not an empty list: the source did not publish the value, or nothing we have can settle it.
# Short on purpose (the file has several hundred thousand of them).
MISSING = "__ZMD"

COLUMNS = ["date", "meal", "dining_hall", "dish_name", "ingredients",
           "labeled_veg", "labeled_vgn", "labeled_glf", "labeled_hal", "source",
           "data_via", "recipe_code", "service_trusted", "labeled_allergens",
           "inferred_veg", "inferred_vgn", "inferred_glf", "inferred_hal", "inferred_allergens",
           "inferred_meat", "inferred_animal_products", "inferred_pork", "inferred_root", "inferred_alcohol",
           "inference_basis"]

# `source` says where a menu was published; `data_via` says whose scrape of the official site it
# was read from (empty for the two sources that are not scrapes of that site).
SOURCES = {"collector": ("rde", "collector"), "neilmin": ("rde", "neilmin"), "flammingfrost": ("rde", "flammingfrost"),
           "kevintran": ("rde", "kevintran"), "deanbarrow": ("rde", "deanbarrow"),
           "entree_today": ("entree-today", ""), "stanfood": ("stanfood", "")}
MEAL_ORDER = ["breakfast", "brunch", "lunch", "dinner"]  # the order of the day, for sorting
NO_INGREDIENT_LISTS = {"stanfood"}  # sources that publish no ingredient lists at all

# ---------------------------------------------------------------------------------------------
# 1. The annotation tables. A new version of a table or prompt is a new file.
#    term_facts: one row per ingredient term (a leaf of diet.leaf_terms).
#    dish_facts: one row per dish, judged from its name and the lists published for it.
# ---------------------------------------------------------------------------------------------
TERM_FACTS = "term_facts.v1.csv"
DISH_FACTS = "dish_facts.v1.csv"
PROVENANCE = ["method", "method_detail", "justification", "date", "reviewed_by"]
FILES = {  # table: (file under data/annotations/diet/, columns, must exist), as diet.FILES
    "term_facts": (TERM_FACTS, ["term", "canonical", "alcohol", "root", "gluten", "allergens", *PROVENANCE], False),
    "dish_facts": (DISH_FACTS, ["dish_key", "pork", "alcohol", "root", "gluten", "allergens", *PROVENANCE], False),
}
# The animal-source categories of the diet stage that make a dish not vegetarian (kind = meat in
# data/annotations/diet/categories.csv; a test checks the two agree).
MEAT = {"beef", "pork", "other_red_meat", "meat_unspecified", "poultry", "fish", "shellfish", "other_animal"}
TERM_VALUES = ["yes", "no", "maybe"]        # what one term says about alcohol, root, gluten
DISH_VALUES = ["yes", "no", "cannot_tell"]  # what a reviewer says about a dish
ALLERGENS = sorted(common.ALLERGEN_CODES)
FACTS = ["alcohol", "root", "gluten"]       # the facts both tables have


def read_table(table: str) -> dict[str, dict]:
    """{key: row} of one annotation table; {} if its file does not exist yet. Stops on a wrong header."""
    file_name, columns, _ = FILES[table]
    path = common.annotations_dir() / "diet" / file_name
    if not path.exists():
        return {}
    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != columns:
            common.fail(f"{path}: columns {reader.fieldnames} differ from {columns}")
        rows = list(reader)
    values = TERM_VALUES if table == "term_facts" else DISH_VALUES
    fact_columns = FACTS if table == "term_facts" else ["pork", *FACTS]
    found = {}
    for row in rows:
        key = row[columns[0]]
        where = f"{file_name}, {columns[0]} {key!r}"
        if key in found:
            common.fail(f"{where}: listed twice")
        for column in fact_columns:
            if row[column] not in values:
                common.fail(f"{where}: {column} is {row[column]!r}, not one of {values}")
        row["allergens"] = [code for code in row["allergens"].split(";") if code]
        if outside := [code for code in row["allergens"] if code not in ALLERGENS]:
            common.fail(f"{where}: allergens outside the vocabulary: {outside}")
        found[key] = row
    return found


# ---------------------------------------------------------------------------------------------
# 2. One ingredient list.
# ---------------------------------------------------------------------------------------------
# A text that is a notice, not a list. "** No Alliums: this includes garlic, onion, ..." would
# otherwise be read as a list of the very things the dish does not have.
# The last alternative is the allergy-friendly station, whose text names an assortment ("sliced
# bread, alternative milk, vegan yogurt, ...") and whose bread is not wheat bread.
NOTICE = re.compile(r"\*\*|\bplease\b|\brefer to\b|\bthis includes\b|\bfree from the top\b|\balternative milk\b", re.I)
RUN_ON_WORDS = 6  # a bracketed item is never named in more words than this, unless commas are missing
NOT_HALAL_MARK = re.compile(r"[(\[{]\s*(non[- ]?halal|not halal)\s*[)\]}]", re.I)
HALAL_MARK = re.compile(r"[(\[{]\s*halal\s*[)\]}]", re.I)


# The allergen notes the kitchen writes inside a list ("soy sauce (soy, wheat)"): each name's code.
NOTE_CODES = {"wheat": "WHEAT", "soy": "SOY", "milk": "MILK", "egg": "EGG", "fish": "FISH", "shellfish": "SHELLFISH",
              "sesame": "SESAME", "treenut": "TREENUTS", "peanut": "PEANUTS", "coconut": "COCONUT"}


def noted_allergens(text: str) -> tuple[set[str], bool]:
    """(allergen codes, whether gluten or wheat is named) in the allergen notes of a list's text."""
    names = {name.lower().replace(" ", "").rstrip("s") for note in diet.ALLERGEN_NOTE.finditer(text)
             for name in re.findall(diet.ALLERGEN_NAME, note.group(), re.I)}
    return {NOTE_CODES[name] for name in names if name in NOTE_CODES}, bool(names & {"wheat", "gluten"})


def brackets_balance(text: str) -> bool:
    depth = 0
    for ch in text:
        if ch in diet.OPENERS:
            depth += 1
        elif ch in diet.CLOSERS:
            depth -= 1
            if depth < 0:
                return False
    return depth == 0


def has_run_on_item(text: str) -> bool:
    """True if an item that has a sub-list is named in more than RUN_ON_WORDS words: the sign of a
    text without commas ("Gluten Free Bread Sliced Turkey Sliced Ham Roasted Vegetables (Eggplant,
    Squash)"), from which only the bracket's contents would be read."""
    for item in diet.split_top(diet.without_notes(text)):
        if any(len(diet.split_top(contents)) >= 2 for contents in diet.bracket_contents(item)):
            name = re.split(r"[(\[{]", item, maxsplit=1)[0]
            if len(name.split()) > RUN_ON_WORDS:
                return True
    return False


def roll_up(values: list[str]) -> str:
    """What a list says about one fact, from what each of its terms says: yes if any term is yes,
    else maybe if any is maybe, else no."""
    return "yes" if "yes" in values else "maybe" if "maybe" in values else "no"


def read_list(text: str, terms: list[str], is_ingredient: dict[str, bool], term_facts: dict[str, dict]) -> dict:
    """One published ingredient list, checked.

    `usable` is False, with the reason in `problem`, if the list fails a check; the `ingredients`
    column is then the missing-data marker and the row's inferred values come from its dish.
    The checks, in order:
      notice       the text is a notice ("Please refer to the chef", "** No Alliums: ...")
      brackets     its brackets do not balance, so sub-lists cannot be told from items
      run_on       its commas are missing, so most of its items would be lost
      unannotated  a term has no row yet in the term tables (only while annotation is unfinished)
      no_items     none of its terms is a food ingredient
    A term that is not an ingredient (a stray note inside a real list) is left out and the list
    stays usable.
    """
    if NOTICE.search(text):
        return {"usable": False, "problem": "notice"}
    if not brackets_balance(text):
        return {"usable": False, "problem": "brackets"}
    if has_run_on_item(text):
        return {"usable": False, "problem": "run_on"}
    if any(term not in is_ingredient or term not in term_facts for term in terms):
        return {"usable": False, "problem": "unannotated"}
    kept = [term_facts[term] for term in terms if is_ingredient[term] and term_facts[term]["canonical"]]
    if not kept:
        return {"usable": False, "problem": "no_items"}
    names = list(dict.fromkeys(fact["canonical"] for fact in kept))  # in list order, each name once
    facts = {fact: roll_up([row[fact] for row in kept]) for fact in FACTS}
    # The kitchen's own notes in the list count too: "(soy, wheat)" after an item is its statement.
    noted_codes, gluten_noted = noted_allergens(text)
    if gluten_noted:
        facts["gluten"] = "yes"
    return {"usable": True, "problem": "", "ingredients": names, **facts,
            "allergens": sorted({code for row in kept for code in row["allergens"]} | noted_codes),
            "says_halal": bool(HALAL_MARK.search(text)), "says_not_halal": bool(NOT_HALAL_MARK.search(text))}


# ---------------------------------------------------------------------------------------------
# 3. One menu row -> one CSV row.
# ---------------------------------------------------------------------------------------------
def text_of(value) -> str:
    """A cell: true / false for a boolean, the marker for None, compact JSON for a list."""
    if value is None:
        return MISSING
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return str(value)


def display_name(name: str) -> str:
    """The dish name with capitals fixed: a name published all in capitals or all in lower case
    ("LOMO DE CERDO ADOBADO", "hot dog") is put in title case. Any other name is left as published."""
    if name == name.upper() or name == name.lower():
        return re.sub(r"[^\W\d_]+('[^\W\d_]+)?", lambda word: word[0].capitalize(), name.lower())
    return name


def label_from(verdict: str, basis: str):
    """True / False / None from the diet stage's final label. A label whose only basis is the
    published tag is None here: an inferred value must not be the published one repeated."""
    if basis == "published_tag":
        return None
    return {"yes": True, "no": False}.get(verdict)


def settle(own: str | None, dish: str | None):
    """Does the row contain it? From the row's own list (yes / no / maybe, or None without a usable
    list) and the review of its dish (yes / no / cannot_tell, or None if not reviewed).

    A "yes" from either side wins, because wrongly saying "free of it" is the worse error. For the
    same reason a "no" needs both sides: the list must not doubt it ("maybe": it has "seasoning",
    "vegetable broth") unless the reviewer rules it out, and the reviewer must not doubt it
    ("cannot_tell": turkey whose list leaves out its flour gravy) even where the list says no."""
    if own == "yes" or dish == "yes":
        return True
    if dish == "no" and own in ("no", "maybe", None):
        return False
    if own == "no" and dish is None:  # a dish nobody reviewed: its list is all there is
        return False
    return None


def csv_row(row: dict, own: dict | None, dish: dict | None) -> list[str]:
    """`row` is one row of ROWS below; `own` its ingredient list as read_list() returns it (None if
    the source published none); `dish` its row of dish_facts (None if the dish is not reviewed)."""
    usable = own is not None and own["usable"]
    weekend_brunch = row["is_weekend"] and row["meal"] in ("Breakfast", "Lunch")
    source, data_via = SOURCES[row["source"]]

    # Labels: what the source published, and nothing else. A dish whose NAME says NOT HALAL is
    # labelled not halal by the hall, whatever the tag field has.
    labeled_hal = row["is_halal"]
    if labeled_hal is None and row["name_marker"] == "not_halal":
        labeled_hal = False

    # Inferred values. Vegetarian and vegan are the diet stage's final labels (tools/pipeline/README.md,
    # "Diet labels"); meat and animal products are the same two judgements stated the other way.
    veg = label_from(row["final_vegetarian"], row["final_vegetarian_basis"])
    vgn = label_from(row["final_vegan"], row["final_vegan_basis"])
    # The diet stage reads every published text as a list. Where this row's text is a notice or
    # names no ingredient ("Please refer to the chef"), a label it took from that text means
    # nothing: only the verdict of the dish's reviewer is kept.
    if own is not None and not usable and own["problem"] in ("notice", "no_items"):
        if row["final_vegetarian_basis"] == "own_list":
            veg = {"yes": True, "no": False}.get(row["review_vegetarian"])
        if row["final_vegan_basis"] == "own_list":
            vgn = {"yes": True, "no": False}.get(row["review_vegan"])
    contains = set(row["det_contains"] or []) | set(row["review_contains"] or [])
    # The reviewer of a dish may name an animal product that its lists do not show, without giving
    # a verdict: "Panini Station" has ham and turkey, and whether a plate is vegetarian "depends on
    # what you choose". A "yes" from the lists does not stand against that; the value is unknown.
    if veg is True and contains & MEAT:
        veg = None
    if vgn is True and contains - {"honey"}:  # honey is decided by policy.csv, in the diet stage
        vgn = None
    facts = {fact: settle(own[fact] if usable else None, dish[fact] if dish else None) for fact in FACTS}

    # Pork. A row without a list of its own has only its dish's lists, from other days: pork in
    # every one of them counts, pork in some of them means the recipe changes and is not known here.
    has_own_list = row["ingredients"] is not None
    pork_listed = "pork" in (row["det_contains"] or []) if has_own_list else 0 < row["n_lists"] == row["n_pork_lists"]
    pork_in_some_lists = not has_own_list and 0 < row["n_pork_lists"] < row["n_lists"]
    if pork_listed or "pork" in (row["review_contains"] or []) or (dish and dish["pork"] == "yes"):
        pork = True
    elif pork_in_some_lists:
        pork = None
    elif veg is True:
        pork = False  # no meat of any kind
    elif veg is False and "meat_unspecified" not in contains and (dish is None or dish["pork"] == "no"):
        pork = False  # meat, and every kind of it is named and is not pork
    else:
        pork = None

    # Halal cannot be established from ingredients: it depends on how meat was sourced, and the
    # halls also mark some cheeses and extracts not halal. So this is deliberately narrow.
    #   no:  pork, alcohol, or the kitchen's own [non-halal] mark in the list
    #   yes: no animal product at all and no alcohol (not even a doubtful ingredient such as an
    #        extract), or the list marks its meat [halal] and has no pork and no alcohol
    alcohol_is_ruled_out = facts["alcohol"] is False and not (usable and own["alcohol"] == "maybe")
    if (usable and own["says_not_halal"]) or pork or facts["alcohol"]:
        hal = False
    elif alcohol_is_ruled_out and (vgn is True or (usable and own["says_halal"] and pork is False)):
        hal = True
    else:
        hal = None

    # Allergens: what the row's own list certainly contains, joined with what the dish's reviewer
    # is sure of ("yes" wins, as above). A reviewer's empty list means "nothing certain", not
    # "nothing": without a list of its own to stand on, the row then has no value.
    reviewed = dish["allergens"] if dish else []
    if usable:
        allergens, basis = sorted(set(own["allergens"]) | set(reviewed)), "own_ingredients"
    else:
        allergens = reviewed or None
        basis = "dish_ingredients" if row["n_lists"] else "dish_name" if dish else "none"

    # Last, the columns must not contradict each other. They are judged from different rows of the
    # tables (and, for a dish, from different lists), so a few do: a dish whose later recipe dropped
    # the tuna is "vegetarian" by its lists and has FISH by its reviewer. Conflicting evidence is no
    # evidence: the vegetarian or vegan value becomes unknown. Wheat is certain gluten.
    if veg is True and allergens and {"FISH", "SHELLFISH"} & set(allergens):
        veg = None
    if vgn is True and (veg is not True or (allergens and {"MILK", "EGG", "FISH", "SHELLFISH"} & set(allergens))):
        vgn = None if veg is not False else False
    if allergens and "WHEAT" in allergens:
        facts["gluten"] = True
    if hal is True and vgn is not True and not (usable and own["says_halal"]):
        hal = None

    values = {
        "date": row["date"].isoformat(),
        "meal": "brunch" if weekend_brunch else row["meal"].lower(),
        "dining_hall": row["hall"],
        "dish_name": display_name(row["dish_name"]),
        # [] = the source publishes ingredient lists and gave none for this dish; the marker = the
        # source has no ingredient lists at all, or this list failed a check
        "ingredients": (own["ingredients"] if usable
                        else [] if own is None and row["source"] not in NO_INGREDIENT_LISTS else None),
        "labeled_veg": row["is_vegetarian"], "labeled_vgn": row["is_vegan"],
        "labeled_glf": row["is_gluten_free"], "labeled_hal": labeled_hal,
        "source": source, "data_via": data_via,
        "recipe_code": row["recipe_code"],
        "service_trusted": row["in_default_scope"],
        "labeled_allergens": row["allergens"],
        "inferred_veg": veg, "inferred_vgn": vgn,
        "inferred_glf": None if facts["gluten"] is None else not facts["gluten"],
        "inferred_hal": hal,
        "inferred_allergens": allergens,
        "inferred_meat": None if veg is None else not veg,
        "inferred_animal_products": None if vgn is None else not vgn,
        "inferred_pork": pork, "inferred_root": facts["root"], "inferred_alcohol": facts["alcohol"],
        "inference_basis": basis,
    }
    return [text_of(values[column]) for column in COLUMNS]


# One row per offering, with its service's and its dish's facts. `dish_name` is the dish's most
# frequent spelling (the dishes table), so that one dish has one name in the file.
ROWS = """
    SELECT m.date, m.hall, m.meal, m.is_weekend, m.dish_key, d.dish_name, m.source, m.ingredients, m.allergens,
           m.is_vegetarian, m.is_vegan, m.is_gluten_free, m.is_halal, m.recipe_code, m.in_default_scope, m.name_marker,
           m.final_vegetarian, m.final_vegetarian_basis, m.final_vegan, m.final_vegan_basis, m.det_contains,
           m.review_vegetarian, m.review_vegan,
           dd.review_contains, dd.n_lists, coalesce(p.n_pork_lists, 0) AS n_pork_lists
    FROM menu m
    JOIN dishes d USING (dish_key)
    JOIN diet_dishes dd USING (dish_key)
    LEFT JOIN (SELECT dish_key, count(*) AS n_pork_lists FROM diet_lists
               WHERE list_contains(contains, 'pork') GROUP BY dish_key) p USING (dish_key)"""


def build_rows(con, term_facts: dict, dish_facts: dict) -> tuple[list[list[str]], dict]:
    """Every CSV row, sorted, and a few counts for the log."""
    with open(common.build_dir() / "diet_terms.csv", newline="", encoding="utf-8") as handle:
        is_ingredient = {r["term"]: r["is_ingredient"] == "true" for r in csv.DictReader(handle) if r["is_ingredient"]}
    lists = {text: read_list(text, terms, is_ingredient, term_facts)
             for text, terms in con.execute("SELECT DISTINCT ingredients, terms FROM diet_lists").fetchall()}

    cursor = con.execute(ROWS)
    names = [column[0] for column in cursor.description]
    by_key, n_merged = {}, 0
    for values in cursor.fetchall():
        row = dict(zip(names, values))
        line = csv_row(row, lists.get(row["ingredients"]), dish_facts.get(row["dish_key"]))
        # Weekend Breakfast and Lunch are both the brunch. A dish listed under both appears once:
        # the Lunch row is kept (brunch is filed under Lunch by convention).
        key = (line[0], line[1], line[2], row["dish_key"])
        if key in by_key:
            n_merged += 1
            if row["meal"] != "Lunch":
                continue
        by_key[key] = line
    rows = sorted(by_key.values(), key=lambda line: (line[0], MEAL_ORDER.index(line[1]), line[2], line[3]))
    problems = {}
    for facts in lists.values():
        if not facts["usable"]:
            problems[facts["problem"]] = problems.get(facts["problem"], 0) + 1
    return rows, {"lists": len(lists), "unusable_lists": problems, "brunch_duplicates": n_merged}


def csv_text(rows: list[list[str]]) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(COLUMNS)
    writer.writerows(rows)
    return out.getvalue()


# ---------------------------------------------------------------------------------------------
# 4. Worklists, and the stage.
# ---------------------------------------------------------------------------------------------
def write_worklists(con, term_facts: dict, dish_facts: dict) -> tuple[int, int]:
    """What is still to annotate, as an annotator will see it (never a tag, a label or an allergen code:
    the inferred values must not be the published ones repeated)."""
    with open(common.build_dir() / "diet_terms.csv", newline="", encoding="utf-8") as handle:
        in_use = list(csv.DictReader(handle))  # most frequent first
    examples = {}  # term -> its two most frequent lists
    for text, terms in con.execute("""SELECT ingredients, any_value(terms) FROM diet_lists
                                      GROUP BY ingredients ORDER BY sum(n_rows) DESC, ingredients""").fetchall():
        for term in set(terms):
            if len(examples.setdefault(term, [])) < 2:
                examples[term].append(text)
    todo_terms = [{"term": row["term"], "n_occurrences": int(row["n_occurrences"]),
                   "examples": [diet.excerpt(text, row["term"]) for text in examples.get(row["term"], [])]}
                  for row in in_use if row["term"] not in term_facts]
    diet.write_jsonl(common.build_dir() / "worklists" / "term_facts.todo.jsonl", todo_terms)

    todo_dishes = [item for item in diet.query_dicts(con, """
        WITH ranked AS (
            SELECT dish_key, {'text': ingredients, 'n_rows': n_rows} AS item,
                   row_number() OVER (PARTITION BY dish_key ORDER BY n_rows DESC, ingredients) AS rank
            FROM diet_lists)
        SELECT d.dish_key, d.dish_name,
               (SELECT list(DISTINCT hall ORDER BY hall) FROM offerings o WHERE o.dish_key = d.dish_key) AS halls,
               (SELECT list(meal ORDER BY meal_order(meal)) FROM (SELECT DISTINCT meal FROM offerings o WHERE o.dish_key = d.dish_key)) AS meals,
               d.n_offerings, d.first_date::VARCHAR AS first_date, d.last_date::VARCHAR AS last_date,
               coalesce((SELECT list(item ORDER BY rank) FROM ranked l WHERE l.dish_key = d.dish_key AND rank <= 3), []) AS ingredient_lists
        FROM dishes d ORDER BY d.n_offerings DESC, d.dish_key""") if item["dish_key"] not in dish_facts]
    diet.write_jsonl(common.build_dir() / "worklists" / "dish_facts.todo.jsonl", todo_dishes)
    return len(todo_terms), len(todo_dishes)


INGREDIENT_COLUMNS = ["ingredient", "contains", "gluten", "alcohol", "root"]


def ingredients_text(term_facts: dict) -> str:
    """ingredients.csv: one row per name that can appear in the `ingredients` column, with what the
    term tables say about it. `contains` is the animal-source categories of the diet stage; the
    other three are true / false, or the missing-data marker where a term says "maybe"."""
    with open(common.build_dir() / "diet_terms.csv", newline="", encoding="utf-8") as handle:
        terms = [r for r in csv.DictReader(handle) if r["is_ingredient"] == "true"]
    by_name: dict[str, dict] = {}
    for row in terms:
        fact = term_facts.get(row["term"])
        if not fact or not fact["canonical"]:
            continue
        entry = by_name.setdefault(fact["canonical"], {"contains": set(), **{name: [] for name in FACTS}})
        entry["contains"] |= {category for category in row["contains"].split(";") if category}
        for name in FACTS:
            entry[name].append(fact[name])
    flag = {"yes": "true", "no": "false", "maybe": MISSING}
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(INGREDIENT_COLUMNS)
    for name in sorted(by_name):
        entry = by_name[name]
        writer.writerow([name, json.dumps(sorted(entry["contains"]), separators=(",", ":")),
                         flag[roll_up(entry["gluten"])], flag[roll_up(entry["alcohol"])], flag[roll_up(entry["root"])]])
    return buffer.getvalue()


def path():
    return common.public_dir() / "all_dishes.csv"


def ingredients_path():
    return common.public_dir() / "ingredients.csv"


def compressed(text: str) -> bytes:
    """The file gzipped, for the deployed site. The host (Cloudflare Workers static assets) refuses
    any single file over 25 MiB and the CSV is larger, so public/.assetsignore keeps the plain file
    out of the upload and the article fetches all_dishes.csv.gz (docs/all-dishes-csv.md shows how).
    mtime=0 keeps the bytes the same on every build."""
    return gzip.compress(text.encode("utf-8"), compresslevel=9, mtime=0)


def run(check: bool = False) -> None:
    print("stage 7: all_dishes")
    con = common.connect()
    term_facts, dish_facts = read_table("term_facts"), read_table("dish_facts")
    rows, counts = build_rows(con, term_facts, dish_facts)
    text = csv_text(rows)
    ingredients = ingredients_text(term_facts)
    if check and (not ingredients_path().exists() or ingredients_path().read_text(encoding="utf-8") != ingredients):
        common.fail(f"{ingredients_path()} differs from what the build tables produce; run `just data-build --from 7`")
    if not check:
        common.write_text(ingredients_path(), ingredients)
        print(f"  ingredients.csv           {ingredients.count(chr(10)) - 1:,} rows")
    if export.PHOTO_HOST in text:  # owner's decision: Stanfood's photos never leave the build tables
        common.fail(f"all_dishes.csv would contain the Stanfood photo host ({export.PHOTO_HOST})")
    if check:
        gz_path = path().with_name(path().name + ".gz")
        on_disk = path().read_text(encoding="utf-8") if path().exists() else None
        if on_disk != text or not gz_path.exists() or gz_path.read_bytes() != compressed(text):
            common.fail(f"{path()} or its .gz differs from what the build tables produce; run `just data-build --from 7`")
        print(f"  all_dishes.csv matches ({len(rows):,} rows)")
    else:
        n_terms, n_dishes = write_worklists(con, term_facts, dish_facts)
        common.write_text(path(), text)
        common.output_path(path().with_name(path().name + ".gz")).write_bytes(compressed(text))
        print(f"  all_dishes.csv            {len(rows):,} rows  {len(text.encode('utf-8')):,} bytes"
              f"  ({counts['brunch_duplicates']:,} weekend dishes listed under both Breakfast and Lunch kept once)")
        print(f"  {counts['lists']:,} ingredient lists; not usable: {counts['unusable_lists'] or 'none'}")
        print(f"  worklists: {n_terms:,} terms, {n_dishes:,} dishes without facts")
    con.close()


if __name__ == "__main__":
    run(check="--check" in sys.argv[1:])
