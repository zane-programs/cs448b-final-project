"""Stage 5b: vegetarian and vegan labels (agents/data-pipeline.md §6).

A label says what the evidence says, and names that evidence. In order of strength the evidence
is: the ingredient list published with the offering itself; the lists published for the same dish
name on other days; a reviewer's reading of the dish; and last, the published tag. Where two kinds
of evidence disagree the row keeps both and records a conflict for the owner. "yes" means "the
list names nothing that contradicts it": a label is as good as the list behind it.

The judgements are tables that a person can open, not code. This file only reads them:
  data/annotations/diet/categories.csv           the 11 animal-source categories and their kind
  data/annotations/diet/policy.csv               conventions the owner chose (does cheese count as vegetarian?)
  data/annotations/diet/seed/off_terms.csv       Open Food Facts, flattened: a public lookup for ingredient terms
  data/annotations/diet/seed/SOURCE.md           where that came from (the commit is cited on every lookup)
  data/annotations/diet/ingredient_terms.v1.csv  ingredient term -> categories, written by a model or a person
  data/annotations/diet/dish_review.v1.csv       a reviewer's verdict on dishes the lists cannot settle
  data/annotations/diet/owner_decisions.csv      the owner's rulings on conflicts
The first four must exist. The last three may be empty or absent: then every label rests on the
lookup, the allergen codes and the published tags, and the worklists say what to annotate. The
build never calls a model and never uses the network; the steps that fill those three tables are
separate commands in tools/pipeline/annotate/ (see tools/pipeline/README.md).

Reads   data/build/1_source_rows, 2_offerings, 4_dishes, and the files above
Writes  data/build/5_diet_lists.parquet      one row per distinct (dish, ingredient list) in any source row
        data/build/5_diet_dishes.parquet     one row per dish: evidence, review triggers, verdicts
        data/build/5_diet_offerings.parquet  one row per offering: labels, the rule that produced them, conflicts
        data/build/diet_terms.csv            one row per ingredient term in use: what it contains and who said so
        data/build/worklists/ingredient_terms.todo.jsonl   terms nobody has classified, most frequent first
        data/build/worklists/dish_review.todo.jsonl        triggered dishes without a verdict, as the reviewer sees them
        data/build/conflicts_for_owner.csv   one row per dish x variable x conflict, for `just label-conflicts`

In reading order: the parser and the lookup's matching form (Python, the only text work), the
annotation files, the SQL that rolls terms up into labels, the checks, and run().
"""
import csv
import json
import re
import unicodedata

import pyarrow as pa

from pipeline import common

# ---------------------------------------------------------------------------------------------
# 1. Parsing an ingredient string into leaf terms (§6.4).
#
#    The parser splits and nothing else: no word lists, no corrections. A fragment that is not
#    an ingredient ("this includes garlic", "see packaging", "or sunflower oil") becomes a term
#    like any other, and the ingredient table marks it is_ingredient = false. Spelling variants
#    ("natural flavor", "natural flavors") stay separate terms. tools/pipeline/annotate/
#    draw_early_samples.py drew the reference sample with these same rules; if they change, the
#    sample's terms stop joining (a test checks it).
# ---------------------------------------------------------------------------------------------
OPENERS, CLOSERS = "([{", ")]}"
LABEL = re.compile(r"^[^:()\[\]{}]{0,40}:")  # a leading label: "contains 2% or less of:", "filling:"
# From autumn 2026 the official site writes allergen notes inside its ingredient lists:
# "cheese (milk)", "tamari [ soy ]", "soy sauce (soy, wheat)", and marks meat "[halal]" or
# "[non-halal]". A bracket that holds nothing but allergen names is such a note, not a sub-list
# and not a qualifier, so it is removed and the item keeps its name ("soy sauce"). The halal marks
# are removed from the term as well; all_dishes.py reads them from the list's text.
ALLERGEN_NAME = r"(?:wheat|gluten|soy|milk|eggs?|fish|shellfish|sesame|tree ?nuts?|peanuts?|coconut)"
ALLERGEN_NOTE = re.compile(rf"\s*[(\[{{]\s*{ALLERGEN_NAME}(?:\s*(?:,|&|and)\s*{ALLERGEN_NAME})*\s*[)\]}}]", re.I)
HALAL_MARK = re.compile(r"[(\[{]\s*(non[- ]?halal|not halal|halal)\s*[)\]}]", re.I)
# "vegetable soup base (contains mushroom, celery)": the bracket names some of what is in the item.
CONTAINS_NOTE = re.compile(r"\s*[(\[{]\s*contains\b:?\s*([^()\[\]{}]*)[)\]}]", re.I)


def without_notes(text: str) -> str:
    """An ingredient string without its allergen notes and halal marks (see ALLERGEN_NOTE)."""
    return HALAL_MARK.sub(" ", ALLERGEN_NOTE.sub("", text))


def split_top(text: str) -> list[str]:
    """Split on ',' and ';' outside brackets. A stray closer is ignored; an unclosed opener runs to the end."""
    parts, depth, current = [], 0, ""
    for ch in text:
        if ch in OPENERS:
            depth += 1
        elif ch in CLOSERS:
            depth = max(0, depth - 1)
        if ch in ",;" and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += ch
    return [part.strip() for part in [*parts, current] if part.strip()]


def bracket_contents(item: str) -> list[str]:
    """The text inside each outermost bracket of one item, in order."""
    contents, depth, start = [], 0, 0
    for i, ch in enumerate(item):
        if ch in OPENERS:
            depth += 1
            if depth == 1:
                start = i + 1
        elif ch in CLOSERS and depth > 0:
            depth -= 1
            if depth == 0:
                contents.append(item[start:i])
    if depth > 0:
        contents.append(item[start:])
    return contents


def leaf_terms(text: str) -> list[str]:
    """The leaf terms of one ingredient string, in order, repeats kept.

    'a, b (c, d), e (gluten-free)' gives ['a', 'c', 'd', 'e (gluten-free)']. A bracket holding two
    or more parts is a sub-ingredient list, so its item is judged by those parts and the head ('b')
    is dropped: "chicken seasoning (garlic, salt, onion)" is spices. A bracket with one part is a
    qualifier and stays in the term: "mayonnaise (vegan)" is not mayonnaise. Allergen notes and
    halal marks are removed first: 'soy sauce (soy, wheat), [halal] beef' gives ['soy sauce', 'beef'].
    A bracket that begins "contains" and has several parts names some of the item's contents, not
    all of them, so the item stays: 'soup base (contains celery, mushroom)' gives ['soup base',
    'celery', 'mushroom'].
    """
    terms = []
    for item in split_top(without_notes(text)):
        item = LABEL.sub("", item, count=1).strip().rstrip(". ")
        if not item:
            continue
        # A "contains" bracket of two or more parts would otherwise pass for a sub-list and the
        # item's own name would be dropped. (With one part it is a qualifier and stays in the term.)
        if noted := [contents for contents in CONTAINS_NOTE.findall(item) if len(split_top(contents)) >= 2]:
            terms += leaf_terms(CONTAINS_NOTE.sub("", item))
            for contents in noted:
                terms += leaf_terms(contents)
            continue
        sublists = [parts for parts in map(split_top, bracket_contents(item)) if len(parts) >= 2]
        if sublists:
            for parts in sublists:
                for part in parts:
                    terms += leaf_terms(part)
        else:
            terms.append(" ".join(item.lower().split()))
    return terms


