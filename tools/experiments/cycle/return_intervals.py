"""How many days pass before a rotating dish comes back to the same hall and meal?

For every hall, meal and rotating dish, the gap in days between each pair of consecutive
appearances. A fixed cycle makes one gap (its length) much more common than the others.

Writes return_intervals.csv (one row per gap) and prints, for dinner, the share of gaps of exactly
1, 7, 14, 21, 28, 35 and 70 days per hall and academic year (gaps up to 120 days).
chart_tables.py turns the file into a histogram table.

    uv run tools/experiments/cycle/return_intervals.py

Ported from analysis/cycle/return_intervals.py (old table).
"""
from collections import defaultdict

import pandas as pd

from common import OUT, academic_year, load, rotating_services

rotating = rotating_services(load())

rows = []
for (hall, meal), by_date in rotating.items():
    dates_of_dish = defaultdict(list)
    for date in sorted(by_date):
        for dish in by_date[date]:
            dates_of_dish[dish].append(date)
    for dish, dates in dates_of_dish.items():
        for previous, current in zip(dates, dates[1:]):
            # A gap belongs to the academic year of the later appearance.
            rows.append((hall, meal, dish, previous.date(), current.date(), (current - previous).days,
                         academic_year(current)))
gaps = pd.DataFrame(rows, columns=["hall", "meal", "dish_key", "previous_date", "date", "gap_days", "ay"])
gaps.to_csv(OUT / "return_intervals.csv", index=False)


def summarize(group: pd.DataFrame) -> pd.Series:
    shares = {f"share_{days}d": round((group["gap_days"] == days).mean(), 3) for days in (1, 7, 14, 21, 28, 35, 70)}
    return pd.Series({"n_gaps": len(group), **shares,
                      "median": group["gap_days"].median(), "mode": group["gap_days"].mode()[0]})


# Longer gaps are mostly breaks and summers, not the cycle.
within_120 = gaps[gaps["gap_days"] <= 120]
dinner = within_120[within_120["meal"] == "Dinner"]
print(dinner.groupby(["hall", "ay"]).apply(summarize, include_groups=False).to_string())
