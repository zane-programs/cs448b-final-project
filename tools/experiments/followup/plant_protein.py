"""Which plant proteins and meat replacements were served at lunch and dinner, and how did the mix
change?

Each dish name gets at most one category (the first match in CATEGORIES): chick'n-style
analogues, Impossible / Beyond, crumbles and other "beef"/sausage analogues, tempeh, tofu,
jackfruit, mushroom or vegetable as meat, bean burgers and falafel. Generic template lines
(Craveable Grains, Flavor Forward Legumes, Grilled Vegan ...) and sauces are left out. Per term and
scope (Arrillaga; all halls from 2024-03-27; all halls except Branner): the share of lunches and
dinners with at least one dish of each category, and the mix of plant-protein servings. Then fall
2026 by hall, and the first and last dates of some product names.

    uv run tools/experiments/followup/plant_protein.py

Writes data/build/experiments/followup/chart_data/plant_protein_by_term.csv and plant_protein_by_hall_fall2026.csv.

Ported from analysis/followup/plant_protein.py (old table). Changes of method: rows are
common.lunch_dinner_rows() (v1 default scope); v1 terms instead of the old month-based terms.
"""
import re

import pandas as pd

from experiments.followup.common import CHART_DATA, lunch_dinner_rows, term_label, term_order

pd.set_option("display.width", 260)
pd.set_option("display.max_rows", 300)
pd.set_option("display.max_columns", 30)

# (category, kind, pattern on the dish name). First match wins.
CATEGORIES = [
    ("Chick'n-style analogue", "processed analogue",
     r"chick'?n|\"chicken\"|plant[- ]based (coconut curry )?chicken|vegan chicken|plant[- ]forward tenders|\"wings\"|vegan nuggets?"),
    ("Impossible / Beyond", "processed analogue", r"\bimpossible\b|\bbeyond\b"),
    ("Crumbles / \"beef\" / sausage-style", "processed analogue",
     r"crumble|\"beef\"|\"pork\"|\"chorizo\"|\"bolognese\"|\"meat|soyrizo|soy chorizo|"
     r"plant[- ]based (beef|burger|keema|shepherd|sausage|meat)|vegan (meatball|sausage|beef)|veggie (hot dog|picadillo|sausage)|"
     r"hearty veggie picadillo|giniling|plant[- ]forward (picadillo|\"?beef|bolognese|loco moco|keema)"),
    ("Tempeh", "whole food", r"\btempeh\b"),
    ("Tofu", "whole food", r"\btofu\b"),
    ("Jackfruit", "whole food", r"\bjackfruit\b"),
    ("Mushroom / vegetable as meat", "whole food",
     r"hongos|king oyster|portobello (steak|burger)|"
     r"mushroom (bourguignon|tinga|al pastor|bacon|steak|char siu|carnitas|shawarma|gyro|bulgogi|birria)|char siu mushroom|"
     r"\"scallop\"|cauliflower (steak|wing|\"|taco)|eggplant (steak|bacon)|beet poke|\"poke\""),
    ("Bean burger / falafel", "whole food",
     r"black bean burger|veggie burger|garden burger|bean patty|falafel|lentil meatball|chickpea (burger|patty)"),
]
CATEGORY_NAMES = [category for category, _kind, _pattern in CATEGORIES]
CATEGORY_PATTERNS = [(category, kind, re.compile(pattern)) for category, kind, pattern in CATEGORIES]


def category_of(name: str) -> tuple[str | None, str | None]:
    """(category, kind) of the first matching category, or (None, None)."""
    for category, kind, pattern in CATEGORY_PATTERNS:
        if pattern.search(name):
            return category, kind
    return None, None


rows = lunch_dinner_rows()
rows = rows[~rows["dish_key"].str.contains(r"\bsauce$|dressing|craveable grains|flavor forward legumes|grilled vegan", regex=True)].copy()
category_of_key = {key: category_of(key) for key in rows["dish_key"].unique()}
rows["cat"] = rows["dish_key"].map(lambda key: category_of_key[key][0])
rows["kind"] = rows["dish_key"].map(lambda key: category_of_key[key][1])
plant = rows[rows["cat"].notna()]