# ---------------------------------------------------------------------------------------------
# 2. The matching form, used only to look terms up in Open Food Facts (§6.3).
#
#    The lookup compares WHOLE terms, once as they are and once with the plural of the last word
#    folded. There is no head-word or substring matching, because that is exactly where a lookup
#    goes wrong ("vegan butter" is not butter, "no chicken base" is not chicken), while whole-term
#    matching already gets "peanut butter", "coconut milk" and "oyster mushrooms" right: the
#    database has them as entries of their own. A term with an analogue or negation marker skips
#    the lookup and goes to the annotator as a whole string.
# ---------------------------------------------------------------------------------------------
MARKER = re.compile(r"\b(vegan|vegetarian|plant[- ](based|forward|powered)|meatless|beyond|impossible|non[- ]?dairy"
                    r"|imitation|substitute|style|flavou?r\w*|free|no|or)\b|[\"“”]")


def matching_form(text: str) -> str:
    """Accents stripped, lower case, '&' spelled out, every other non-alphanumeric run one space."""
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text.lower().replace("&", " and ")).split())


def fold_plural(text: str) -> str:
    """The last word made singular: berries -> berry, tomatoes -> tomato, dishes -> dish, beans -> bean."""
    *head, last = text.split() or [""]
    if last.endswith("ies") and len(last) > 4:
        last = last[:-3] + "y"
    elif last.endswith("oes") and len(last) > 4:
        last = last[:-2]
    elif last.endswith("es") and len(last) > 4 and last[-3] in "sxz":
        last = last[:-2]
    elif last.endswith("s") and not last.endswith("ss") and len(last) > 3:
        last = last[:-1]
    return " ".join([*head, last])


def name_runs(dish_key: str) -> list[str]:
    """Every run of one to three words of a dish name ('chicken tinga tostada' -> 'chicken', 'chicken tinga', ...)."""
    words = re.sub(r"[^\w'&-]+", " ", dish_key).split()
    return [" ".join(words[i:i + n]) for n in (1, 2, 3) for i in range(len(words) - n + 1)]


# ---------------------------------------------------------------------------------------------
# 3. The annotation files. Each is read as text, column by column as named here; a file whose
#    header differs stops the build. Their contents are checked by INPUT_CHECKS below.
# ---------------------------------------------------------------------------------------------
INGREDIENT_TERMS = "ingredient_terms.v1.csv"  # a new version of a table or prompt is a new file
DISH_REVIEW = "dish_review.v1.csv"
FILES = {  # table: (file under data/annotations/diet/, columns, must exist)
    "categories": ("categories.csv", ["category", "kind", "definition"], True),
    "policy": ("policy.csv", ["key", "value", "options", "meaning"], True),
    "off_terms": ("seed/off_terms.csv",
                  ["name_norm", "off_id", "taxonomy", "vegetarian", "vegan", "anchor", "contains", "policy_class"], True),
    "ingredient_terms": (INGREDIENT_TERMS, ["term", "is_ingredient", "contains", "may_contain", "policy_class",
                                            "method", "method_detail", "justification", "date", "reviewed_by"], False),
    "dish_review": (DISH_REVIEW, ["dish_key", "vegetarian", "vegan", "contains", "list_problem",
                                  "method", "method_detail", "justification", "date", "reviewed_by"], False),
    "owner_decisions": ("owner_decisions.csv", ["dish_key", "variable", "value", "decided_by", "date", "note"], False),
}
# The vocabularies. The categories are listed word for word in both prompts, so changing them
# means a new prompt version; categories.csv must agree with this list.
CATEGORIES = ["beef", "pork", "other_red_meat", "meat_unspecified", "poultry", "fish", "shellfish",
              "other_animal", "dairy", "egg", "honey"]
POLICY_CLASSES = ["cheese", "refined_sugar", "natural_flavor", "mono_diglycerides", "other_additive", "alcohol"]
POLICY_KEYS = ["cheese_is_vegetarian", "refined_sugar_is_vegan", "natural_flavor_is_vegan",
               "mono_diglycerides_is_vegan", "other_additive_is_vegan", "honey_is_vegan"]
REVIEW_VALUES = ["yes", "no", "cannot_tell"]
LIST_PROBLEMS = ["none", "incomplete", "contradicts_name", "other"]
OWNER_VARIABLES = ["vegetarian", "vegan", "halal"]
OWNER_VALUES = ["yes", "no", "varies", "unknown"]
# What a published allergen code proves. Codes can only ever make a label "no", never "yes".
ALLERGEN_CATEGORIES = [("MILK", "dairy"), ("EGG", "egg"), ("FISH", "fish"), ("SHELLFISH", "shellfish")]
CONFLICTS = ["det_vs_review", "final_vs_published", "allergen_mismatch", "halal_pork", "halal_alcohol", "halal_name_marker"]


def diet_dir():
    return common.annotations_dir() / "diet"


def read_annotation_file(table: str) -> list[dict]:
    """Rows of one file as dicts of strings (blank = None). An absent optional file has no rows."""
    name, columns, required = FILES[table]
    path = diet_dir() / name
    if not path.exists():
        if required:
            common.fail(f"{path} is missing; the diet stage cannot run without it")
        return []
    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != columns:
            common.fail(f"{path}: columns {reader.fieldnames} differ from the expected {columns}")
        return [{column: (row[column] or None) for column in columns} for row in reader]


def seed_commit() -> str:
    """The Open Food Facts commit the seed was flattened from, as SOURCE.md records it."""
    match = re.search(r"`([0-9a-f]{40})`", (diet_dir() / "seed" / "SOURCE.md").read_text(encoding="utf-8"))
    if not match:
        common.fail(f"{diet_dir() / 'seed' / 'SOURCE.md'} does not name the commit the seed was made from")
    return match[1]


def strings_table(columns: list[str], rows) -> pa.Table:
    return pa.Table.from_pylist([dict(zip(columns, row)) for row in rows],
                                schema=pa.schema([(c, pa.string()) for c in columns]))


# ---------------------------------------------------------------------------------------------
# 4. SQL macros: the few rules used in more than one place.
# ---------------------------------------------------------------------------------------------
ALLERGEN_PAIRS = "[" + ", ".join(f"{{'code': '{code}', 'category': '{category}'}}"
                                 for code, category in ALLERGEN_CATEGORIES) + "]"
