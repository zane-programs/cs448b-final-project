"""Do seasonal produce and dish words follow the seasons? For each word group (pumpkin, squash,
asparagus, strawberry, soups, salads ...), the share of services (date, hall, meal) that list
at least one dish whose name contains it, by calendar month, all years pooled and by year.

    uv run tools/experiments/dishes/04_seasonality.py

Ported from analysis/dishes/04_seasonality.py (old table). Change of method: rows are the v1
default scope (which, like the old script's choice, keeps services whose schedule is unknown).
Writes chart_data/seasonal_terms_by_month.csv to data/build/experiments/dishes/.
"""
import re

import pandas as pd

from common import CHART_DATA, load

pd.set_option("display.width", 250)

rows = load()
rows["year"] = rows["dt"].dt.year
services = rows[["date", "hall", "meal", "year", "month"]].drop_duplicates(["date", "hall", "meal"])

# label -> regular expression on the lower-cased name
TERMS = {
    "pumpkin": "pumpkin",
    "butternut/kabocha/squash": "butternut|kabocha|squash|calabaza",
    "sweet potato/yam": "sweet potato|yam",
    "cranberry": "cranberr",
    "apple": "apple(?! sausage)",
    "peppermint/candy cane": "peppermint|candy cane|eggnog|gingerbread",
    "asparagus": "asparagus",
    "strawberry": "strawberr",
    "peach": "peach",
    "corn": "\\bcorn\\b(?! ?bread|dog|tortilla|meal)|elote|esquites",
    "tomato (fresh)": "heirloom|caprese|cherry tomato",
    "zucchini": "zucchini",
    "brussels": "brussel",
    "persimmon": "persimmon",
    "soup/stew (named)": "(?<!of the day)\\b(?:soup|bisque|chowder|stew|chili|pozole|posole|gumbo|pho|ramen|congee|jook|harira)\\b",
    "cold/salad dish": "salad|gazpacho|poke|ceviche|cold noodle|slaw",
    "grill/bbq": "bbq|barbecue|grilled|kebab|souvlaki",
}
PRINT_BY_YEAR = ["pumpkin", "butternut/kabocha/squash", "asparagus", "strawberry", "soup/stew (named)",
                 "cold/salad dish", "peppermint/candy cane", "sweet potato/yam", "corn"]

monthly = []
for label, pattern in TERMS.items():
    # "Soup of the Day" is a station, not a named soup.
    hits = rows[rows["dish_key"].str.contains(re.compile(pattern)) & rows["dish_key"].ne("soup of the day")]
    hit_services = hits[["date", "hall", "meal"]].drop_duplicates().assign(hit=1)
    marked = services.merge(hit_services, on=["date", "hall", "meal"], how="left").fillna({"hit": 0})
    monthly.append(marked.groupby("month")["hit"].mean().mul(100).round(2).rename(label))
    if label in PRINT_BY_YEAR:
        recent = marked[marked["year"].isin([2024, 2025, 2026])]
        print(f"\n{label}: % of services by month x year")
        print(recent.groupby(["year", "month"])["hit"].mean().mul(100).round(1).unstack().to_string())

by_month = pd.DataFrame(monthly)
print("\nAll years pooled: % of services listing the word, by calendar month")
print(by_month.to_string())
peak = by_month.idxmax(axis=1)
ratio = (by_month.max(axis=1) / by_month.min(axis=1).clip(lower=0.05)).round(1)   # trough floored at 0.05%
print("\npeak month and peak/trough ratio:")
print(pd.DataFrame({"peak": peak, "ratio": ratio}).to_string())

by_month.T.reset_index().rename(columns={"index": "month"}).to_csv(CHART_DATA / "seasonal_terms_by_month.csv", index=False)
print(f"\nwrote {CHART_DATA / 'seasonal_terms_by_month.csv'}")