print("plant-protein dish-servings:", len(plant), "| distinct dishes:", plant["dish_key"].nunique())
print(plant.groupby("cat").agg(rows=("date", "size"), dishes=("dish_key", "nunique"), first=("date", "min"), last=("date", "max"),
                               halls=("hall", "nunique"), top=("dish_key", lambda keys: list(keys.value_counts().index[:4])))
      .sort_values("rows", ascending=False).to_string())

all_halls = rows["date"] >= "2024-03-27"
scopes = [
    ("Arrillaga", rows["hall"] == "Arrillaga"),
    ("All halls", all_halls),
    ("All halls exc. Branner", all_halls & (rows["hall"] != "Branner")),
]
tables = []
for scope_name, in_scope in scopes:
    base = rows[in_scope]
    scope_plant = base[base["cat"].notna()]
    services = base.groupby("term")["svc"].nunique()
    main_source = base.groupby("term")["source"].agg(lambda sources: sources.value_counts().index[0])
    terms = [term for term in term_order(base) if not term.endswith("Summer") and services[term] >= 30]

    presence = (scope_plant.groupby(["term", "cat"])["svc"].nunique().unstack(fill_value=0)
                .reindex(index=terms, columns=CATEGORY_NAMES).fillna(0).div(services.reindex(terms), axis=0).round(3))
    presence["any plant protein"] = (scope_plant.groupby("term")["svc"].nunique().reindex(terms) / services.reindex(terms)).round(3)
    analogues = scope_plant[scope_plant["kind"] == "processed analogue"]
    presence["processed analogue"] = (analogues.groupby("term")["svc"].nunique().reindex(terms) / services.reindex(terms)).round(3)
    presence["per meal"] = (scope_plant.groupby("term").size().reindex(terms) / services.reindex(terms)).round(2)
    presence["meals"] = services.reindex(terms)
    presence["source"] = main_source.reindex(terms)

    mix = scope_plant.groupby(["term", "cat"]).size().unstack(fill_value=0).reindex(index=terms, columns=CATEGORY_NAMES).fillna(0)
    mix = mix.div(mix.sum(axis=1), axis=0).round(3)
    for table in (presence, mix):
        table.index = [term_label(term) for term in terms]
    print(f"\n== {scope_name}: share of lunches/dinners with >=1 dish of each kind")
    print(presence.to_string())
    print(f"\n== {scope_name}: mix of plant-protein dish-servings")
    print(mix.to_string())
    for name, table in [("presence", presence), ("mix", mix)]:
        table = table.reset_index().rename(columns={"index": "term"})
        table.insert(0, "scope", scope_name)
        table["table"] = name
        tables.append(table)
pd.concat(tables).to_csv(CHART_DATA / "plant_protein_by_term.csv", index=False)

fall_2026 = plant[plant["date"] >= "2026-09-15"]
services_2026 = rows[rows["date"] >= "2026-09-15"].groupby("hall")["svc"].nunique()
print("\n== Fall 2026 by hall (share of lunches/dinners)")
by_hall = (fall_2026.groupby(["hall", "cat"])["svc"].nunique().unstack(fill_value=0)
           .reindex(columns=CATEGORY_NAMES).fillna(0).div(services_2026, axis=0).round(3))
by_hall["any"] = (fall_2026.groupby("hall")["svc"].nunique() / services_2026).round(3)
print(by_hall.to_string())
by_hall.to_csv(CHART_DATA / "plant_protein_by_hall_fall2026.csv")

# First and last appearance of some named products and ideas.
for label, pattern in [("Impossible", r"impossible"), ("Beyond (name)", r"\bbeyond\b"), ("tempeh", r"tempeh"),
                       ("jackfruit", r"jackfruit"), ("soyrizo", r"soyrizo|soy chorizo"), ("chick'n", r"chick'?n"),
                       ("\"beef\" in quotes", r"\"beef\""), ("seitan", r"seitan")]:
    named = plant[plant["dish_key"].str.contains(pattern, regex=True)]
    print(f"{label:20} first {named['date'].min()}  last {named['date'].max()}  servings {len(named)}")
