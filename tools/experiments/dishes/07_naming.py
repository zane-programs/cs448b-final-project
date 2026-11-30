"""Has the menu become more generic? The share of lunch and dinner lines that are template names
("Soup of the Day", "Composed Salad", "Craveable Grains", placeholders ...), the length of the
other names, named dishes per service, and how often marketing adjectives (crispy, creamy,
plant-forward ...) appear, each measured inside one source.

The unit is a dish row in one source's own menus (before the pipeline keeps one source per
service). Placeholder names are kept here, because they are template names too.

    uv run tools/experiments/dishes/07_naming.py

Ported from analysis/dishes/07_naming.py (old table). Changes of method: each source's rows come
from common.source_rows_in_scope(include_placeholders=True) instead of service_validity == 'ok'
(forecasts left out, fragments of 3 dishes or fewer left out); the official site is neilmin and
collector (the old own_collector). The template pattern is the old one, unchanged.
Writes chart_data/generic_name_share_monthly.csv to data/build/experiments/dishes/.
"""
import re

import pandas as pd

from common import CHART_DATA, source_rows_in_scope

pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 200)

FAMILY = {"stanfood": "stanfood", "entree_today": "entree", "neilmin": "official", "collector": "official"}
rows = source_rows_in_scope(sources=list(FAMILY), include_placeholders=True)
rows = rows[rows["meal"].isin(["Lunch", "Dinner"])].copy()
rows["family"] = rows["source"].map(FAMILY)
# neilmin and the collector both copy the official site; where both list a service, count it once.
rows = rows.drop_duplicates(["family", "date", "hall", "meal", "dish_key"])

TEMPLATE = re.compile(
    r"of the day|composed salad|craveable grains|flavor forward legumes|grilled vegan|vegetable board|"
    r"seasonal (?:steamed|roasted) vegetables|chef'?s choice|chefs dinner special|assorted|handmade pizza|"
    r"^pasta$|^marinara sauce$|^alfredo sauce$|^pesto sauce$|performance bar")
rows["generic"] = rows["dish_key"].str.contains(TEMPLATE) | rows["is_placeholder"]
rows["words"] = rows["dish_key"].str.split().str.len()
named = rows[~rows["generic"]]

by_year = rows.groupby(["family", "ay"])
print("Lunch + dinner rows by source family and academic year (ay 2025 = Aug 2025 to Jul 2026):")
print(pd.DataFrame({
    "n": by_year.size(),
    "generic_%": by_year["generic"].mean().mul(100).round(1),
    "mean_words_named": named.groupby(["family", "ay"])["words"].mean().round(2),
    "named_dishes_per_service": named.groupby(["family", "ay", "date", "hall", "meal"]).size()
                                     .groupby(["family", "ay"]).mean().round(1),
}).to_string())

# The same services in both sources, 2026-09-15 to 11-01.
window = rows[(rows["dt"] >= "2026-09-15") & (rows["dt"] <= "2026-11-01") & rows["family"].isin(["stanfood", "official"])]
n_families = window.groupby(["date", "hall", "meal"])["family"].nunique()
both = window.set_index(["date", "hall", "meal"]).loc[n_families[n_families == 2].index].reset_index()
print("\nSame services in both, 2026-09-15 to 11-01:")
print(both.groupby("family").agg(n=("generic", "size"), generic=("generic", "mean"), words=("words", "mean")).round(3).to_string())

arrillaga = rows[rows["hall"] == "Arrillaga"]
print("\nArrillaga generic % by source family x academic year:")
print(arrillaga.groupby(["family", "ay"])["generic"].mean().mul(100).round(1).unstack(0).to_string())

monthly = rows.groupby(["family", "ym"]).agg(
    n=("generic", "size"), generic_pct=("generic", lambda generic: round(100 * generic.mean(), 2)),
    words=("words", "mean")).reset_index()
monthly.to_csv(CHART_DATA / "generic_name_share_monthly.csv", index=False)
print("\nStanfood by month:")
print(monthly[monthly["family"] == "stanfood"].to_string(index=False))
print("\nOfficial site by month:")
print(monthly[monthly["family"] == "official"].to_string(index=False))

# Which template names drive the rise: rows per 100 Stanfood services, by academic year.
stanfood = rows[rows["family"] == "stanfood"]
services_per_year = stanfood[["date", "hall", "meal", "ay"]].drop_duplicates().groupby("ay").size()
per_100_services = (stanfood[stanfood["generic"]].groupby(["ay", "dish_key"]).size().unstack(0).fillna(0)
                    .div(services_per_year).mul(100).round(1))
print("\nTemplate names by academic year (Stanfood, rows per 100 services):")
print(per_100_services.sort_values(2025, ascending=False).head(20).to_string())

ADJECTIVES = ["creamy", "crispy", "spicy", "smoked", "smoky", "zesty", "fiery", "tasty", "sizzlin'", "homestyle",
              "rustic", "garlicky", "lemony", "sweet", "savory", "classic", "fresh", "house", "homemade", "handmade",
              "street", "loaded", "sticky", "charred", "blistered", "caramelized", "braised", "roasted", "grilled",
              "fried", "sauteed", "plant-forward", "plant powered", "craveable", "flavor forward"]
shares = []
for adjective in ADJECTIVES:
    pattern = re.compile(r"(?<![a-z])" + re.escape(adjective) + r"(?![a-z])")
    has_word = rows["dish_key"].str.contains(pattern)
    shares.append(has_word.groupby([rows["family"], rows["ay"]]).mean().mul(100).round(2).rename(adjective))
print("\nAdjective share of lunch + dinner rows (%), by source family and academic year:")
print(pd.concat(shares, axis=1).T.to_string())
print(f"\nwrote {CHART_DATA / 'generic_name_share_monthly.csv'}")
