"""For each hall-day, which earlier day of the same hall (1 to 400 days back) served the most similar menu?

Hall-day = rotating lunch and dinner dishes, each marked with its meal; hall-days with fewer than
3 are skipped. The lag of the best match shows the cycle, and its jumps show where the cycle was
reset or paused (after a break, the best match is one cycle plus the length of the pause back).

Writes bestmatch_daily.csv: per hall-day, the three best earlier days (lag and Jaccard), and
whether the hall-day has an official or entree.today row. Prints the number of hall-days.

    uv run tools/experiments/cycle/bestmatch.py

Ported from analysis/cycle/bestmatch.py (old table).
"""
import pandas as pd

from common import OUT, hall_days, jaccard, load, rotating_services

MAX_LAG = 400
MIN_DISHES = 3

menu = load()
lunch_dinner = menu[menu["meal"].isin(["Lunch", "Dinner"])]
by_hall = hall_days(rotating_services(lunch_dinner))
hall_day_is_official = lunch_dinner.groupby(["hall", "dt"])["is_official"].max()

rows = []
for hall, by_date in by_hall.items():
    dates = sorted(by_date)
    for i, date in enumerate(dates):
        dishes = by_date[date]
        if len(dishes) < MIN_DISHES:
            continue
        candidates = [(jaccard(dishes, by_date[earlier]), (date - earlier).days, earlier)
                      for earlier in dates[:i] if (date - earlier).days <= MAX_LAG]
        if not candidates:
            continue
        top = sorted(candidates, reverse=True)[:3]
        row = dict(hall=hall, date=date.date(), weekday=date.day_name()[:3], n_dishes=len(dishes),
                   official=bool(hall_day_is_official[(hall, date)]),
                   lag1=top[0][1], jaccard1=round(top[0][0], 2), match1=top[0][2].date())
        row["lag2"] = top[1][1] if len(top) > 1 else None
        row["jaccard2"] = round(top[1][0], 2) if len(top) > 1 else None
        row["lag3"] = top[2][1] if len(top) > 2 else None
        rows.append(row)
best = pd.DataFrame(rows)
best.to_csv(OUT / "bestmatch_daily.csv", index=False)
print("hall-days matched:", len(best))
