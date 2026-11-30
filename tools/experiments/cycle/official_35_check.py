"""Inside the Stanfood-only year (academic year 2025-26), does official data confirm the 35-day cycle?

For every service from the official site (source_tier 1) between 15 September 2025 and 13
September 2026, the Jaccard of its rotating dishes with the Stanfood service of the same hall and
meal 28, 35 and 70 days earlier and later. If Stanfood shows the same cycle as the official site,
lag 35 (and 70) scores high and lag 28 low.

    uv run tools/experiments/cycle/official_35_check.py

Ported from analysis/cycle/official_35_check.py (old table). Partly ported. The old check rested
almost entirely on maleeka_sql, an official scrape of 8 to 14 November 2025 (54 hall-days at lag
35); maleeka is not a v1 source, and that week is supplied by Stanfood in v1, so that part cannot
be reproduced here. What remains is the one official service of the year, deanbarrow's (Wilbur
lunch, 15 February 2026). Change of method: the comparison is per service (same hall and meal), not
per hall-day, because that hall-day's dinner comes from Stanfood and pooling would mix the two.
"""
import pandas as pd

from common import jaccard, load, rotating_services

LAGS = (-70, -35, -28, 28, 35, 70)

menu = load()
year = menu[(menu["dt"] >= "2025-09-15") & (menu["dt"] <= "2026-09-13")]
rotating = rotating_services(year)
source_of = year.groupby(["hall", "meal", "dt"])["source"].first()
tier_of = year.groupby(["hall", "meal", "dt"])["source_tier"].first()

rows = []
for (hall, meal), by_date in rotating.items():
    for date, dishes in by_date.items():
        if tier_of[(hall, meal, date)] != 1:
            continue
        for lag in LAGS:
            other = date + pd.Timedelta(days=lag)
            if other in by_date and source_of[(hall, meal, other)] == "stanfood":
                rows.append((source_of[(hall, meal, date)], hall, meal, date.date(), lag, jaccard(dishes, by_date[other])))
pairs = pd.DataFrame(rows, columns=["official_source", "hall", "meal", "date", "lag", "jaccard"])
official_services = tier_of[tier_of == 1].index
print("official services in the year:", len(official_services))
for hall, meal, date in official_services:
    print("  ", source_of[(hall, meal, date)], hall, meal, date.date())
if pairs.empty:
    raise SystemExit("no official service with a Stanfood service at these lags")
pairs["abs_lag"] = pairs["lag"].abs()
print(pairs.to_string(index=False))
print(pairs.groupby(["official_source", "abs_lag"])["jaccard"].agg(["mean", "size"]).round(3))
