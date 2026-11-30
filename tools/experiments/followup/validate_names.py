"""How well does "a meat or seafood word in the name" (common.families) agree with the label the
pipeline makes from the dish's own ingredient list?

For lunch and dinner entrees whose row has an ingredient list and whose label rests on that list
(det_basis = 'own_list', det_vegetarian yes or no), one row per dish name: a cross-table of
"meat word in the name" against "not vegetarian by its ingredients", the share on which they agree,
and examples of each kind of disagreement. Separately for the official site (2025-26) and
entree.today (Arrillaga 2022-24).

    uv run tools/experiments/followup/validate_names.py

Prints only.

Ported from analysis/followup/validate_names.py (old table). Changes of method:
- the ingredient label is v1's det_vegetarian (from the row's ingredient list and its allergen
  codes, never from a tag) with det_basis = 'own_list', in place of the old rule classifier's
  inferred_vegetarian (consistent_yes / no) with diet_evidence_basis = 'ingredients'.
- "official 2025-26" is every tier-1 source (flammingfrost, kevintran, deanbarrow, neilmin,
  collector); the old list also had maleeka_sql (one week of November 2025), not a v1 source.
- the agreement share is printed; the old script printed only the cross-table.
"""
import pandas as pd

from experiments.followup.common import classified_rows

rows = classified_rows()
labelled = rows[rows["ingredients"].notna() & (rows["role"] == "entree") & (rows["det_basis"] == "own_list")
                & rows["det_vegetarian"].isin(["yes", "no"])].copy()
labelled["ing_meat"] = labelled["det_vegetarian"].eq("no")

for name, group in [("official 2025-26", labelled[labelled["source_tier"] == 1]),
                    ("entree_today 2022-24", labelled[labelled["source"] == "entree_today"])]:
    # One row per dish name (the first listing), as the old script did.
    dishes = group.drop_duplicates("dish_key")
    print("==", name, "unique entrees", len(dishes))
    print(pd.crosstab(dishes["meat_name"], dishes["ing_meat"]))
    agree = (dishes["meat_name"] == dishes["ing_meat"]).sum()
    print(f"agree: {agree} of {len(dishes)} ({agree / len(dishes):.1%})")
    missed = dishes[~dishes["meat_name"] & dishes["ing_meat"]]
    print("not vegetarian by ingredients but no meat word (sample):", missed["dish_key"].head(25).tolist())
    false_meat = dishes[dishes["meat_name"] & ~dishes["ing_meat"]]
    print("meat word but vegetarian by ingredients:", false_meat["dish_key"].head(15).tolist())
