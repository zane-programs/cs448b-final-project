"""How have the meat-free share and the protein families of lunch and dinner entrees moved, by
term, at Arrillaga (2022 on) and at all halls (2024-03-27 on)?

Per term and scope, over all entrees and over rotating entrees only (standing entrees, on at least
30% of a hall and meal's services in the term, left out): entrees per service, the share and
number of entrees whose name has no meat word, services with no such entree, and the share of
services with at least one entree of each protein family. Then the same by hall for the fall terms.
"Meat-free" and the families are read from dish names (common.families); terms with fewer than 30
services are not shown.

    uv run tools/experiments/followup/trends.py

Writes data/build/experiments/followup/chart_data/veg_protein_by_term.csv and veg_protein_by_hall_fall.csv.

Ported from analysis/followup/trends.py (old table). Changes of method: v1 terms instead of the
old month-based terms (common.term_label); `main_source` is the most frequent source of the term
in the v1 `menu` view (one source per service).
"""
import pandas as pd

from experiments.followup.common import CHART_DATA, FAMILY_NAMES, classified_rows, service_table, term_label, term_order

pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 40)


def per_term(entrees: pd.DataFrame, scope_name: str, rotating: bool = False) -> pd.DataFrame:
    """One row per term: entrees per service, meat-free share and counts, family presence."""
    if rotating:
        entrees = entrees[~entrees["standing"]]
    per_service = entrees.groupby(["term", "date", "hall", "meal"]).agg(
        n=("dish_key", "nunique"), veg=("veg", "sum"), plant_protein=("plant_protein", "sum"),
        **{family: (family, "sum") for family in FAMILY_NAMES})
    by_term = per_service.groupby("term")
    table = pd.DataFrame({
        "services": by_term.size(),
        "entrees_per_service": by_term["n"].mean().round(2),
        "veg_share_of_entrees": (by_term["veg"].sum() / by_term["n"].sum()).round(3),
        "veg_entrees_per_service": by_term["veg"].mean().round(2),
        "meat_entrees_per_service": (by_term["n"].mean() - by_term["veg"].mean()).round(2),
        "services_with_no_veg_entree": by_term["veg"].apply(lambda veg: (veg == 0).mean()).round(3),
        **{f"pct_services_with_{family}": by_term[family].apply(lambda counts: (counts > 0).mean()).round(3)
           for family in FAMILY_NAMES + ["plant_protein"]},
        **{f"{family}_per_service": by_term[family].mean().round(3) for family in FAMILY_NAMES},
    })
    table["scope"] = scope_name + (" (rotating entrees)" if rotating else "")
    table = table[table["services"] >= 30]
    order = [term for term in term_order(entrees) if term in table.index]
    table = table.reindex(order).reset_index()
    table.insert(1, "label", table["term"].map(term_label))
    return table


rows = classified_rows()
entrees = service_table(rows)
main_source = rows.groupby("term")["source"].agg(lambda sources: sources.value_counts().index[0])

scopes = [
    ("Arrillaga", entrees[entrees["hall"] == "Arrillaga"]),
    ("All halls", entrees[entrees["date"] >= "2024-03-27"]),  # Stanfood (all halls) starts on 2024-03-27
    ("All halls exc. Branner", entrees[(entrees["date"] >= "2024-03-27") & (entrees["hall"] != "Branner")]),
]
tables = []
for scope_name, scope_rows in scopes:
    for rotating in (False, True):
        table = per_term(scope_rows, scope_name, rotating)
        table["main_source"] = table["term"].map(main_source)
        tables.append(table)
result = pd.concat(tables)
result.to_csv(CHART_DATA / "veg_protein_by_term.csv", index=False)

columns = ["label", "main_source", "services", "entrees_per_service", "veg_share_of_entrees", "veg_entrees_per_service",
           "meat_entrees_per_service", "services_with_no_veg_entree"]
for scope_name in result["scope"].unique():
    print("\n==", scope_name)
    print(result[result["scope"] == scope_name][columns].to_string(index=False))

presence_columns = ["label", "main_source"] + [f"pct_services_with_{family}" for family in FAMILY_NAMES + ["plant_protein"]]
for scope_name in ["Arrillaga", "All halls"]:
    print("\n== protein presence:", scope_name)
    print(result[result["scope"] == scope_name][presence_columns].to_string(index=False))

# By hall, for the three fall terms (all entrees, not only rotating).
by_hall = []
fall_terms = ["2024 Fall", "2025 Fall", "2026 Fall"]
for (hall, term), hall_rows in entrees[entrees["term"].isin(fall_terms)].groupby(["hall", "term"]):
    per_service = hall_rows.groupby(["date", "meal"]).agg(
        n=("dish_key", "nunique"), veg=("veg", "sum"), **{family: (family, "sum") for family in FAMILY_NAMES})
    by_hall.append(dict(hall=hall, term=term, services=len(per_service),
                        veg_share=round(per_service["veg"].sum() / per_service["n"].sum(), 3),
                        **{f"pct_{family}": round((per_service[family] > 0).mean(), 3) for family in FAMILY_NAMES}))
by_hall = pd.DataFrame(by_hall)
by_hall.to_csv(CHART_DATA / "veg_protein_by_hall_fall.csv", index=False)
print("\n== by hall, fall terms")
print(by_hall.to_string(index=False))