MACROS = [
    # 'dairy;egg' -> ['dairy', 'egg']; blank -> []
    "CREATE MACRO categories_of(text) AS CASE WHEN text IS NULL THEN []::VARCHAR[] ELSE list_sort(string_split(text, ';')) END",
    # The categories that make a dish not vegetarian (kind = meat in categories.csv).
    "CREATE MACRO meat() AS (SELECT list(category ORDER BY category) FROM categories WHERE kind = 'meat')",
    # The subjects (a policy class, or the category honey) that policy.csv sets to `val` for one
    # label. A key reads <subject>_is_<label>: honey_is_vegan = no means honey makes a list not vegan.
    """CREATE MACRO policy_subjects(label_name, val) AS (
         SELECT coalesce(list(regexp_extract(key, '^(.+)_is_(vegetarian|vegan)$', 1) ORDER BY key), [])
         FROM policy WHERE regexp_extract(key, '^(.+)_is_(vegetarian|vegan)$', 2) = label_name AND value = val)""",
    # The categories that a row's allergen codes prove ([] for NULL codes).
    f"""CREATE MACRO allergen_proves(codes) AS
          [p.category for p in {ALLERGEN_PAIRS} if list_contains(coalesce(codes, []), p.code)]""",
    # The categories on which a list and a row's allergen codes disagree: the list contains it but
    # the code is absent, or the code is present but the list, fully classified, neither contains
    # nor may contain it. (A list with unclassified terms cannot be said to lack anything.)
    f"""CREATE MACRO allergen_disagreements(codes, list_contains_, list_may_contain, n_unclassified) AS
          [p.category for p in {ALLERGEN_PAIRS}
           if (list_contains(list_contains_, p.category) AND NOT list_contains(codes, p.code))
           OR (list_contains(codes, p.code) AND n_unclassified = 0
               AND NOT list_contains(list_contains_, p.category) AND NOT list_contains(list_may_contain, p.category))]""",
    # A published tag that can be taken at its word: True, or False from a source that states False.
    "CREATE MACRO tag_is_explicit(tag, coverage) AS coalesce(tag OR (tag = false AND coverage = 'explicit'), false)",
    "CREATE MACRO tag_disagrees(tag, coverage, label) AS tag_is_explicit(tag, coverage) AND label = CASE WHEN tag THEN 'no' ELSE 'yes' END",
    # The precedence rule of §6.7, applied to one label (vegetarian or vegan) of one offering.
    """CREATE MACRO final_label(owner, det, det_basis, review, tag, coverage) AS CASE
         -- 1. the owner's decision for the dish
         WHEN owner IS NOT NULL THEN {'label': owner, 'basis': 'owner'}
         -- 2. a definite label from the evidence, unless the reviewer says the opposite
         WHEN det IN ('yes', 'no') AND coalesce(review, 'cannot_tell') IN ('cannot_tell', det) THEN {'label': det, 'basis': det_basis}
         -- 3. evidence and reviewer opposed: the more restrictive of the two (a false "yes" is the worse error)
         WHEN det IN ('yes', 'no') THEN {'label': 'no', 'basis': 'restrictive_of_two'}
         -- 4. the dish's lists disagree: kept as varies, never resolved by the reviewer
         WHEN det = 'varies' THEN {'label': 'varies', 'basis': det_basis}
         -- 5. no definite evidence: the reviewer's verdict
         WHEN review IN ('yes', 'no') THEN {'label': review, 'basis': 'review'}
         -- 6. nothing else: the published tag, if it can be taken at its word
         WHEN tag_is_explicit(tag, coverage) THEN {'label': CASE WHEN tag THEN 'yes' ELSE 'no' END, 'basis': 'published_tag'}
         -- 7.
         ELSE {'label': 'unknown', 'basis': 'none'}
       END""",
]

