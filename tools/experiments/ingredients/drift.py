"""Recipe drift: the same dish with a different ingredient list over time.

Three comparisons, each within a defined pair, so that a change of source is explicit:
  A. entree (Arrillaga 2022-05 to 2024-12) against official26 (all halls from 2026-09), same dish:
     the entree version listed last against the official26 version listed most (in-scope rows).
  B. within entree (one source): the first against the last version of a dish, at least 180
     days apart.
  C. within official26: the same recipe code with more than one ingredient string.
Each pair gets the set difference of its folded terms and tags for the kind of change
(oil_swap, butter_to_oil, meat_removed, sweetener_added, claim_dropped, color_change, ...).

    uv run tools/experiments/ingredients/build_tables.py   # first
    uv run tools/experiments/ingredients/drift.py

Writes drift_pairs_all.csv and drift_pairs_ranked.csv in data/build/experiments/ingredients/.

Ported from analysis/ingredients/drift.py (old table). The tag regexes and the score are the
script's own and are kept as they were. Changes of method:
- A version's ingredient set is v1's leaf terms (pipeline.diet.leaf_terms), folded
  (common.fold); the old set was every node of the old parse tree, heads of sub-lists included.
  A head that changes while its parts stay the same is no longer a difference, and the reverse.
- The terms are taken from the string with its allergen notes removed first ("( soy , wheat )",
  "( milk )": a bracket of allergen words only), as the old parser did, and not straight from
  diet_lists.terms. The collector adds such notes from 2026-11-06, and v1 reads a two-part note
  as a sub-list (head dropped, allergen words kept as terms), so with diet_lists.terms a third of
  the changed C pairs were notes, not recipe changes. The count with diet_lists.terms is printed
  beside the main one. (As in the old parser, a real sub-list made only of allergen words, such
  as "custard (milk, eggs)", is removed too.)
- Comparison C groups by v1 `recipe_code`. Strings are keyed as published, so "codes with more
  than one string" counts the collector's notes as a difference; "more than one ingredient set"
  does not.
- official26 ends on the last day captured on the day itself (no forecasts), so it is shorter
  than the old era, which ran to 2026-12-04.
"""
import re

import pandas as pd

from experiments.ingredients.common import OUT, drop_allergen_notes, fold, load_terms, load_versions, show_all
from pipeline.diet import leaf_terms

show_all()
versions = load_versions()
versions = versions[~versions.placeholder & (versions.n_terms > 0)].copy()

# The set compared is v1's leaf terms of the string with its allergen notes removed first, as the
# old script did. Without that, every list the collector annotated from 2026-11-06 with a
# two-part note ("puff pastry dough ( soy , wheat )") would differ from the same recipe before
# that date, because v1 reads such a note as a sub-list. The sets straight from
# diet_lists.terms are kept as term_set_v1, and comparison C is also counted with them.
versions["term_set"] = versions.ingredients.map(
    lambda text: frozenset(fold(term) for term in leaf_terms(drop_allergen_notes(text))) - {""})
term_sets_v1 = load_terms().groupby("version_id").folded.agg(frozenset)
versions["term_set_v1"] = versions.version_id.map(term_sets_v1)
versions = versions[versions.term_set.map(len) > 0]

# ---- the old script's change tags --------------------------------------------------------------
OIL = re.compile(r"\boil\b|canola|olive/|/olive|\blard\b|\bghee\b|margarine")
BUTTER = re.compile(r"\bbutter\b(?!milk)")
BUTTER_NOT = re.compile(r"peanut|nut butter|almond|vegan|plant|allergen free|bean|apple|cocoa|shea|sunflower")
MEAT = re.compile(r"\bchicken\b|\bbeef\b|\bpork\b|bacon|\bham\b|turkey|sausage|lamb|chorizo|pancetta|\blard\b|"
                  r"anchov|fish sauce|shrimp|chicken (?:soup )?base|beef (?:soup )?base|chicken stock|beef stock")
MEAT_NOT = re.compile(r"no chicken|chicken style|beef style|vegan|plant|seasoning|chick ?n|gardein|beyond|impossible|"
                      r"meatless|vegetarian|mushroom")
