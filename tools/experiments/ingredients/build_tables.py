"""Build the two tables the other ingredient scripts read: recipe versions and their terms.

A "recipe version" is one ingredient string as it was served: one row per (era, dish, recipe code,
ingredient string), with when, where and how often it was listed on the v1 `menu` view. Its
ingredients are the leaf terms v1 already parsed (`diet_lists.terms`), each also in the
experiment's folded form (common.fold).

    uv run tools/experiments/ingredients/build_tables.py

Writes data/build/experiments/ingredients/tables/
    versions.parquet       one row per recipe version
    version_terms.parquet  one row per leaf term of a version, in order
    version_terms_sample.csv  the first 5,000 rows of the above, for reading by eye

Ported from analysis/ingredients/build_tables.py (old table). Changes of method:
- Rows come from `menu`, which has no forecast menus and no borrowed ingredients: a row has only
  the string its own kept source published. The old table also kept forecast menus.
- The ingredients of a version are v1's leaf terms, not the old parser's tree. v1 keeps the
  leaves only: "chicken seasoning (garlic, salt)" gives "garlic", "salt" and no "chicken
  seasoning". The old tree also counted the head, and recorded depth and parent; v1 does not.
- A version is keyed by the string as published. The old key was the string with allergen notes
  and halal markers removed first, so one version there can be two here (with and without the
  collector's notes from 2026-11-06). The scripts compare folded term sets, which ignore notes.
- "Served" counts are rows in the default scope (`in_default_scope`: the schedule does not rule
  the service out, and it lists more than 3 dishes); the old count was service_validity == 'ok'.
- A version is a placeholder if v1 says the dish name is one (`is_placeholder`), or if its
  string is a placeholder text by the old script's own rule (kept: v1 judges names, not
  strings, and "chef's choice soup of the day" is a dish whose name is not a placeholder).
"""
import re

from experiments.ingredients.common import ERA_OF_SOURCE, TABLES, connect, fold, has_two_part_allergen_note
from pipeline.diet import bracket_contents, split_top

con = connect()
con.execute("SET enable_progress_bar = false")

era_case = "CASE source " + " ".join(f"WHEN '{source}' THEN '{era}'" for source, era in ERA_OF_SOURCE.items()) + " END"
versions = con.execute(f"""
    WITH rows AS (
        SELECT {era_case} AS era, dish_key, coalesce(recipe_code, '') AS recipe_code, ingredients,
               dish_name, date, hall, meal, source, in_default_scope, is_placeholder,
               is_vegetarian, is_vegan, final_vegetarian, final_vegan
        FROM menu
        WHERE ingredients IS NOT NULL AND trim(ingredients) <> ''
    )
    SELECT era, dish_key, recipe_code, ingredients,
           mode(dish_name) AS dish_name,
           min(date) AS first_date,
           max(date) AS last_date,
           count(*) AS n_rows,
           count(*) FILTER (WHERE in_default_scope) AS n_scope_rows,
           string_agg(DISTINCT hall, ';' ORDER BY hall) AS halls,
           string_agg(DISTINCT meal, ';' ORDER BY meal) AS meals,
           string_agg(DISTINCT source, ';' ORDER BY source) AS sources,
           bool_or(is_placeholder) AS name_is_placeholder,
           mode(is_vegetarian) AS is_vegetarian,      -- the most common published tag (NULLs ignored)
           mode(is_vegan) AS is_vegan,
           mode(final_vegetarian) AS final_vegetarian,
           mode(final_vegan) AS final_vegan
    FROM rows
    WHERE era IS NOT NULL
    GROUP BY era, dish_key, recipe_code, ingredients
    ORDER BY era, dish_key, first_date, recipe_code, ingredients
""").df()
unknown_sources = con.execute("SELECT DISTINCT source FROM menu WHERE ingredients IS NOT NULL").df().source
assert set(unknown_sources) <= set(ERA_OF_SOURCE), f"a source with ingredients has no era: {set(unknown_sources) - set(ERA_OF_SOURCE)}"

# v1's parse of each string, and what the diet stage concluded from it.
lists = con.execute("""
    SELECT dish_key, ingredients, terms, n_terms, contains, may_contain, list_vegetarian, list_vegan
    FROM diet_lists
""").df()
versions = versions.merge(lists, on=["dish_key", "ingredients"], how="left", validate="many_to_one")
assert versions.terms.notna().all(), "every ingredient string on menu should have a row in diet_lists"
versions.insert(0, "version_id", range(len(versions)))

# The old script's placeholder-text rule: a short string that says "chef's choice", "please refer
# to ..." and the like is not a recipe; nor is the Jain rule list ("** no alliums ...").
PLACEHOLDER_TEXT = re.compile(r"chef'?s choice|please refer|refer to (?:packaging|label)|varies daily|^\*\* no alliums|"
                              r"rotating|see (?:station|sign)|ask (?:a |your )?(?:chef|server)", re.I)


def is_placeholder_text(ingredients: str) -> bool:
    text = ingredients.strip()
    short_and_generic = bool(PLACEHOLDER_TEXT.search(text)) and len(split_top(text)) <= 3
    return short_and_generic or text.lower().startswith("** no alliums")


def has_sub_list(ingredients: str) -> bool:
    """True if some top-level item has a bracket of two or more parts (v1's rule for a sub-list)."""
    return any(len(split_top(inside)) >= 2 for item in split_top(ingredients) for inside in bracket_contents(item))


versions["text_is_placeholder"] = versions.ingredients.map(is_placeholder_text)
versions["placeholder"] = versions.name_is_placeholder | versions.text_is_placeholder
versions["n_top"] = versions.ingredients.map(lambda text: len(split_top(text)))  # top-level items
versions["has_sub_list"] = versions.ingredients.map(has_sub_list)
# The collector's two-part allergen notes, "puff pastry dough ( soy , wheat )", are read by v1 as
# sub-lists: the head is dropped and the allergen words become terms. Marked so scripts can count them.
versions["has_allergen_sub_list"] = versions.ingredients.map(has_two_part_allergen_note)

# One row per leaf term, in order, with the folded form the experiments count.
terms = versions[["version_id", "era", "dish_key", "terms"]].explode("terms").rename(columns={"terms": "term"})
terms = terms[terms.term.notna()].copy()
terms["position"] = terms.groupby("version_id").cumcount()
folded = {term: fold(term) for term in terms.term.unique()}
terms["folded"] = terms.term.map(folded)
terms = terms[terms.folded != ""][["version_id", "era", "dish_key", "position", "term", "folded"]]

versions = versions.drop(columns=["terms"])
versions.to_parquet(TABLES / "versions.parquet", index=False)
terms.to_parquet(TABLES / "version_terms.parquet", index=False)
terms.head(5000).to_csv(TABLES / "version_terms_sample.csv", index=False)

print("versions by era:", versions.groupby("era").size().to_dict())
print("distinct dishes by era:", versions.groupby("era").dish_key.nunique().to_dict())
print("terms:", len(terms), "| distinct terms:", terms.term.nunique(), "| distinct folded:", terms.folded.nunique())
print("placeholder versions:", int(versions.placeholder.sum()),
      "(name:", int(versions.name_is_placeholder.sum()), "| text:", int(versions.text_is_placeholder.sum()), ")")
print("versions with a sub-list:", int(versions.has_sub_list.sum()))
affected = versions.has_allergen_sub_list
print("versions with a two-part allergen note that v1 reads as a sub-list:", int(affected.sum()),
      "of", len(versions), "| by era:", versions[affected].groupby("era").size().to_dict())