# ---------------------------------------------------------------------------------------------
# 5. The stage: an ordered list of SQL statements, each creating one named table. Python has
#    already registered `ingredient_strings` (every distinct list), `list_terms` (its leaf terms)
#    and `term_forms` (each term and each run of a dish name, with its matching form).
# ---------------------------------------------------------------------------------------------
STATEMENTS = [
    # --- Terms -----------------------------------------------------------------------------
    # 1. The seed rows the lookup accepts as an answer. A node under an anchor contains that
    #    anchor's category; a node under en:sugar is plant with policy class refined_sugar; any
    #    other node only if the taxonomy says vegetarian yes and vegan yes (additives carry a vegan
    #    value but seldom a vegetarian one, and vegan implies vegetarian). A "maybe", or no value,
    #    is not an answer: those terms go to the annotator.
    ("seed_answers", """
        SELECT name_norm, name_folded, off_id, taxonomy, policy_class, categories_of(contains) AS contains,
               CASE WHEN anchor IS NOT NULL THEN 'under ' || anchor
                    WHEN policy_class = 'refined_sugar' THEN 'under en:sugar'
                    ELSE 'vegetarian and vegan "yes" in the taxonomy' END AS reason
        FROM off_terms
        WHERE anchor IS NOT NULL
           OR policy_class = 'refined_sugar'
           OR (vegan = 'yes' AND (vegetarian = 'yes' OR taxonomy = 'additives'))"""),

    # 2. The lookup: for each term without a marker, the accepted seed row with the same whole
    #    name, else the same name with the plural folded. The ingredients taxonomy is asked before
    #    the additives taxonomy; among equal matches the first node id wins.
    ("lookup", """
        SELECT * EXCLUDE (pick) FROM (
            SELECT t.term, s.*, 'exact' AS matched, 1 AS pick
            FROM term_forms t JOIN seed_answers s ON s.name_norm = t.match_form
            WHERE NOT t.has_marker
            UNION ALL
            SELECT t.term, s.*, 'plural folded' AS matched, 2 AS pick
            FROM term_forms t JOIN seed_answers s ON s.name_folded = t.folded_form
            WHERE NOT t.has_marker)
        QUALIFY row_number() OVER (PARTITION BY term ORDER BY taxonomy = 'additives', pick, off_id) = 1"""),

    # 3. Every term with what it contains and who said so. A person's row is never overridden.
    #    Then the lookup: the annotator is only asked about terms the lookup cannot settle, so a
    #    model's row and a lookup meet only if the seed is updated, and then the database wins.
    #    A term with no row here is unclassified.
    ("classified", f"""
        SELECT term, is_ingredient, contains, may_contain, policy_class, method, method_detail, justification
        FROM (
            SELECT term, 1 AS rank, is_ingredient = 'true' AS is_ingredient, categories_of(contains) AS contains,
                   categories_of(may_contain) AS may_contain, policy_class, method, method_detail, justification
            FROM ingredient_terms WHERE method = 'human'
            UNION ALL
            SELECT term, 2, true, contains, []::VARCHAR[], policy_class, 'lookup:openfoodfacts',
                   off_id || ' (' || taxonomy || ', ' || matched || ' match) at commit {{commit}}', reason
            FROM lookup
            UNION ALL
            SELECT term, 3, is_ingredient = 'true', categories_of(contains), categories_of(may_contain),
                   policy_class, method, method_detail, justification
            FROM ingredient_terms WHERE method LIKE 'llm:%')
        QUALIFY row_number() OVER (PARTITION BY term ORDER BY rank) = 1"""),

    # --- Lists -----------------------------------------------------------------------------
    # 4. Each distinct ingredient string rolled up from its terms: C = what its terms contain,
    #    M = what they may contain (less what is certain), and the policy classes present.
    #    A policy class is the one channel for the doubt it names, so that policy.csv decides it
    #    and a model's hedge on the same term does not decide it a second time: a cheese's "may
    #    contain animal rennet" is dropped (cheese_is_vegetarian rules on rennet), and so is any
    #    "may contain" on a sugar, flavor or additive term (their *_is_vegan keys rule on their
    #    source). Other doubts on a cheese term stay: the egg in "cheese tortellini" is about pasta.
    ("string_contents", """
        WITH classified AS (
            SELECT * REPLACE (CASE WHEN policy_class = 'cheese' THEN [x for x in may_contain if x <> 'other_animal']
                                   WHEN policy_class IN ('refined_sugar', 'natural_flavor', 'mono_diglycerides', 'other_additive') THEN []
                                   ELSE may_contain END AS may_contain)
            FROM classified)
        SELECT s.ingredients,
               count(p.term)::INTEGER AS n_terms,
               coalesce(list(p.term ORDER BY p.position) FILTER (WHERE p.term IS NOT NULL), []) AS terms,
               count(p.term) FILTER (WHERE c.method IS NULL)::INTEGER AS n_unclassified,
               count(p.term) FILTER (WHERE c.is_ingredient) AS n_ingredients,
               list_sort(list_distinct(flatten(list(coalesce(c.contains, []))))) AS contains,
               list_sort(list_distinct(flatten(list(coalesce(c.may_contain, []))))) AS may_contain_any,
               list_sort(list_distinct(list(c.policy_class) FILTER (WHERE c.policy_class IS NOT NULL))) AS policy_classes
        FROM ingredient_strings s
        LEFT JOIN list_terms p USING (ingredients)
        LEFT JOIN classified c USING (term)
        GROUP BY s.ingredients"""),

    # 5. The roll-up rule of §6.2, with policy.csv applied. "present" is what the policy can be
    #    about: the list's policy classes and its categories (honey_is_vegan is about the category).
    #    A list in which no term is an ingredient ("see packaging") says nothing: unknown.
    ("string_labels", """
        WITH s AS (
            SELECT * EXCLUDE (may_contain_any),
                   [c for c in may_contain_any if NOT list_contains(contains, c)] AS may_contain,
                   list_concat(policy_classes, contains) AS present,
                   policy_subjects('vegan', 'yes') AS vegan_ignores
            FROM string_contents),
        v AS (
            SELECT *,
                   CASE WHEN list_has_any(contains, meat()) OR list_has_any(present, policy_subjects('vegetarian', 'no')) THEN 'no'
                        WHEN n_unclassified > 0 OR n_ingredients = 0 OR list_has_any(may_contain, meat())
                             OR list_has_any(present, policy_subjects('vegetarian', 'unknown')) THEN 'unknown'
                        ELSE 'yes' END AS list_vegetarian
            FROM s)
        SELECT * EXCLUDE (present, vegan_ignores),
               -- honey is not in this first test: policy.csv's honey_is_vegan decides it
               CASE WHEN list_vegetarian = 'no' OR list_has_any(contains, ['dairy', 'egg'])
                         OR list_has_any(present, policy_subjects('vegan', 'no')) THEN 'no'
                    WHEN list_vegetarian = 'unknown'
                         OR len([c for c in may_contain if NOT list_contains(vegan_ignores, c)]) > 0
                         OR list_has_any(present, policy_subjects('vegan', 'unknown')) THEN 'unknown'
                    ELSE 'yes' END AS list_vegan
        FROM v"""),

    # 6. 5_diet_lists: every (dish, list) pair seen in any source row, any date, forecasts included.
    ("lists", """
        WITH seen AS (
            SELECT dish_key, ingredients, count(*)::INTEGER AS n_rows, min(date) AS first_date, max(date) AS last_date,
                   list(DISTINCT source ORDER BY source) AS sources
            FROM source_rows WHERE ingredients IS NOT NULL
            GROUP BY dish_key, ingredients)
        SELECT seen.*, l.n_terms, l.terms, l.n_unclassified, l.contains, l.may_contain, l.policy_classes,
               l.list_vegetarian, l.list_vegan
        FROM seen JOIN string_labels l USING (ingredients)"""),

    # 7. Per dish: how many lists, whether they agree, the most terms in any of them, and every
    #    category any of them contains.
    ("dish_list_summary", """
        SELECT dish_key, count(*)::INTEGER AS n_lists,
               count(DISTINCT (list_vegetarian, list_vegan)) = 1 AS labels_agree,
               bool_or(list_vegetarian = 'unknown' OR list_vegan = 'unknown') AS any_unknown,
               max(n_terms) AS most_terms,
               list_sort(list_distinct(flatten(list(contains)))) AS contains
        FROM lists GROUP BY dish_key"""),

    # --- The deterministic label of each offering (§6.5) -----------------------------------------
    # 8. Level 2, for offerings without a list of their own: the dish's lists, less those the
    #    offering's allergen codes contradict (if they contradict all of them, all are kept). One
    #    label if the remaining lists agree. "varies" only if they give both yes and no: that is
    #    evidence that the kitchen alternates recipes, and nothing here can know which one was served
    #    on a given day. A definite list beside an unknown one is "unknown" (owner's decision,
    #    2026-11-10): one list was hard to classify, which is not variation, and the dish review or
    #    the published tag may still settle it.
    ("dish_lists_for_allergens", """
        SELECT dish_key, allergens,
               CASE WHEN count(DISTINCT list_vegetarian) = 1 THEN any_value(list_vegetarian)
                    WHEN bool_or(list_vegetarian = 'yes') AND bool_or(list_vegetarian = 'no') THEN 'varies'
                    ELSE 'unknown' END AS vegetarian,
               CASE WHEN count(DISTINCT list_vegan) = 1 THEN any_value(list_vegan)
                    WHEN bool_or(list_vegan = 'yes') AND bool_or(list_vegan = 'no') THEN 'varies'
                    ELSE 'unknown' END AS vegan,
               list_sort(list_distinct(flatten(list(contains)))) AS contains
        FROM (
            SELECT k.dish_key, k.allergens, l.list_vegetarian, l.list_vegan, l.contains,
                   coalesce(len(allergen_disagreements(k.allergens, l.contains, l.may_contain, l.n_unclassified)) > 0,
                            false) AS contradicted
            FROM (SELECT DISTINCT dish_key, allergens FROM offerings WHERE ingredients IS NULL) k
            JOIN lists l USING (dish_key)
            QUALIFY NOT contradicted OR bool_and(contradicted) OVER (PARTITION BY k.dish_key, k.allergens))
        GROUP BY dish_key, allergens"""),

    # 9. Each offering's evidence: its own list (level 1), else its dish's lists (level 2), else
    #    nothing (level 3); and what its allergen codes prove.
    ("offering_evidence", """
        SELECT o.date, o.hall, o.meal, o.dish_key, o.ingredients, o.allergens,
               o.is_vegetarian, o.is_vegan, o.is_halal, o.diet_tag_coverage,
               CASE WHEN o.ingredients IS NOT NULL THEN 'own_list'
                    WHEN d.n_lists > 0 THEN 'dish_lists'
                    ELSE 'no_list' END AS diet_evidence_level,
               coalesce(own.list_vegetarian, l2.vegetarian) AS lists_vegetarian,
               coalesce(own.list_vegan, l2.vegan) AS lists_vegan,
               coalesce(own.contains, l2.contains, []) AS lists_contain,
               coalesce(own.policy_classes, []) AS own_policy_classes,
               allergen_proves(o.allergens) AS allergens_prove
        FROM offerings o
        LEFT JOIN dish_list_summary d USING (dish_key)
        LEFT JOIN lists own ON own.dish_key = o.dish_key AND own.ingredients = o.ingredients
        LEFT JOIN dish_lists_for_allergens l2
               ON o.ingredients IS NULL AND l2.dish_key = o.dish_key AND l2.allergens IS NOT DISTINCT FROM o.allergens"""),

    # 10. The deterministic label. Allergen codes apply at every level and can only say "no":
    #     FISH or SHELLFISH -> not vegetarian; any of the four -> not vegan. det_basis names the
    #     level whose lists were used ("allergens" where the dish has no list at all). Each label
    #     also gets its own basis, which the final label reports: "allergens" wherever the codes,
    #     not the lists, made that label "no".
    ("offering_det", """
        SELECT *,
               CASE WHEN list_has_any(allergens_prove, meat()) THEN 'no' ELSE coalesce(lists_vegetarian, 'unknown') END AS det_vegetarian,
               CASE WHEN len(allergens_prove) > 0 THEN 'no' ELSE coalesce(lists_vegan, 'unknown') END AS det_vegan,
               CASE WHEN diet_evidence_level <> 'no_list' THEN diet_evidence_level
                    WHEN len(allergens_prove) > 0 THEN 'allergens'
                    ELSE 'none' END AS det_basis,
               CASE WHEN list_has_any(allergens_prove, meat()) AND lists_vegetarian IS DISTINCT FROM 'no' THEN 'allergens'
                    ELSE det_basis END AS det_vegetarian_basis,
               CASE WHEN len(allergens_prove) > 0 AND lists_vegan IS DISTINCT FROM 'no' THEN 'allergens'
                    ELSE det_basis END AS det_vegan_basis,
               list_sort(list_distinct(list_concat(lists_contain, allergens_prove))) AS det_contains
        FROM offering_evidence"""),

    # 11. Offerings whose own list and allergen codes disagree (dairy, egg, fish or shellfish).
    ("allergen_mismatches", """
        SELECT * FROM (
            SELECT o.date, o.hall, o.meal, o.dish_key,
                   allergen_disagreements(o.allergens, l.contains, l.may_contain, l.n_unclassified) AS disagree_on
            FROM offerings o JOIN lists l USING (dish_key, ingredients)
            WHERE o.allergens IS NOT NULL)
        WHERE len(disagree_on) > 0"""),

    # --- Review triggers (§6.6) -------------------------------------------------------------
    # 12. A name that announces something no list of the dish contains: some run of one to three
    #     words of the name is a classified term whose categories are missing from every list.
    #     ("Beyond Beef Burger" fires on "beef": the reviewer sorts that out.)
    ("name_vs_ingredients", """
        SELECT DISTINCT r.dish_key
        FROM dish_name_runs r
        JOIN classified c ON c.term = r.run
        JOIN dish_list_summary d USING (dish_key)
        WHERE len([x for x in c.contains if NOT list_contains(d.contains, x)]) > 0"""),

    # 13. The triggers of each dish. The reviewer never sees them (a trigger named "tag conflict"
    #     would tell it the tag), nor the tags, nor the deterministic label, which would anchor it.
    ("dish_triggers", """
        SELECT d.dish_key,
               [t for t in [
                   CASE WHEN s.n_lists IS NULL THEN 'no_list' END,
                   CASE WHEN s.any_unknown THEN 'ambiguous_ingredient' END,
                   CASE WHEN d.dish_key IN (SELECT dish_key FROM name_vs_ingredients) THEN 'name_vs_ingredients' END,
                   CASE WHEN s.most_terms <= 2 THEN 'short_list' END,
                   CASE WHEN d.dish_key IN (SELECT dish_key FROM allergen_mismatches) THEN 'allergen_mismatch' END,
                   CASE WHEN d.dish_key IN (SELECT dish_key FROM offering_det
                                            WHERE tag_disagrees(is_vegetarian, diet_tag_coverage, det_vegetarian)
                                               OR tag_disagrees(is_vegan, diet_tag_coverage, det_vegan)) THEN 'tag_conflict' END]
                if t IS NOT NULL] AS triggers
        FROM dishes d
        LEFT JOIN dish_list_summary s USING (dish_key)"""),

    # 14. 5_diet_dishes: one row per dish, with its review verdict and the owner's decisions.
    ("diet_dishes", """
        SELECT d.dish_key,
               CASE WHEN s.n_lists IS NULL THEN 'no_list' ELSE 'has_lists' END AS evidence,
               coalesce(s.n_lists, 0)::INTEGER AS n_lists,
               s.labels_agree AS list_labels_agree,
               t.triggers,
               r.vegetarian AS review_vegetarian, r.vegan AS review_vegan,
               CASE WHEN r.dish_key IS NOT NULL THEN categories_of(r.contains) END AS review_contains,
               r.justification AS review_justification, r.method AS review_method,
               ov.value AS owner_vegetarian, og.value AS owner_vegan
        FROM dishes d
        JOIN dish_triggers t USING (dish_key)
        LEFT JOIN dish_list_summary s USING (dish_key)
        LEFT JOIN dish_review r USING (dish_key)
        LEFT JOIN owner_decisions ov ON ov.dish_key = d.dish_key AND ov.variable = 'vegetarian'
        LEFT JOIN owner_decisions og ON og.dish_key = d.dish_key AND og.variable = 'vegan'"""),

    # --- The final label (§6.7) and conflicts (§6.8) ----------------------------------------
    # 15. The precedence rule, separately for vegetarian and vegan (macro final_label above).
    ("offering_final", """
        SELECT e.*, dd.review_vegetarian, dd.review_vegan, dd.review_contains, k.name_marker,
               final_label(dd.owner_vegetarian, e.det_vegetarian, e.det_vegetarian_basis, dd.review_vegetarian,
                           e.is_vegetarian, e.diet_tag_coverage) AS vegetarian,
               final_label(dd.owner_vegan, e.det_vegan, e.det_vegan_basis, dd.review_vegan, e.is_vegan, e.diet_tag_coverage) AS vegan,
               -- the offering says it is halal: the tag, or "halal" in a name without a NOT HALAL marker
               coalesce(e.is_halal, false)
                   OR (regexp_matches(e.dish_key, '\\bhalal\\b') AND k.name_marker IS DISTINCT FROM 'not_halal') AS claims_halal
        FROM offering_det e
        JOIN diet_dishes dd USING (dish_key)
        JOIN dishes k USING (dish_key)"""),

    # 16. One row per offering x variable x conflict. Halal cannot be established from
    #     ingredients; its three codes are contradiction checks only.
    ("offering_conflicts", """
        -- rule 3 of the precedence chose the more restrictive of the evidence and the review
        SELECT date, hall, meal, dish_key, 'vegetarian' AS variable, 'det_vs_review' AS conflict
        FROM offering_final WHERE vegetarian.basis = 'restrictive_of_two'
        UNION ALL
        SELECT date, hall, meal, dish_key, 'vegan', 'det_vs_review' FROM offering_final WHERE vegan.basis = 'restrictive_of_two'
        UNION ALL
        -- a label from the evidence or the review (rules 2 to 5) contradicts an explicit published tag
        SELECT date, hall, meal, dish_key, 'vegetarian', 'final_vs_published' FROM offering_final
        WHERE vegetarian.basis NOT IN ('owner', 'published_tag', 'none') AND tag_disagrees(is_vegetarian, diet_tag_coverage, vegetarian.label)
        UNION ALL
        SELECT date, hall, meal, dish_key, 'vegan', 'final_vs_published' FROM offering_final
        WHERE vegan.basis NOT IN ('owner', 'published_tag', 'none') AND tag_disagrees(is_vegan, diet_tag_coverage, vegan.label)
        UNION ALL
        -- the offering's own list and its allergen codes disagree: fish or shellfish bear on both labels, dairy and egg on vegan
        SELECT date, hall, meal, dish_key, 'vegetarian', 'allergen_mismatch' FROM allergen_mismatches
        WHERE list_has_any(disagree_on, meat())
        UNION ALL
        SELECT date, hall, meal, dish_key, 'vegan', 'allergen_mismatch' FROM allergen_mismatches
        UNION ALL
        SELECT date, hall, meal, dish_key, 'halal', 'halal_pork' FROM offering_final
        WHERE claims_halal AND (list_contains(det_contains, 'pork') OR list_contains(coalesce(review_contains, []), 'pork'))
        UNION ALL
        SELECT date, hall, meal, dish_key, 'halal', 'halal_alcohol' FROM offering_final
        WHERE claims_halal AND list_contains(own_policy_classes, 'alcohol')
        UNION ALL
        SELECT date, hall, meal, dish_key, 'halal', 'halal_name_marker' FROM offering_final
        WHERE is_halal AND name_marker = 'not_halal'"""),

    # 17. 5_diet_offerings.
    ("diet_offerings", f"""
        SELECT f.date, f.hall, f.meal, f.dish_key, f.diet_evidence_level,
               f.det_vegetarian, f.det_vegan, f.det_basis, f.det_contains,
               f.review_vegetarian, f.review_vegan,
               f.vegetarian.label AS final_vegetarian, f.vegan.label AS final_vegan,
               f.vegetarian.basis AS final_vegetarian_basis, f.vegan.basis AS final_vegan_basis,
               coalesce(c.codes, []) AS diet_conflict
        FROM offering_final f
        LEFT JOIN (SELECT date, hall, meal, dish_key, list(conflict ORDER BY list_position({CONFLICTS}, conflict)) AS codes
                   FROM (SELECT DISTINCT date, hall, meal, dish_key, conflict FROM offering_conflicts)
                   GROUP BY ALL) c USING (date, hall, meal, dish_key)"""),
]