SUGAR = re.compile(r"\bsugar\b|\bhoney\b|corn syrup|dextrose|\bsyrup\b|molasse|agave")
SUGAR_NOT = re.compile(r"sugar snap|no sugar|sugar free|honeydew")
CLAIM = re.compile(r"\babf\b|grass fed|cage free|organic|humane|halal|wild caught")
DYE = re.compile(r"colou?r|red 40|yellow 5|yellow no|annatto|fd and c|beet")
BASE = re.compile(r"\bbase\b|bouillon|\bbroth\b|\bstock\b")
EGG_OR_DAIRY = re.compile(r"\begg\b|\beggs\b|egg yolk|mayonnaise|\bmilk\b|cheese|cream|yogurt|whey")
EGG_OR_DAIRY_NOT = re.compile(r"coconut|oat milk|almond|soy milk|vegan|plant|non dairy|dairy free|eggplant|cream of tartar")


def matching(terms_: set, pattern, exclude=None) -> set:
    return {term for term in terms_ if pattern.search(term) and not (exclude and exclude.search(term))}


def change_tags(before: frozenset, after: frozenset) -> list[str]:
    tags = []
    removed, added = before - after, after - before
    if matching(removed, OIL) and matching(added, OIL):
        tags.append("oil_swap")
    butter_before, butter_after = matching(before, BUTTER, BUTTER_NOT), matching(after, BUTTER, BUTTER_NOT)
    if butter_before and not butter_after and matching(added, OIL):
        tags.append("butter_to_oil")
    if butter_after and not butter_before:
        tags.append("butter_added")
    meat_before, meat_after = matching(before, MEAT, MEAT_NOT), matching(after, MEAT, MEAT_NOT)
    if meat_before and not meat_after:
        tags.append("meat_removed")
    if meat_after and not meat_before:
        tags.append("meat_added")
    sugar_before, sugar_after = matching(before, SUGAR, SUGAR_NOT), matching(after, SUGAR, SUGAR_NOT)
    if sugar_after and not sugar_before:
        tags.append("sweetener_added")
    if sugar_before and not sugar_after:
        tags.append("sweetener_removed")
    if matching(removed, CLAIM) and not matching(added, CLAIM):
        tags.append("claim_dropped")
    if matching(removed, DYE) or matching(added, DYE):
        tags.append("color_change")
    if matching(removed, BASE) or matching(added, BASE):
        tags.append("base_change")
    egg_before = matching(before, EGG_OR_DAIRY, EGG_OR_DAIRY_NOT)
    egg_after = matching(after, EGG_OR_DAIRY, EGG_OR_DAIRY_NOT)
    if egg_before and not egg_after:
        tags.append("egg_dairy_removed")
    if egg_after and not egg_before:
        tags.append("egg_dairy_added")
    return tags


def pair_rows(pairs, kind: str) -> list[dict]:
    """One row per pair whose ingredient sets differ; identical pairs are left out."""
    rows = []
    for key, before, after in pairs:
        set_before, set_after = before.term_set, after.term_set
        if set_before == set_after:
            continue
        rows.append(dict(
            kind=kind, key=key, dish_before=before.dish_name, dish_after=after.dish_name,
            date_before=f"{before.first_date}..{before.last_date}", date_after=f"{after.first_date}..{after.last_date}",
            era_before=before.era, era_after=after.era, halls_before=before.halls, halls_after=after.halls,
            scope_rows_before=before.n_scope_rows, scope_rows_after=after.n_scope_rows,
            n_before=len(set_before), n_after=len(set_after),
            jaccard=round(len(set_before & set_after) / len(set_before | set_after), 3),
            removed="; ".join(sorted(set_before - set_after)), added="; ".join(sorted(set_after - set_before)),
            tags=";".join(change_tags(set_before, set_after)),
            allergen_sub_list=bool(before.has_allergen_sub_list or after.has_allergen_sub_list),
            ingredients_before=before.ingredients, ingredients_after=after.ingredients))
    return rows


# ---- A. entree (2022-24) against official26 (2026) ------------------------------------------------
entree_last = versions[versions.era == "entree"].sort_values("last_date").groupby("dish_key").tail(1).set_index("dish_key")
official_most = (versions[versions.era == "official26"].sort_values("n_scope_rows")
                 .groupby("dish_key").tail(1).set_index("dish_key"))
both = entree_last.index.intersection(official_most.index)
pairs_a = pair_rows([(key, entree_last.loc[key], official_most.loc[key]) for key in both], "A_entree22-24_vs_official26")
print(f"A: dishes in both eras {len(both)} | changed {len(pairs_a)} | identical {len(both) - len(pairs_a)}")

