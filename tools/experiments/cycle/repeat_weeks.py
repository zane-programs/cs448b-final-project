"""Were weeks of the 2024-25 cycle repeated (the cycle paused for a week by serving the same menu again)?

(1) For each hall-day from 6 January to 15 June 2025 (rotating lunch and dinner dishes, each
marked with its meal), the Jaccard with the same hall 7 days earlier, for the weeks of 5 May and
9 June 2025 (the suspected repeats) against all other weeks. A repeated week scores high.
(2) Official data only: kevintran (6 to 29 May 2025) against flammingfrost (17 to 29 March 2025),
at lags 49, 56, 63 and 70 days. With a 28-day cycle and no repeat, 56 days lines up the same cycle
days; one repeated week in between moves the match to 63.

    uv run tools/experiments/cycle/repeat_weeks.py

Ported from analysis/cycle/repeat_weeks.py (old table).
"""
import numpy as np
import pandas as pd

from common import hall_days, jaccard, load, rotating_services

T = pd.Timestamp

menu = load()
lunch_dinner = menu[menu["meal"].isin(["Lunch", "Dinner"])]

# (1) one week back, spring 2025
by_hall = hall_days(rotating_services(lunch_dinner))
rows = []
for hall, by_date in by_hall.items():
    for date, dishes in by_date.items():
        if not (T("2025-01-06") <= date <= T("2025-06-15")):
            continue
        week_before = by_date.get(date - pd.Timedelta(days=7))
        if week_before:
            rows.append((hall, date, jaccard(dishes, week_before)))
one_week = pd.DataFrame(rows, columns=["hall", "dt", "jaccard_7"])
in_may = (one_week["dt"] >= "2025-05-05") & (one_week["dt"] <= "2025-05-11")
in_june = (one_week["dt"] >= "2025-06-09") & (one_week["dt"] <= "2025-06-15")
one_week["week"] = np.where(in_may, "May 5-11 (repeat?)", np.where(in_june, "Jun 9-15 (repeat?)", "other weeks"))
print(one_week.pivot_table(index="hall", columns="week", values="jaccard_7", aggfunc="mean").round(2))
print(one_week.groupby("week")["jaccard_7"].agg(["mean", "size"]).round(2))

# (2) official only. The always-on flag is the term's, so it is the same as in (1).
official = lunch_dinner[lunch_dinner["source"].isin(["kevintran", "flammingfrost"])]
official_by_hall = hall_days(rotating_services(official))
rows = []
for hall, by_date in official_by_hall.items():
    for date, dishes in by_date.items():
        if date < T("2025-05-01"):
            continue  # only kevintran days look back
        for lag in (49, 56, 63, 70):
            earlier = by_date.get(date - pd.Timedelta(days=lag))
            if earlier is not None:
                rows.append((hall, date, lag, jaccard(dishes, earlier)))
by_lag = pd.DataFrame(rows, columns=["hall", "dt", "lag", "jaccard"])
print("official only, kevintran against flammingfrost: mean Jaccard by lag (n hall-days)")
print(by_lag.groupby("lag")["jaccard"].agg(["mean", "size"]).round(3))
