"""Which fish species were served at lunch and dinner, and when did one replace another?

The species comes from the dish name (first match in SPECIES); for a generic name ("Fish & Chips",
"Fried Fish Plate") from the ingredient list, where the row has one. Plant "fish" (tofu "salmon")
is left out. Per term and scope (Arrillaga; all halls from 2024-03-27): the share of lunches and
dinners that list each species, and the species mix of fish servings. Then fall 2026 by hall,
a monthly series of the white fish and salmon, and the last and first dates of the switches.

    uv run tools/experiments/followup/fish.py

Writes data/build/experiments/followup/chart_data/fish_species_by_term.csv and fish_species_monthly.csv.

Ported from analysis/followup/fish.py (old table). Changes of method: rows are
common.lunch_dinner_rows() (v1 default scope); v1 terms instead of the old month-based terms.
"""
import re

import numpy as np
import pandas as pd

from experiments.followup.common import CHART_DATA, lunch_dinner_rows, term_label, term_order

pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 300)
pd.set_option("display.max_columns", 30)

# First match wins, so the order matters: black cod before cod, rock fish before fish.
SPECIES = [
    ("tofu/plant 'fish'", r'tofu "salmon"|"fish"|"tuna"|vegan (fish|tuna|salmon)|plant[- ]based (fish|tuna)|chickpea "?tuna'),
    ("black cod (sablefish)", r"black cod|sablefish"),
    ("salmon", r"\bsalmon\b"),
    ("cod", r"\bcod\b"),
    ("basa/swai", r"\bbas+a\b|\bswai\b|pangasius"),
    ("tilapia", r"\btilapia\b"),
    ("pollock", r"\bpollo(c|ck)k?\b|\bpollack\b"),
    ("catfish", r"\bcatfish\b"),
    ("rockfish/snapper", r"\brock ?(fish|cod)\b|\bsnapper\b"),
    ("tuna/poke", r"\btuna\b|\bahi\b|\bpoke\b(?! bowl.*(tofu|edamame))"),
    ("other named fish", r"\bhalibut\b|\bmahi\b|\btrout\b|\bsea ?bass\b|\bbarramundi\b|\bsardine|\bmackerel\b|\bswordfish\b|"
                         r"\bhake\b|\bhaddock\b|\bflounder\b|\bbranzino\b"),
    ("unspecified fish", r"\bfish\b"),
]
SPECIES_PATTERNS = [(species_name, re.compile(pattern)) for species_name, pattern in SPECIES]


def species(text) -> str | None:
    """The first species whose pattern matches the text, or None."""
    lowered = (text or "").lower()
    for species_name, pattern in SPECIES_PATTERNS:
        if pattern.search(lowered):
            return species_name
    return None


rows = lunch_dinner_rows()
# Sauces, shakes, oyster mushrooms, posole and "sole" are not fish dishes, unless the name also says "fish".
not_fish = rows["dish_key"].str.contains(r"\bsauce$|fish sauce|oyster|\bshake\b|ice cream|posole|\bsole\b(?! fish)", regex=True)
rows = rows[~not_fish | rows["dish_key"].str.contains(r"\bfish\b(?! sauce)", regex=True)].copy()

rows["sp_name"] = rows["dish_key"].map(species)
generic = rows["sp_name"].eq("unspecified fish")
from_ingredients = rows["ingredients"].where(generic).map(lambda text: species(text) if isinstance(text, str) else None)
use_ingredients = generic & from_ingredients.notna() & (from_ingredients != "unspecified fish")
rows["sp"] = np.where(use_ingredients, from_ingredients, rows["sp_name"])
rows["sp_source"] = np.where(use_ingredients, "ingredients", "name")
fish = rows[rows["sp"].notna() & (rows["sp"] != "tofu/plant 'fish'")]

print("fish dish-servings:", len(fish), "| species from ingredients for generic names:", int((fish["sp_source"] == "ingredients").sum()))
print(fish.groupby("sp").agg(rows=("date", "size"), first=("date", "min"), last=("date", "max"), halls=("hall", "nunique"),
                             top=("dish_key", lambda keys: list(keys.value_counts().index[:3])))
      .sort_values("rows", ascending=False).to_string())

tables = []
for scope_name, scope_fish, base in [("Arrillaga", fish[fish["hall"] == "Arrillaga"], rows[rows["hall"] == "Arrillaga"]),
                                     ("All halls", fish[fish["date"] >= "2024-03-27"], rows[rows["date"] >= "2024-03-27"])]:
    services = base.groupby("term")["svc"].nunique()
    main_source = base.groupby("term")["source"].agg(lambda sources: sources.value_counts().index[0])
    terms = [term for term in term_order(base) if not term.endswith("Summer") and services[term] >= 30]

    with_species = scope_fish.groupby(["term", "sp"])["svc"].nunique().unstack(fill_value=0)
    presence = with_species.reindex(terms).fillna(0).div(services.reindex(terms), axis=0).round(3)
    presence["any fish"] = (scope_fish.groupby("term")["svc"].nunique().reindex(terms) / services.reindex(terms)).round(3)
    presence["meals"] = services.reindex(terms)
    presence["main_source"] = main_source.reindex(terms)
    presence.index = [term_label(term) for term in terms]
    print(f"\n== {scope_name}: share of lunches/dinners with each species")
    print(presence.to_string())

    servings = scope_fish.groupby(["term", "sp"]).size().unstack(fill_value=0)
    mix = servings.div(servings.sum(axis=1), axis=0).reindex(terms).fillna(0).round(3)
    mix.index = [term_label(term) for term in terms]
    print(f"\n== {scope_name}: species mix (share of fish dish-servings)")
    print(mix.to_string())

    table = presence.reset_index().rename(columns={"index": "term"})
    table.insert(0, "scope", scope_name)
    tables.append(table)
pd.concat(tables).to_csv(CHART_DATA / "fish_species_by_term.csv", index=False)

# Fall 2026 (the official site) by hall.
fall_2026 = fish[fish["date"] >= "2026-09-15"]
services_2026 = rows[rows["date"] >= "2026-09-15"].groupby("hall")["svc"].nunique()
print("\n== Fall 2026 by hall: share of lunches/dinners with species")
print(fall_2026.groupby(["hall", "sp"])["svc"].nunique().unstack(fill_value=0).div(services_2026, axis=0).round(3).to_string())

# Monthly, all halls: the white fish and salmon, to date the switches.
white_fish = fish[fish["sp"].isin(["basa/swai", "tilapia", "cod", "pollock", "catfish", "salmon"]) & (fish["date"] >= "2024-03-27")]
monthly = white_fish.assign(month=white_fish["date"].str[:7]).groupby(["month", "sp"])["svc"].nunique().unstack(fill_value=0)
all_halls = rows[rows["date"] >= "2024-03-27"]
services_per_month = all_halls.assign(month=all_halls["date"].str[:7]).groupby("month")["svc"].nunique()
monthly = monthly.div(services_per_month, axis=0).round(3)
print("\n== monthly, all halls: share of lunches/dinners")
print(monthly.to_string())
monthly.to_csv(CHART_DATA / "fish_species_monthly.csv")
print("\nlast basa:", fish[fish["sp"] == "basa/swai"]["date"].max(),
      "| first cod after basa era:", fish[(fish["sp"] == "cod") & (fish["date"] >= "2024-10-01")]["date"].min(),
      "| last tilapia (pre-2026):", fish[(fish["sp"] == "tilapia") & (fish["date"] < "2026-01-01")]["date"].max())
