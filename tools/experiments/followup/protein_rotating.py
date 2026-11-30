"""Which protein families do the ROTATING lunch and dinner entrees name, per term? And which kinds
of seafood?

Standing entrees (on at least 30% of a hall and meal's services in the term, such as the daily
Grilled Chicken) are left out of the first table, so it shows what changes from day to day. Per
term and scope (Arrillaga; all halls from 2024-03-27): rotating entrees per service, and dishes
of each family per service. The second table is the share of lunches and dinners (all entrees,
all halls) that list a dish of each kind of seafood, read from the name. Summer terms and terms
with fewer than 30 services are left out.

    uv run tools/experiments/followup/protein_rotating.py

Writes data/build/experiments/followup/chart_data/protein_rotating_by_term.csv and seafood_species_by_term.csv.

Ported from analysis/followup/protein_rotating.py (old table). Changes of method: v1 terms
instead of the old month-based terms.
"""
import pandas as pd

from experiments.followup.common import CHART_DATA, FAMILY_NAMES, classified_rows, service_table, term_label, term_order

pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 30)

entrees = service_table(classified_rows())
rotating = entrees[~entrees["standing"]]
terms_in_order = term_order(entrees)

rows = []
for scope_name, scope_rows in [("Arrillaga", rotating[rotating["hall"] == "Arrillaga"]),
                               ("All halls", rotating[rotating["date"] >= "2024-03-27"])]:
    for term, term_rows in scope_rows.groupby("term"):
        per_service = term_rows.groupby(["date", "hall", "meal"])
        n_services = per_service.ngroups
        if n_services < 30 or term.endswith("Summer"):
            continue
        row = dict(scope=scope_name, term=term, label=term_label(term), services=n_services,
                   rot_entrees=round(per_service["dish_key"].nunique().mean(), 2))
        for family in FAMILY_NAMES:
            row[family + "_per_service"] = round(per_service[family].sum().mean(), 3)
        # A dish can count in two families ("Chicken & Sausage Gumbo"), so this is a count of
        # family mentions, not of dishes.
        row["meat_per_service"] = round(sum(row[family + "_per_service"] for family in FAMILY_NAMES), 2)
        row["veg_per_service"] = round(per_service["veg"].sum().mean(), 2)
        rows.append(row)
table = pd.DataFrame(rows)
table["term_position"] = table["term"].map(terms_in_order.index)
table = table.sort_values(["scope", "term_position"]).drop(columns="term_position")
table.to_csv(CHART_DATA / "protein_rotating_by_term.csv", index=False)
print(table.drop(columns=["term"]).to_string(index=False))

# Seafood by kind, from the name, among all entrees (standing included), all halls.
SEAFOOD_KINDS = {
    "salmon": r"salmon",
    "white fish (basa/tilapia/cod/pollock/catfish/swai)": r"basa|tilapia|\bcod\b|pollock|catfish|swai|white fish|\bfish\b",
    "shrimp": r"shrimp|prawn",
    "tuna/poke": r"tuna|poke",
    "other shellfish": r"clam|mussel|crab|scallop|calamari|squid|lobster",
}
all_halls = entrees[entrees["date"] >= "2024-03-27"]
seafood = all_halls[all_halls["seafood"]]
services_per_term = all_halls.groupby("term")["svc"].nunique()
shares = {kind: seafood[seafood["dish_key"].str.contains(pattern, regex=True)].groupby("term")["svc"].nunique() / services_per_term
          for kind, pattern in SEAFOOD_KINDS.items()}
shares["any seafood"] = seafood.groupby("term")["svc"].nunique() / services_per_term
species = pd.DataFrame(shares).round(3)
species = species.reindex([term for term in terms_in_order if term in species.index and not term.endswith("Summer")])
species.index = species.index.map(term_label)
print(species.to_string())
species.to_csv(CHART_DATA / "seafood_species_by_term.csv")
