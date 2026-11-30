"""Independent re-count: what share of each hall's official fall 2026 rows declares none of the
nine major allergens? (Is Branner really allergen-free?)

Official-site rows (neilmin, collector) from 2026-09-15 to 2026-11-20 in the default service
scope, placeholders included; a row "declares no top-9 allergen" if its allergen list holds none
of MILK, EGG, WHEAT, SOY, PEANUTS, TREENUTS, FISH, SHELLFISH, SESAME. A row with no allergen
field counts as declaring none, as in the old script (every official fall 2026 row has the field).

    uv run tools/experiments/followup/verify_diet.py

Prints only.

Ported from analysis/_verify/v_diet.py (old table), the coordinator's re-computation of a number
from the diet angle. Changes of method:
- the scope is in_default_scope instead of service_validity == 'ok', so weekend breakfasts are in.
- allergens are v1 lists, matched by whole code (experiments.diet.common.contains_code); the old
  script searched the text for 'milk', 'tree', 'peanut', ..., which gives the same answer for
  "any of the nine".
- the old script's second part (official against Stanfood vegan shares on the same services) was
  never written: it only loaded the table again. Nothing of it is ported; that comparison is made
  by experiments/diet/05_plant_trend.py.
"""
import pandas as pd

from experiments.diet.common import TOP9, contains_code
from experiments.followup.common import menu

rows = menu("in_default_scope AND source IN ('neilmin', 'collector') AND date BETWEEN DATE '2026-09-15' AND DATE '2026-11-20'")
declares_top9 = pd.concat([contains_code(rows["allergens"], code) for code in TOP9], axis=1).any(axis=1)
print("share of dishes with NO top-9 allergen declared, by hall:")
print((1 - declares_top9.groupby(rows["hall"]).mean()).round(3).sort_values().to_string())
print("rows per hall:", rows["hall"].value_counts().sort_index().to_dict())
print("allergens sample", rows["allergens"].dropna().head(3).map(list).tolist())
