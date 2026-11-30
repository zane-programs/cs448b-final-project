"""When did the cycle length change? Week by week, which lag (21, 28 or 35 days) repeats the menu best?

For each hall-day (the rotating lunch and dinner dishes of a hall on one date, pooled without the
meal, which is robust to Stanfood days whose meal labels are rotated), the share also served at
the same hall 7, 14, ..., 70 days earlier. The weekly mean of those shares shows when the best lag
moves from one cycle length to the next.

Writes transition_weekly.csv (hall x week, one column per lag) and prints the week-by-week overlap
at lags 21, 28 and 35 for Arrillaga (the only hall before March 2024) and for the other halls
pooled. transition_perhall.py prints a compact grid per hall from the file.

    uv run tools/experiments/cycle/transition.py

Ported from analysis/cycle/transition.py (old table). `both_official` (both hall-days have an
official or entree.today row) is kept in the per-pair frame as in the old script, which did not
use it further either.
"""
import pandas as pd

from common import OUT, hall_days, load, overlap_share, rotating_services

LAGS = (7, 14, 21, 28, 35, 42, 49, 56, 63, 70)

menu = load()
lunch_dinner = menu[menu["meal"].isin(["Lunch", "Dinner"])]
by_hall = hall_days(rotating_services(lunch_dinner), prefix_meal=False)
hall_day_is_official = lunch_dinner.groupby(["hall", "dt"])["is_official"].max()

rows = []
for hall, by_date in by_hall.items():
    for date, dishes in by_date.items():
        for lag in LAGS:
            earlier_date = date - pd.Timedelta(days=lag)
            earlier = by_date.get(earlier_date)
            if earlier is None:
                continue
            both_official = bool(hall_day_is_official[(hall, date)] and hall_day_is_official[(hall, earlier_date)])
            rows.append((hall, date, lag, overlap_share(dishes, earlier), both_official))
pairs = pd.DataFrame(rows, columns=["hall", "dt", "lag", "overlap", "both_official"])
pairs["week"] = pairs["dt"] - pd.to_timedelta(pairs["dt"].dt.day_of_week, unit="D")  # the Monday of its week

weekly = pairs.groupby(["hall", "week", "lag"])["overlap"].mean().unstack("lag")
weekly.to_csv(OUT / "transition_weekly.csv")


def with_best_lag(table: pd.DataFrame) -> pd.DataFrame:
    """Keep lags 21, 28, 35, drop empty weeks, and name the lag with the highest overlap."""
    table = table[[21, 28, 35]].dropna(how="all").copy()
    table["best"] = table.fillna(-1).idxmax(axis=1)
    return table


print("### Arrillaga, 2022-05 to 2024-12")
arrillaga = weekly.loc["Arrillaga"]
print(with_best_lag(arrillaga[(arrillaga.index >= "2022-05-01") & (arrillaga.index <= "2024-12-31")]).round(2).to_string())

print("### all halls except Arrillaga, pooled")
others = pairs[pairs["hall"] != "Arrillaga"].groupby(["week", "lag"])["overlap"].mean().unstack("lag")
print(with_best_lag(others).round(2).to_string())