# ---- B. within entree ----------------------------------------------------------------------------
pairs_b = []
for key, group in versions[versions.era == "entree"].groupby("dish_key"):
    if len(group) < 2:
        continue
    group = group.sort_values("first_date")
    first, last = group.iloc[0], group.iloc[-1]
    starts_after = (pd.Timestamp(last.first_date) - pd.Timestamp(first.last_date)).days >= 0
    spans_half_year = (pd.Timestamp(last.last_date) - pd.Timestamp(first.first_date)).days >= 180
    if starts_after and spans_half_year:
        pairs_b += pair_rows([(key, first, last)], "B_within_entree")
print(f"B: changed dishes within entree {len(pairs_b)}")

# ---- C. within official26, by recipe code --------------------------------------------------------
coded = versions[(versions.era == "official26") & (versions.recipe_code != "")]
# Some codes ("0", "12341234", ...) are used for several different dishes: that is code reuse, not drift.
names_per_code = coded.groupby("recipe_code").dish_key.nunique()
reused = set(names_per_code[names_per_code > 1].index)
print(f"recipe codes used for more than one dish name (left out): {len(reused)} {sorted(reused)[:15]}")
coded = coded[~coded.recipe_code.isin(reused)]
pairs_c = []
for code, group in coded.groupby("recipe_code"):
    if group.ingredients.nunique() < 2:
        continue
    group = group.sort_values("first_date")
    pairs_c += pair_rows([(code, group.iloc[0], group.iloc[-1])], "C_official26_same_recipe_code")
n_codes = coded.recipe_code.nunique()
n_strings = int(coded.groupby("recipe_code").ingredients.nunique().gt(1).sum())
n_sets = int(coded.groupby("recipe_code").term_set.nunique().gt(1).sum())
print(f"C: recipe codes {n_codes} | with more than one string as published {n_strings} | with more than one"
      f" ingredient set {n_sets} | first-vs-last pairs whose sets differ {len(pairs_c)} ({len(pairs_c) / n_codes:.1%} of codes)")
print(f"   of those pairs, with a two-part allergen note on either side: {sum(pair['allergen_sub_list'] for pair in pairs_c)}")
# The same count with the sets straight from diet_lists.terms (allergen notes not removed first).
first_last = coded.sort_values("first_date").groupby("recipe_code").agg(
    n_strings=("ingredients", "nunique"), first=("term_set_v1", "first"), last=("term_set_v1", "last"))
differs_v1 = int(((first_last.n_strings > 1) & (first_last["first"] != first_last["last"])).sum())
print(f"   with the sets of diet_lists.terms instead: {differs_v1} pairs differ ({differs_v1 / n_codes:.1%} of codes)")

all_pairs = pd.DataFrame(pairs_a + pairs_b + pairs_c)
all_pairs.to_csv(OUT / "drift_pairs_all.csv", index=False)
for kind, group in all_pairs.groupby("kind"):
    tags = group.tags.str.split(";").explode()
    print(f"\n{kind}: {len(group)} pairs; median jaccard {group.jaccard.median()}")
    print(tags[tags != ""].value_counts().to_string())

# ---- rank the pairs by the old script's score ----------------------------------------------------
WEIGHTS = {"meat_removed": 5, "meat_added": 4, "butter_to_oil": 4, "oil_swap": 3, "sweetener_added": 3,
           "claim_dropped": 3, "sweetener_removed": 2, "color_change": 3, "egg_dairy_removed": 3,
           "egg_dairy_added": 3, "butter_added": 2, "base_change": 1}
tag_score = all_pairs.tags.map(lambda tags: sum(WEIGHTS.get(tag, 0) for tag in tags.split(";") if tag))
served_score = (all_pairs.scope_rows_before.clip(upper=30) + all_pairs.scope_rows_after.clip(upper=30)) / 20
all_pairs["score"] = tag_score + served_score
for kind, group in all_pairs.groupby("kind"):
    print(f"\n===== {kind}")
    print(group.sort_values("score", ascending=False).head(40)[
        ["dish_after", "tags", "removed", "added", "scope_rows_before", "scope_rows_after"]].to_string(index=False))
all_pairs.sort_values("score", ascending=False).to_csv(OUT / "drift_pairs_ranked.csv", index=False)