# ---------------------------------------------------------------------------------------------
# 6. Checks. Each query lists violations; any row stops the build and is printed.
# ---------------------------------------------------------------------------------------------
def _not_in(values: list[str]) -> str:
    return "NOT IN (" + ", ".join(f"'{v}'" for v in values) + ")"


def _categories_outside(column: str) -> str:
    return f"len([c for c in categories_of({column}) if c {_not_in(CATEGORIES)}]) > 0"


INPUT_CHECKS = [
    ("categories.csv must list exactly the categories of the prompts, each once, of kind meat or animal product",
     f"""SELECT category, kind FROM categories
         WHERE category {_not_in(CATEGORIES)} OR kind {_not_in(['meat', 'animal product'])}
            OR category IN (SELECT category FROM categories GROUP BY category HAVING count(*) > 1)
         UNION ALL
         (SELECT unnest({CATEGORIES}), 'missing' EXCEPT SELECT category, 'missing' FROM categories)"""),
    ("policy.csv must have each of its six keys once, with a value among its options",
     f"""SELECT key, value FROM policy
         WHERE key {_not_in(POLICY_KEYS)} OR NOT list_contains(string_split(options, '|'), value)
            OR value {_not_in(['yes', 'no', 'unknown'])} OR key IN (SELECT key FROM policy GROUP BY key HAVING count(*) > 1)
         UNION ALL
         (SELECT unnest({POLICY_KEYS}), 'missing' EXCEPT SELECT key, 'missing' FROM policy)"""),
    (f"{INGREDIENT_TERMS}: a term that is blank, repeated, or not lower-cased with single spaces (it could never match)",
     """SELECT term FROM ingredient_terms
        WHERE term IS NULL OR term <> lower(trim(regexp_replace(term, '\\s+', ' ', 'g')))
           OR term IN (SELECT term FROM ingredient_terms GROUP BY term HAVING count(*) > 1)"""),
    (f"{INGREDIENT_TERMS}: a row with a value outside the vocabulary",
     f"""SELECT term, is_ingredient, contains, may_contain, policy_class, method FROM ingredient_terms
         WHERE coalesce(is_ingredient, '') {_not_in(['true', 'false'])}
            OR {_categories_outside('contains')} OR {_categories_outside('may_contain')}
            OR policy_class {_not_in(POLICY_CLASSES)}
            OR NOT (method = 'human' OR method LIKE 'llm:%')"""),
    # (A note that is not an ingredient may still carry a category: "served with fried egg" says egg.)
    (f"{INGREDIENT_TERMS}: contains and may_contain overlap",
     """SELECT term, contains, may_contain FROM ingredient_terms
        WHERE list_has_any(categories_of(contains), categories_of(may_contain))"""),
    (f"{DISH_REVIEW}: a dish that is repeated, not in the dishes table, or has a value outside the vocabulary",
     f"""SELECT dish_key, vegetarian, vegan, contains, list_problem, method FROM dish_review
         WHERE dish_key IN (SELECT dish_key FROM dish_review GROUP BY dish_key HAVING count(*) > 1)
            OR dish_key NOT IN (SELECT dish_key FROM dishes)
            OR coalesce(vegetarian, '') {_not_in(REVIEW_VALUES)} OR coalesce(vegan, '') {_not_in(REVIEW_VALUES)}
            OR {_categories_outside('contains')} OR coalesce(list_problem, '') {_not_in(LIST_PROBLEMS)}
            OR NOT (method = 'human' OR method LIKE 'llm:%')"""),
    ("owner_decisions.csv: a decision that is repeated, about a dish not in the dishes table, or outside the vocabulary",
     f"""SELECT dish_key, variable, value FROM owner_decisions
         WHERE (dish_key, variable) IN (SELECT (dish_key, variable) FROM owner_decisions GROUP BY ALL HAVING count(*) > 1)
            OR dish_key NOT IN (SELECT dish_key FROM dishes)
            OR coalesce(variable, '') {_not_in(OWNER_VARIABLES)} OR coalesce(value, '') {_not_in(OWNER_VALUES)}"""),
]
OUTPUT_CHECKS = [
    ("an offering without exactly one diet row",
     """SELECT date, hall, meal, dish_key, count(d.dish_key) AS n FROM offerings o
        LEFT JOIN diet_offerings d USING (date, hall, meal, dish_key) GROUP BY ALL HAVING count(d.dish_key) <> 1"""),
    ("allergen codes produced a yes (they can only say no)",
     "SELECT dish_key, det_vegetarian, det_vegan FROM diet_offerings WHERE det_basis = 'allergens' AND 'yes' IN (det_vegetarian, det_vegan)"),
    ("a vegan label that is more permissive than the vegetarian label",
     """SELECT dish_key, det_vegetarian, det_vegan FROM diet_offerings
        WHERE (det_vegetarian = 'no' AND det_vegan <> 'no')"""),
]


