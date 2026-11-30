"""Which role does the entree rule give each official dish name?

Applies the experiment's "substantive entree" rule (common.RULES) to every dish name in the
official-site scrapes (fall 2026 and the 2025 scrapes), and writes the rule table, the role of
every name with its number of rows, and a plain-text list of names per role for reading by eye.

    uv run tools/experiments/diet/01_roles.py

Writes to data/build/experiments/diet/: entree_rule.csv, dish_roles.csv, dish_roles_review.txt.

Ported from analysis/diet/01_roles.py (old table). Same rule. Rows: every tier-1 (official-site)
row, in or out of the default scope, as before; there are no forecast rows on the v1 tables, and
the maleeka week (November 2025) is not among the sources.
"""
import pandas as pd

from experiments.diet.common import OFFICIAL_2025, OFFICIAL_2026, RULES, add_roles, menu, out_dir

out = out_dir("diet")

rule_table = pd.DataFrame(RULES, columns=["rule_id", "role", "regex", "reason"])
rule_table["order"] = range(len(RULES))
rule_table.to_csv(out / "entree_rule.csv", index=False)

rows = add_roles(menu(f"({OFFICIAL_2026}) OR ({OFFICIAL_2025})", columns="date, hall, meal, position, dish_key, is_placeholder"))
roles = (rows.groupby(["dish_key", "rule_id", "role"]).size().rename("n_rows").reset_index()
         .sort_values(["n_rows", "dish_key"], ascending=[False, True]))
roles.to_csv(out / "dish_roles.csv", index=False)
print(roles.groupby("role").agg(names=("dish_key", "size"), rows=("n_rows", "sum")))

# The names of each role, most frequent first, so a reader can check the rule by eye.
with open(out / "dish_roles_review.txt", "w", encoding="utf-8") as review:
    for role, names in roles.groupby("role"):
        review.write(f"== {role} ({len(names)})\n" + " | ".join(names["dish_key"].head(400)) + "\n")
print(f"wrote {out / 'entree_rule.csv'}, {out / 'dish_roles.csv'}, {out / 'dish_roles_review.txt'}")
