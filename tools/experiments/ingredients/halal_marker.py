"""Halal information in fall 2026: the published is_halal tag against "[ HALAL ]" / "(non-halal)" in the ingredients.

By week, for in-scope rows of the official site (neilmin, then this project's collector): how
many rows carry the tag, how many say halal or non-halal in their ingredient string, and those
counts as a share of the rows that are not vegetarian. Then, from 2026-11-06, how many chicken,
beef, pork and lamb dishes are marked halal or non-halal in their strings.

    uv run tools/experiments/ingredients/halal_marker.py

Writes data/build/experiments/ingredients/halal_by_week.csv.

Ported from analysis/ingredients/halal_marker.py (old table). The marker regexes are the
script's own and are kept. Changes:
- "Meat" rows are final_vegetarian == 'no' (v1's label); the old rule was the old classifier's
  inferred_vegetarian == 'no'.
- v1's is_halal is NULL where the source did not emit the tag that day, so tag_present counts
  rows whose tag is not NULL.
- The weeks end on the last day captured on the day itself (no forecasts).
"""
import pandas as pd

from experiments.shared import DEFAULT_SCOPE
from experiments.ingredients.common import OFFICIAL_2026, OUT, menu, show_all

show_all()
sources = ", ".join(f"'{source}'" for source in OFFICIAL_2026)
rows = menu(f"{DEFAULT_SCOPE} AND ingredients IS NOT NULL AND source IN ({sources})",
            "date, hall, meal, dish_key, dish_name, ingredients, is_halal, final_vegetarian")
lower = rows.ingredients.str.lower()
rows["text_halal"] = lower.str.contains(r"\[\s*halal\s*\]|\bhalal (?:beef|chicken|lamb|goat|meat)|^halal\b")
rows["text_non_halal"] = lower.str.contains(r"non-?\s?halal|not halal")
rows["meat"] = rows.final_vegetarian.eq("no")
rows["week"] = rows.dt.dt.to_period("W-SUN").dt.start_time.dt.date.astype(str)

weekly = rows.groupby("week").agg(
    rows=("dish_key", "size"), meat_rows=("meat", "sum"),
    tag_present=("is_halal", lambda tags: tags.notna().sum()),
    tag_true=("is_halal", lambda tags: (tags == True).sum()),  # noqa: E712  (NULL is neither)
    text_halal=("text_halal", "sum"), text_non_halal=("text_non_halal", "sum"))
weekly["text_halal_share_of_meat"] = (weekly.text_halal / weekly.meat_rows).round(3)
# Not a share of meat rows (tagged rows include vegetarian dishes); kept as the old script had it.
weekly["tag_true_per_meat_row"] = (weekly.tag_true / weekly.meat_rows).round(3)
print(weekly.to_string())
weekly.to_csv(OUT / "halal_by_week.csv")

print("\n## First strings that mark a dish halal")
print(rows[rows.text_halal].drop_duplicates("dish_key")[["date", "dish_name", "ingredients"]].head(12).to_string())

# From 2026-11-06 (when the collector's strings carry the markers), by the meat in the dish name.
recent = rows[rows.dt >= pd.Timestamp("2026-11-06")]
for meat, pattern in [("chicken", r"\bchicken\b"), ("beef", r"\bbeef\b"), ("pork", r"\bpork|bacon|ham\b"),
                      ("lamb", r"\blamb\b")]:
    named = recent[recent.dish_name.str.lower().str.contains(pattern) & recent.meat]
    print(f"{meat}: dishes {named.dish_key.nunique()} | marked halal {named[named.text_halal].dish_key.nunique()}"
          f" | marked non-halal {named[named.text_non_halal].dish_key.nunique()}")
