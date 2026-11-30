"""Which protein families do lunch and dinner dish NAMES mention, and does the word list sort
the common names sensibly?

Names are the one field every source has, so a name-based measure is the only one comparable from
2022 to 2026 (ingredient lists exist only for some sources). This script prints the role counts and,
for each family, the most-listed names it catches, plus the most-listed entrees with no meat word,
for reading by eye. The families are common.FAMILIES; the roles are the diet experiment's rule.

    uv run tools/experiments/followup/protein.py

Ported from analysis/followup/protein.py (old table). Changes of method:
- the rows are common.lunch_dinner_rows() (v1 default scope, lunch and dinner, Thanksgiving week
  2026 left out) and the term is v1's `term`, not the old month-based term.
- the old script saved the classified rows (out/classified.parquet) for the other scripts; here
  each script calls common.classified_rows() itself, so nothing is saved and the order of running
  does not matter.
"""
from experiments.followup.common import FAMILY_NAMES, classified_rows

rows = classified_rows()
one_row_per_dish = rows.drop_duplicates("dish_key")
print("rows", len(rows), "| role counts (dish names):", one_row_per_dish["role"].value_counts().to_dict())

# For eyeballing: the most-listed names in each family, then entrees whose name has no meat word.
for family in FAMILY_NAMES:
    in_family = rows[rows["fams"].map(lambda found, family=family: family in found)]
    print(f"[{family}]", in_family["dish_key"].value_counts().head(12).index.tolist())
no_meat_entrees = rows[(rows["role"] == "entree") & ~rows["meat_name"]]
print("[entree, no meat word]", no_meat_entrees["dish_key"].value_counts().head(40).index.tolist())
