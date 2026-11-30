"""Arrillaga, winter 2024 (when the 21-day cycle became 28): which fall 2023 day does each day repeat?

For each Arrillaga hall-day from 6 January to 10 March 2024 (rotating lunch and dinner dishes,
each marked with its meal): the most similar hall-day of fall 2023 (2 October to 12 December, the
21-day cycle, anchored on Monday 18 September 2023), its 21-day cycle day, and the Jaccard with
the same hall 28 days earlier.

Writes winter2024_arrillaga.csv.

    uv run tools/experiments/cycle/winter2024.py

Ported from analysis/cycle/winter2024.py (old table).
"""
import pandas as pd

from common import OUT, hall_days, jaccard, load, rotating_services

T = pd.Timestamp
FALL_ANCHOR = T("2023-09-18")

menu = load()
arrillaga = menu[(menu["hall"] == "Arrillaga") & menu["meal"].isin(["Lunch", "Dinner"])]
by_date = hall_days(rotating_services(arrillaga))["Arrillaga"]
fall = {date: dishes for date, dishes in by_date.items() if T("2023-10-02") <= date <= T("2023-12-12")}

rows = []
for date in sorted(d for d in by_date if T("2024-01-06") <= d <= T("2024-03-10")):
    dishes = by_date[date]
    best_jaccard, best_fall_day = max((jaccard(dishes, fall_dishes), day) for day, fall_dishes in fall.items())
    four_weeks_before = by_date.get(date - pd.Timedelta(days=28))
    rows.append(dict(date=date.date(), weekday=date.day_name()[:3], best_fall_match=best_fall_day.date(),
                     fall_cycle_day=(best_fall_day - FALL_ANCHOR).days % 21 + 1, jaccard_fall=round(best_jaccard, 2),
                     jaccard_28d=round(jaccard(dishes, four_weeks_before), 2) if four_weeks_before else None))
winter = pd.DataFrame(rows)
winter.to_csv(OUT / "winter2024_arrillaga.csv", index=False)
print(winter.to_string(index=False))
