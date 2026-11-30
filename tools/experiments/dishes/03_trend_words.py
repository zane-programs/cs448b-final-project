"""When did trend words (gochujang, birria, hot honey, plant-forward ...) first and last appear in
dish names, and is a first or last date just a source starting or stopping?

For each word: rows and distinct dishes that carry it, the first and last date with source and
hall, whether either date is within 21 days of a source boundary, the share of services per
academic year that list it, and two overlap checks: in a window where two sources list the same
services, how many rows of each source carry the word.

    uv run tools/experiments/dishes/03_trend_words.py

Ported from analysis/dishes/03_trend_words.py (old table). Changes of method: rows are the v1
default scope (which, like the old script's choice, keeps services whose schedule is unknown and
weekend breakfasts that are probably brunch); the overlap checks read each source's own rows
through common.source_rows_in_scope() (forecasts left out). The 2026 overlap window keeps its
old dates (Stanfood vs neilmin, 2026-09-15 to 11-01), although v1 Stanfood runs to 2026-11-11.
Writes trend_terms.csv to data/build/experiments/dishes/.
"""
import re

import pandas as pd

from common import OUT, count_services, load, source_rows_in_scope

pd.set_option("display.width", 400)
pd.set_option("display.max_rows", 200)

rows = load()
source_rows = source_rows_in_scope(sources=["stanfood", "entree_today", "neilmin", "collector"])

BOUNDARIES = {"stanfood starts": "2024-03-27", "entree ends": "2024-12-12",
              "neilmin starts": "2026-09-15", "collector starts": "2026-11-01"}
# Each is a regular expression on the lower-cased name; it must start at a word boundary.
TERMS = ["gochujang", "birria", "hot honey", "harissa", "za'atar|zaatar|za’atar", "ube", "matcha", "chimichurri",
         "plant-forward|plant forward", "plant powered|plant-powered", "impossible", "beyond", "craveable",
         "flavor forward", "chick'n", "gardein", "jackfruit", "tempeh", "oat milk", "yuzu", "miso", "furikake",
         "chili crisp|chili oil", "tahini", "sumac", "sriracha", "bulgogi", "kimchi", "al pastor", "tinga",
         "elote|esquites", "pozole|posole", "pho", "ramen", "poke", "bao", "katsu", "tikka", "biryani|biriyani",
         "paneer", "jollof", "berbere", "shakshuka|shasukha", "pibil", "mole", "chorizo|soyrizo", "gnocchi", "burrata",
         "truffle", "nashville", "marry me", "smash", "loaded", "bowl", "avocado toast", "overnight oats", "chia",
         "acai|açaí", "quinoa", "farro", "kale", "cauliflower", "brussel", "sweet potato", "pumpkin", "butternut",
         "peppermint", "gingerbread", "cranberry", "asparagus", "strawberr", "kabocha", "persimmon", "fig",
         "pomegranate", "sizzlin", "tasty", "homestyle", "rustic", "zesty", "crispy", "creamy", "spicy",
         "smoky|smoked", "fiery", "street", "bar$|bar\\b", "station", "halal", "\\*not halal\\*", "allergen|allergy",
         "gluten-free|gluten free", "\\(branner\\)", "stanford farm|farm"]

# Services per academic year: the denominator of every per-year share.
services = rows[["date", "hall", "meal", "ay"]].drop_duplicates()
services_per_year = services.groupby("ay").size()

# The two windows in which two sources list the same services.
overlap_2026 = source_rows[(source_rows["dt"] >= "2026-09-15") & (source_rows["dt"] <= "2026-11-01")]
overlap_2024 = source_rows[(source_rows["hall"] == "Arrillaga")
                           & (source_rows["dt"] >= "2024-03-27") & (source_rows["dt"] <= "2024-11-03")]


def near_boundaries(first: pd.Timestamp, last: pd.Timestamp) -> str:
    """Source boundaries within 21 days of the first or the last date."""
    near = [label for label, boundary in BOUNDARIES.items()
            if abs((first - pd.Timestamp(boundary)).days) <= 21 or abs((last - pd.Timestamp(boundary)).days) <= 21]
    return ";".join(near)


results = []
for term in TERMS:
    pattern = re.compile(r"(?<![a-z])(?:" + term + r")")
    matches = rows[rows["dish_key"].str.contains(pattern)].sort_values(["dt", "hall"])
    if matches.empty:
        results.append({"term": term, "n": 0})
        continue
    first, last = matches.iloc[0], matches.iloc[-1]
    with_term = matches[["date", "hall", "meal", "ay"]].drop_duplicates().groupby("ay").size()
    share = (with_term / services_per_year * 100).reindex(services_per_year.index).fillna(0).round(2)
    result = {
        "term": term, "n": len(matches), "n_dishes": matches["dish_key"].nunique(),
        "first": first["date"], "first_src": first["source"], "first_hall": first["hall"],
        "last": last["date"], "last_src": last["source"], "near_boundary": near_boundaries(first["dt"], last["dt"]),
        "overlap26_sf": int(overlap_2026[overlap_2026["source"] == "stanfood"]["dish_key"].str.contains(pattern).sum()),
        "overlap26_nm": int(overlap_2026[overlap_2026["source"] == "neilmin"]["dish_key"].str.contains(pattern).sum()),
        "overlap24_sf": int(overlap_2024[overlap_2024["source"] == "stanfood"]["dish_key"].str.contains(pattern).sum()),
        "overlap24_ent": int(overlap_2024[overlap_2024["source"] == "entree_today"]["dish_key"].str.contains(pattern).sum()),
        "example": matches["dish_key"].value_counts().index[0],
    }
    result.update({f"pct_ay{year}": value for year, value in share.items()})
    results.append(result)

table = pd.DataFrame(results)
table.to_csv(OUT / "trend_terms.csv", index=False)
print(f"services per academic year: {services_per_year.to_dict()} (all: {count_services(rows):,})")
print(table.drop(columns=["example"]).to_string())
print(table[["term", "example"]].to_string())
print(f"\nwrote {OUT / 'trend_terms.csv'}")
