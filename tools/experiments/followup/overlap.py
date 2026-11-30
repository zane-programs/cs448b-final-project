"""On services that two sources both list, do the name-based measures agree? (Is a change over
time a change of source?)

For each window where an official-site scrape (or entree.today) and Stanfood list the same lunch
and dinner services: per source, rotating entrees per service, the meat-free share and number of
rotating entrees, and the share of services with an entree of each protein family. Only the
services both sources list are compared. "Standing" (and so "rotating") is decided on the main
table (common.service_table), per hall, meal, term and dish, and carried over to both sources.

    uv run tools/experiments/followup/overlap.py

Writes data/build/experiments/followup/chart_data/source_overlap_checks.csv.

Ported from analysis/followup/overlap.py (old table). Changes of method:
- each source's own rows come from experiments.dishes.common.source_rows_in_scope() (v1's
  default scope applied per source; forecasts left out) instead of the old all_source_rows table.
- the November 2025 window (maleeka_sql against Stanfood) is not reproduced: maleeka_sql is not a
  v1 source, and its week is Stanfood's in v1.
- the May 2025 window has fewer services: most of kevintran's lunches and dinners were captured
  before their day (forecasts), which v1 leaves out.
"""
import pandas as pd

from experiments.diet.common import add_roles
from experiments.dishes.common import source_rows_in_scope
from experiments.followup.common import CHART_DATA, FAMILY_NAMES, classified_rows, families, service_table

pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 30)

# Which entrees are standing, per hall, meal, term and dish, from the main (one source per service) table.
standing = service_table(classified_rows()).groupby(["hall", "meal", "term", "dish_key"])["standing"].first()

source_rows = source_rows_in_scope()
source_rows = source_rows[source_rows["meal"] != "Breakfast"].copy()
source_rows["date"] = source_rows["dt"].dt.strftime("%Y-%m-%d")
family_of_key = {key: families(key) for key in source_rows["dish_key"].unique()}
source_rows["fams"] = source_rows["dish_key"].map(family_of_key)
source_rows = add_roles(source_rows)
entrees = source_rows[source_rows["role"] == "entree"].join(standing.rename("standing"), on=["hall", "meal", "term", "dish_key"])
entrees["standing"] = entrees["standing"].fillna(False).astype(bool)  # a dish the main table never listed counts as rotating
entrees["veg"] = ~entrees["fams"].map(bool)


def metrics(rows: pd.DataFrame) -> dict:
    """Rotating-entree counts and family presence for one source's rows."""
    rotating = rows[~rows["standing"]]
    per_service = rotating.groupby(["date", "hall", "meal"]).agg(n=("dish_key", "nunique"), veg=("veg", "sum"))
    result = dict(services=len(per_service),
                  rot_entrees=round(per_service["n"].mean(), 2),
                  rot_veg_share=round(per_service["veg"].sum() / per_service["n"].sum(), 3),
                  rot_veg_per_service=round(per_service["veg"].mean(), 2),
                  rot_meat_per_service=round((per_service["n"] - per_service["veg"]).mean(), 2))
    # Family presence counts all entrees, standing included, as the old script did.
    all_entrees = rows.groupby(["date", "hall", "meal"])["fams"]
    for family in FAMILY_NAMES:
        result[f"pct_{family}"] = round(all_entrees.apply(lambda lists, family=family: any(family in found for found in lists)).mean(), 3)
    return result


windows = [
    ("Arrillaga 2024-03..12", "entree_today", "stanfood",
     (entrees["hall"] == "Arrillaga") & entrees["date"].between("2024-03-27", "2024-12-12")),
    ("Mar 2025 official", "flammingfrost", "stanfood", entrees["date"].between("2025-03-17", "2025-03-29")),
    ("May 2025 official", "kevintran", "stanfood", entrees["date"].between("2025-05-06", "2025-05-29")),
    # ("Nov 2025 official", "maleeka_sql", "stanfood", ...) is not reproduced: maleeka_sql is not a v1 source.
    ("Fall 2026 official", "neilmin", "stanfood", entrees["date"].between("2026-09-15", "2026-11-01")),
]
results = []
for window_name, first_source, second_source, in_window in windows:
    window = entrees[in_window]
    services_of = {source: set(window[window["source"] == source][["date", "hall", "meal"]].itertuples(index=False, name=None))
                   for source in (first_source, second_source)}
    both = services_of[first_source] & services_of[second_source]
    shared = window[[service in both for service in window[["date", "hall", "meal"]].itertuples(index=False, name=None)]]
    for source in (first_source, second_source):
        results.append(dict(window=window_name, source=source, **metrics(shared[shared["source"] == source])))
results = pd.DataFrame(results)
print(results.to_string(index=False))
results.to_csv(CHART_DATA / "source_overlap_checks.csv", index=False)
