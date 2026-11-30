"""Synthetic dyes (FD&C Yellow 5/6, Red 40, Blue 1, "artificial color") and high-fructose corn syrup.

Share of in-scope menu rows whose ingredient string names a dye or HFCS: by week for fall 2026
(the official site: neilmin, then this project's collector, the same R&DE feed), and by half-year
for entree.today (Arrillaga 2022-24). Then the dishes that carry a dye, and whether they were
later listed without it.

    uv run tools/experiments/ingredients/dyes.py

Writes dye_hfcs_weekly.csv and dye_dishes.csv in data/build/experiments/ingredients/.

Ported from analysis/ingredients/dyes.py (old table). The dye and HFCS regexes are the script's
own and are kept. Rows: `in_default_scope` and not `is_placeholder` (the old filter was
service_validity == 'ok' and not placeholder_like). Fall 2026 ends on the last day captured on
the day itself; the old table ran to 2026-12-04 with forecast menus.
"""
import re

import pandas as pd

from experiments.shared import DEFAULT_SCOPE
from experiments.ingredients.common import OFFICIAL_2026, OUT, menu, show_all

show_all()
DYE = re.compile(r"fd ?& ?c|fd and c|\byellow (?:no\.? ?|#)?[56]\b|\bred (?:no\.? ?|#)?(?:40|3)\b|\bblue (?:no\.? ?|#)?[12]\b|"
                 r"artificial colou?r|red food colou?ring|yellow food colou?ring", re.I)
HFCS = re.compile(r"high fructose corn syrup", re.I)

rows = menu(f"{DEFAULT_SCOPE} AND ingredients IS NOT NULL",
            "date, hall, meal, dish_key, dish_name, source, ingredients")
periods, dish_tables = [], []
for era, sources in [("official26", OFFICIAL_2026), ("entree", ["entree_today"])]:
    era_rows = rows[rows.source.isin(sources)].copy()
    era_rows["dye"] = era_rows.ingredients.str.contains(DYE)
    era_rows["hfcs"] = era_rows.ingredients.str.contains(HFCS)
    if era == "official26":  # weeks starting on Monday
        era_rows["period"] = era_rows.dt.dt.to_period("W-SUN").dt.start_time.dt.date.astype(str)
    else:  # half-years: the entree.today years are long and sparse
        era_rows["period"] = era_rows.dt.dt.year.astype(str) + "-H" + (era_rows.dt.dt.month > 6).map({False: "1", True: "2"})
    by_period = era_rows.groupby("period").agg(
        rows=("dish_key", "size"), dye_rows=("dye", "sum"), hfcs_rows=("hfcs", "sum"))
    by_period["dye_dishes"] = era_rows[era_rows.dye].groupby("period").dish_key.nunique()
    by_period["hfcs_dishes"] = era_rows[era_rows.hfcs].groupby("period").dish_key.nunique()
    by_period = by_period.fillna(0)
    by_period["dye_share"] = by_period.dye_rows / by_period.rows
    by_period["hfcs_share"] = by_period.hfcs_rows / by_period.rows
    by_period["era"] = era
    periods.append(by_period)
    print(f"## {era}: rows naming a dye or HFCS, by period")
    print(by_period.round(4).to_string())
    print(f"total: {int(by_period.dye_rows.sum())} dye rows of {int(by_period.rows.sum())} "
          f"({by_period.dye_rows.sum() / by_period.rows.sum():.2%}); "
          f"{int(by_period.hfcs_rows.sum())} HFCS rows ({by_period.hfcs_rows.sum() / by_period.rows.sum():.2%})")

    # Each dish that carries a dye; was it listed without one after its last dyed row?
    dyed = era_rows[era_rows.dye].groupby("dish_key").agg(
        dish=("dish_name", "first"), first=("date", "min"), last=("date", "max"), n=("dish_key", "size"),
        dye_text=("ingredients", lambda strings: "; ".join(sorted({m.group(0).lower() for s in strings
                                                                   for m in DYE.finditer(s)}))))
    last_without = era_rows[~era_rows.dye].groupby("dish_key").date.max()
    dyed["last_listed_without_dye"] = dyed.index.map(last_without)
    dyed["dropped_dye"] = dyed.last_listed_without_dye > dyed["last"]
    dyed["era"] = era
    print(dyed.sort_values("n", ascending=False).to_string())
    print()
    dish_tables.append(dyed)
pd.concat(periods).reset_index().to_csv(OUT / "dye_hfcs_weekly.csv", index=False, float_format="%.4f")
pd.concat(dish_tables).to_csv(OUT / "dye_dishes.csv")
