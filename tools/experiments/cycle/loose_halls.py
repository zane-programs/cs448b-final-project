"""Why do some halls repeat less on the 35-day cycle? Where else did their rotating dishes appear?

For each hall-day from 15 September 2025 (rotating lunch and dinner dishes, pooled without the
meal) that has a hall-day at the same hall 35 days earlier, the share of its dishes that were:
  same_hall_d35        served by the same hall 35 days earlier
  any_hall_d35         served by any hall 35 days earlier
  other_hall_same_day  served by another hall the same day
  same_hall_last70d    served by the same hall at some point in the previous 70 days
  same_hall_ever       served by the same hall at any earlier date since 15 September 2025
A hall that reuses dishes but not on the 35-day grid scores low on the first and high on the last.

Writes loose_halls.csv (one row per hall-day) and prints the means by academic year and hall.

    uv run tools/experiments/cycle/loose_halls.py

Ported from analysis/cycle/loose_halls.py (old table).
"""
from collections import defaultdict

import numpy as np
import pandas as pd

from common import OUT, academic_year, ay_label, hall_days, load, rotating_services

menu = load()
recent = menu[menu["meal"].isin(["Lunch", "Dinner"]) & (menu["dt"] >= "2025-09-15")]
rotating = rotating_services(recent)
by_hall = hall_days(rotating, prefix_meal=False)

halls_serving = defaultdict(lambda: defaultdict(set))  # date -> dish -> halls that served it
for hall, by_date in by_hall.items():
    for date, dishes in by_date.items():
        for dish in dishes:
            halls_serving[date][dish].add(hall)

rows = []
for hall, by_date in by_hall.items():
    dates_served = defaultdict(list)  # dish -> earlier dates at this hall
    for date in sorted(by_date):
        dishes = by_date[date]
        date_35 = date - pd.Timedelta(days=35)
        if date_35 in by_date:
            rows.append(dict(
                hall=hall, date=date.date(), ay=ay_label(academic_year(date)), n_dishes=len(dishes),
                same_hall_d35=len(dishes & by_date[date_35]) / len(dishes),
                any_hall_d35=np.mean([dish in halls_serving[date_35] for dish in dishes]),
                other_hall_same_day=np.mean([len(halls_serving[date][dish] - {hall}) > 0 for dish in dishes]),
                same_hall_last70d=np.mean([any((date - earlier).days <= 70 for earlier in dates_served[dish])
                                           for dish in dishes]),
                same_hall_ever=np.mean([len(dates_served[dish]) > 0 for dish in dishes]),
            ))
        for dish in dishes:
            dates_served[dish].append(date)
hall_day_shares = pd.DataFrame(rows)
hall_day_shares.to_csv(OUT / "loose_halls.csv", index=False)

columns = ["n_dishes", "same_hall_d35", "any_hall_d35", "other_hall_same_day", "same_hall_last70d", "same_hall_ever"]
print(hall_day_shares.groupby(["ay", "hall"])[columns].mean().round(2))