# ---------------------------------------------------------------------------------------------
# 7. Running the stage.
# ---------------------------------------------------------------------------------------------
def register_inputs(con) -> None:
    """The annotation files, and the Python half of the stage: every distinct ingredient string
    parsed into its leaf terms, and every term and dish-name run put into matching form."""
    for table, (_, columns, _) in FILES.items():
        rows = read_annotation_file(table)
        if table == "off_terms":  # the seed's names with the plural folded, for the second lookup pass
            columns = [*columns, "name_folded"]
            rows = [{**row, "name_folded": fold_plural(row["name_norm"])} for row in rows]
        con.register(table, strings_table(columns, [[row[c] for c in columns] for row in rows]))

    strings = [s for (s,) in con.execute(
        "SELECT DISTINCT ingredients FROM source_rows WHERE ingredients IS NOT NULL ORDER BY 1").fetchall()]
    con.register("ingredient_strings", strings_table(["ingredients"], [[s] for s in strings]))
    list_terms = [(s, position, term) for s in strings for position, term in enumerate(leaf_terms(s), 1)]
    con.register("list_terms", pa.table({"ingredients": pa.array([r[0] for r in list_terms], pa.string()),
                                         "position": pa.array([r[1] for r in list_terms], pa.int32()),
                                         "term": pa.array([r[2] for r in list_terms], pa.string())}))
    keys = [key for (key,) in con.execute("SELECT dish_key FROM dishes ORDER BY dish_key").fetchall()]
    runs = [(key, run) for key in keys for run in name_runs(key)]
    con.register("dish_name_runs", strings_table(["dish_key", "run"], runs))
    words = sorted({term for _, _, term in list_terms} | {run for _, run in runs})
    con.register("term_forms", pa.table({
        "term": pa.array(words, pa.string()),
        "has_marker": pa.array([bool(MARKER.search(w)) for w in words], pa.bool_()),
        "match_form": pa.array([matching_form(w) for w in words], pa.string()),
        "folded_form": pa.array([fold_plural(matching_form(w)) for w in words], pa.string())}))


