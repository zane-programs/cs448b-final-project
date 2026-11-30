"""What share of lunch and dinner dishes belongs to each cuisine, by hall, meal and academic
year, once always-on dishes (stations and staples) are set aside?

The unit is a dish row (one dish listed at one date, hall and meal) at lunch or dinner. Cuisine
comes from the dish name by the rules in cuisine_lexicon.csv (cuisine.py). "Named" rows are
those with a cuisine: neither 'Generic staple/side' nor 'Unclassified'.

    uv run tools/experiments/dishes/02_cuisine.py

Ported from analysis/dishes/02_cuisine.py (old table). Change of method: a "staple" was a dish
in at least 30% of its hall's services of that meal in that academic year; it is now the v1
`is_always_on` (at least half of 20 or more services of that hall, term and meal). Fewer dishes
are always-on than were staples, so more rows count as rotating.
Writes to data/build/experiments/dishes/: dish_cuisine_map.csv, _dishes_with_cuisine.parquet
(the rows with their cuisine, read by 02b and 09) and chart_data/cuisine_share_hall_ay.csv.
"""
import pandas as pd

from common import CHART_DATA, OUT, load
from cuisine import classify

pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 30)

rows = load()

# Classify each distinct name once.
cuisine_of = {key: classify(key) for key in rows["dish_key"].unique()}
rows["cuisine"] = rows["dish_key"].map(lambda key: cuisine_of[key][0])
rows["subcuisine"] = rows["dish_key"].map(lambda key: cuisine_of[key][1])

cuisine_map = pd.DataFrame([(key, *answer) for key, answer in cuisine_of.items()],
                           columns=["dish_key", "cuisine", "subcuisine", "matched"])
cuisine_map["rows"] = cuisine_map["dish_key"].map(rows["dish_key"].value_counts())
cuisine_map.sort_values(["rows", "dish_key"], ascending=[False, True]).to_csv(OUT / "dish_cuisine_map.csv", index=False)

# The rows with their cuisine, for 02b_cuisine_audit.py and 09_chart_data.py.
keep = ["date", "dt", "ay", "month", "ym", "term", "hall", "meal", "dish_key", "dish_name", "source",
        "source_tier", "is_always_on", "cuisine", "subcuisine"]
rows[keep].to_parquet(OUT / "_dishes_with_cuisine.parquet", index=False)

print(f"always-on share of rows: {rows['is_always_on'].mean():.3f}")
lunch_dinner = rows[rows["meal"].isin(["Lunch", "Dinner"])]
rotating = lunch_dinner[~lunch_dinner["is_always_on"]]
print(f"lunch + dinner rows: {len(lunch_dinner):,}   rotating (not always-on): {len(rotating):,}")

print("\nCuisine share, all lunch + dinner rows vs rotating ones:")
print(pd.concat([lunch_dinner["cuisine"].value_counts(normalize=True).rename("all_lunch_dinner"),
                 rotating["cuisine"].value_counts(normalize=True).rename("rotating")], axis=1).round(3).to_string())

print("\nMost frequent unclassified rotating dishes:")
print(rotating[rotating["cuisine"] == "Unclassified"]["dish_key"].value_counts().head(40).to_string())
print("\nMost frequent generic rotating dishes:")
print(rotating[rotating["cuisine"] == "Generic staple/side"]["dish_key"].value_counts().head(25).to_string())

# "Cuisine identity" is measured among named dishes only, so generic sides do not dilute it.
named = rotating[~rotating["cuisine"].isin(["Generic staple/side", "Unclassified"])]
print(f"\nnamed (cuisine-classified) rotating lunch + dinner rows: {len(named):,} ({len(named) / len(rotating):.3f} of rotating)")

by_hall = pd.crosstab(named["hall"], named["cuisine"], normalize="index").round(3)
print("\nCuisine share by hall (named rotating lunch + dinner, all years pooled):")
print(by_hall.to_string())
print("\nrows per hall:", named["hall"].value_counts().to_dict())

lift = (by_hall / named["cuisine"].value_counts(normalize=True)).round(2)
print("\nLift (hall share / share over all halls):")
print(lift.to_string())

# Within one source, so a change of source cannot pass for a change of menu.
stanfood = named[named["source"] == "stanfood"]
print("\nStanfood rows only: cuisine share by academic year (ay 2024 = Aug 2024 to Jul 2025)")
print(pd.crosstab(stanfood["ay"], stanfood["cuisine"], normalize="index").round(3).to_string())
print(stanfood["ay"].value_counts().sort_index().to_dict())

arrillaga = named[named["hall"] == "Arrillaga"]
print("\nArrillaga cuisine share by academic year (sources mixed, counts below):")
print(pd.crosstab(arrillaga["ay"], arrillaga["cuisine"], normalize="index").round(3).to_string())
print(pd.crosstab(arrillaga["ay"], arrillaga["source"]).to_string())

print("\nIndian/South Asian share of named rotating lunch + dinner rows, hall x academic year:")
print(pd.crosstab(named["hall"], named["ay"], values=named["cuisine"].eq("Indian/South Asian"),
                  aggfunc="mean").round(3).to_string())

southeast_asian = named[named["cuisine"] == "Southeast Asian"]
print("\nSoutheast Asian subcuisines by hall (rows):")
print(pd.crosstab(southeast_asian["hall"], southeast_asian["subcuisine"].replace("", "generic")).to_string())

print("\nBy meal (named rotating):")
print(pd.crosstab(named["meal"], named["cuisine"], normalize="index").round(3).to_string())

# Chart-ready table: cuisine share by hall x academic year, with both denominators and the sources.
table = named.groupby(["hall", "ay", "cuisine"]).size().rename("rows").reset_index()
table["denom_named"] = table.groupby(["hall", "ay"])["rows"].transform("sum")
table = table.join(rotating.groupby(["hall", "ay"]).size().rename("denom_rotating"), on=["hall", "ay"])
table["share_of_named"] = (table["rows"] / table["denom_named"]).round(4)
sources = rotating.groupby(["hall", "ay"])["source"].agg(
    lambda column: ";".join(f"{source}:{n}" for source, n in column.value_counts().items())).rename("sources")
table = table.join(sources, on=["hall", "ay"])
table.to_csv(CHART_DATA / "cuisine_share_hall_ay.csv", index=False)
print(f"\nwrote {OUT / 'dish_cuisine_map.csv'}, {OUT / '_dishes_with_cuisine.parquet'}, {CHART_DATA / 'cuisine_share_hall_ay.csv'}")