def excerpt(text: str, term: str, width: int = 200) -> str:
    """About `width` characters of an ingredient list around the term (as in the reference sample)."""
    at = max(0, text.lower().find(term))
    start = max(0, min(at - (width - len(term)) // 2, len(text) - width))
    end = min(len(text), start + width)
    return ("…" if start else "") + text[start:end].strip() + ("…" if end < len(text) else "")


def write_csv(con, path, query: str) -> None:
    cursor = con.execute(query)
    with open(common.output_path(path), "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow([column[0] for column in cursor.description])
        writer.writerows(cursor.fetchall())


def write_jsonl(path, items: list[dict]) -> None:
    common.write_text(path, "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in items))


def query_dicts(con, query: str) -> list[dict]:
    cursor = con.execute(query)
    names = [column[0] for column in cursor.description]
    return [dict(zip(names, row)) for row in cursor.fetchall()]


# Terms in use: occurrences (each leaf in each source row), distinct lists, the two most frequent lists.
TERM_USE = """
    WITH string_rows AS (SELECT ingredients, count(*) AS n_rows FROM source_rows WHERE ingredients IS NOT NULL GROUP BY 1),
         uses AS (SELECT term, ingredients, count(*) AS times FROM list_terms GROUP BY term, ingredients)
    SELECT u.term, sum(u.times * r.n_rows)::BIGINT AS n_occurrences, count(*)::INTEGER AS n_lists,
           list(u.ingredients ORDER BY r.n_rows DESC, u.ingredients)[1:2] AS examples
    FROM uses u JOIN string_rows r USING (ingredients)
    GROUP BY u.term"""

# The reviewer's view of a dish (§6.6): no tags, no labels, no triggers.
REVIEWER_VIEW = """
    WITH lists_ranked AS (
        SELECT dish_key, {'text': ingredients, 'n_rows': n_rows} AS item,
               row_number() OVER (PARTITION BY dish_key ORDER BY n_rows DESC, ingredients) AS rank
        FROM lists),
    allergen_sets AS (
        SELECT dish_key, list({'codes': allergens, 'n_rows': n, 'origin': origin}
                              ORDER BY n DESC, allergens::VARCHAR, origin) AS sets
        FROM (SELECT dish_key, allergens, CASE WHEN source = 'stanfood' THEN 'stanfood_snapshot' ELSE 'official' END AS origin,
                     count(*)::INTEGER AS n
              FROM offerings WHERE allergens IS NOT NULL GROUP BY ALL)
        GROUP BY dish_key)
    SELECT d.dish_key, d.dish_name,
           (SELECT list(DISTINCT hall ORDER BY hall) FROM offerings o WHERE o.dish_key = d.dish_key) AS halls,
           (SELECT list(meal ORDER BY meal_order(meal)) FROM (SELECT DISTINCT meal FROM offerings o WHERE o.dish_key = d.dish_key)) AS meals,
           d.n_offerings, d.first_date::VARCHAR AS first_date, d.last_date::VARCHAR AS last_date,
           coalesce((SELECT list(item ORDER BY rank) FROM lists_ranked l WHERE l.dish_key = d.dish_key AND rank <= 3), []) AS ingredient_lists,
           coalesce(a.sets, []) AS allergen_sets
    FROM dishes d LEFT JOIN allergen_sets a USING (dish_key)"""

# One row per dish x variable x conflict, for the owner (read by tools/pipeline/annotate/label_app/).
OWNER_FILE = """
    WITH c AS (
        SELECT c.dish_key, c.variable, c.conflict, f.hall, f.date, f.ingredients,
               CASE c.variable WHEN 'vegetarian' THEN f.is_vegetarian WHEN 'vegan' THEN f.is_vegan ELSE f.is_halal END AS tag,
               CASE c.variable WHEN 'vegetarian' THEN f.det_vegetarian WHEN 'vegan' THEN f.det_vegan END AS det_label,
               f.det_basis, f.det_contains
        FROM offering_conflicts c JOIN offering_final f USING (date, hall, meal, dish_key)),
    -- the example list: the most frequent own list among the conflicting offerings, else the dish's most frequent list
    own_example AS (
        SELECT dish_key, variable, conflict, ingredients FROM c WHERE ingredients IS NOT NULL
        GROUP BY dish_key, variable, conflict, ingredients
        QUALIFY row_number() OVER (PARTITION BY dish_key, variable, conflict ORDER BY count(*) DESC, ingredients) = 1),
    dish_example AS (
        SELECT dish_key, ingredients FROM lists QUALIFY row_number() OVER (PARTITION BY dish_key ORDER BY n_rows DESC, ingredients) = 1)
    SELECT c.dish_key, any_value(d.dish_name) AS dish_name, c.variable, c.conflict,
           array_to_string(list_sort(list_distinct(list(CASE WHEN c.tag THEN 'true' WHEN NOT c.tag THEN 'false' ELSE 'none' END))), ';') AS published_tag,
           array_to_string(list_sort(list_distinct(list(c.det_label))), ';') AS det_label,
           array_to_string(list_sort(list_distinct(list(c.det_basis))), ';') AS det_basis,
           array_to_string(list_sort(list_distinct(flatten(list(c.det_contains)))), ';') AS det_contains,
           CASE c.variable WHEN 'vegetarian' THEN any_value(r.review_vegetarian) WHEN 'vegan' THEN any_value(r.review_vegan) END AS review_label,
           any_value(r.review_justification) AS review_justification,
           coalesce(any_value(o.ingredients), any_value(e.ingredients)) AS example_ingredients,
           count(*) AS n_offerings,
           array_to_string(list_sort(list_distinct(list(c.hall))), ';') AS halls,
           min(c.date)::VARCHAR AS first_date, max(c.date)::VARCHAR AS last_date
    FROM c JOIN dishes d USING (dish_key) JOIN diet_dishes r USING (dish_key)
    LEFT JOIN own_example o USING (dish_key, variable, conflict) LEFT JOIN dish_example e USING (dish_key)
    GROUP BY c.dish_key, c.variable, c.conflict
    ORDER BY n_offerings DESC, c.dish_key, c.variable, list_position(""" + str(CONFLICTS) + """, c.conflict)"""


def run() -> None:
    print("stage 5b: diet")
    con = common.connect(before_stage=5)
    register_inputs(con)
    for macro in MACROS:
        con.execute(macro)
    for message, query in INPUT_CHECKS:
        common.must_be_empty(con, query, message)
    common.run_statements(con, [(name, sql.replace("{commit}", seed_commit())) for name, sql in STATEMENTS])
    for message, query in OUTPUT_CHECKS:
        common.must_be_empty(con, query, message)

    common.write_table(con, "diet_lists", "SELECT * FROM lists ORDER BY dish_key, n_rows DESC, ingredients")
    common.write_table(con, "diet_dishes", "SELECT * FROM diet_dishes ORDER BY dish_key")
    common.write_table(con, "diet_offerings",
                       "SELECT * FROM diet_offerings ORDER BY date, hall_order(hall), meal_order(meal), dish_key")
    con.execute(f"CREATE TABLE term_use AS {TERM_USE}")

    # Every term in use: what it contains and who said so (a blank method means unclassified).
    write_csv(con, common.build_dir() / "diet_terms.csv", """
        SELECT u.term, u.n_occurrences, u.n_lists, c.method,
               CASE WHEN c.is_ingredient THEN 'true' WHEN NOT c.is_ingredient THEN 'false' END AS is_ingredient,
               array_to_string(c.contains, ';') AS contains, array_to_string(c.may_contain, ';') AS may_contain,
               c.policy_class, c.method_detail, c.justification
        FROM term_use u LEFT JOIN classified c USING (term)
        ORDER BY u.n_occurrences DESC, u.term""")

    # Worklist 1: unclassified terms, most frequent first, each with (an excerpt of) two lists it occurs in.
    todo_terms = query_dicts(con, """
        SELECT term, n_occurrences, examples FROM term_use
        WHERE term NOT IN (SELECT term FROM classified)
        ORDER BY n_occurrences DESC, term""")
    for item in todo_terms:
        item["examples"] = [excerpt(text, item["term"]) for text in item["examples"]]
    write_jsonl(common.build_dir() / "worklists" / "ingredient_terms.todo.jsonl", todo_terms)

    # Worklist 2: triggered dishes without a verdict, as the reviewer will see them.
    todo_dishes = query_dicts(con, f"""
        SELECT v.* FROM ({REVIEWER_VIEW}) v JOIN diet_dishes dd USING (dish_key)
        WHERE len(dd.triggers) > 0 AND dd.review_method IS NULL
        ORDER BY v.n_offerings DESC, v.dish_key""")
    write_jsonl(common.build_dir() / "worklists" / "dish_review.todo.jsonl", todo_dishes)

    write_csv(con, common.build_dir() / "conflicts_for_owner.csv", OWNER_FILE)

    shares = con.execute("""SELECT count(*), count(*) FILTER (WHERE final_vegetarian <> 'unknown'),
                                   count(*) FILTER (WHERE final_vegan <> 'unknown') FROM diet_offerings""").fetchone()
    n_terms, n_classified = con.execute(
        "SELECT count(*), count(c.term) FROM term_use u LEFT JOIN classified c USING (term)").fetchone()
    print(f"  {n_terms:,} terms in use, {n_classified:,} classified; {common.count(con, 'lists'):,} (dish, list) pairs")
    print(f"  {shares[1]:,} of {shares[0]:,} offerings have a vegetarian label, {shares[2]:,} a vegan label")
    print(f"  worklists: {len(todo_terms):,} terms, {len(todo_dishes):,} dishes; "
          f"{common.count(con, '(SELECT DISTINCT dish_key, variable, conflict FROM offering_conflicts)'):,} conflicts for the owner")
    con.close()


if __name__ == "__main__":
    run()
