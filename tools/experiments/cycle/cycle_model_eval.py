"""Does the pause-aware cycle day predict the menu across a whole year, or does the menu drift?

For academic years 2024-25 and 2025-26 (common.REGIMES), every pair of hall-days at the same hall
in the same regime (rotating lunch and dinner dishes, each marked with its meal): the Jaccard of
the two, whether they fall on the same cycle day, and how many cycles apart they are. Pairs on the
same cycle day are all kept; pairs on different cycle days are a 5% random sample (there are
about L - 1 times as many, and only their mean is used).

Prints the mean Jaccard of same-cycle-day pairs by cycles apart, the mean for different cycle days,
same cycle day in fall versus spring and in fall versus fall, and same cycle day by hall.

Writes cycle_model_eval.csv (one row per kept pair).

    uv run tools/experiments/cycle/cycle_model_eval.py

Ported from analysis/cycle/cycle_model_eval.py (old table). Changes of method: the old sample was
drawn with Python's hash() of the pair, which changes from run to run (string hashing is
randomized per process), so its sample could not be reproduced; this one uses a seeded generator.
The season of a date is the v1 `term` ("2025 Fall" -> Fall). The halls in the summary lines are
the old script's five (common.SHARED_CYCLE_HALLS).
"""
import numpy as np
import pandas as pd

from common import OUT, SHARED_CYCLE_HALLS, cycle_position, hall_days, jaccard, load, rotating_services, term_by_date

SAMPLE_DIFFERENT_DAYS = 0.05

menu = load()
lunch_dinner = menu[menu["meal"].isin(["Lunch", "Dinner"])]
by_hall = hall_days(rotating_services(lunch_dinner))
season_of = {date: term.split()[1] for date, term in term_by_date(lunch_dinner).items()}
rng = np.random.default_rng(448)

rows = []
for hall in sorted(by_hall):
    days = []
    for date in sorted(by_hall[hall]):
        position = cycle_position(date)
        if position and position[0] in ("AY24-25", "AY25-26"):
            days.append((date, position, by_hall[hall][date]))
    for i, (date_a, (regime_a, _, cycle_a, day_a), dishes_a) in enumerate(days):
        for date_b, (regime_b, _, cycle_b, day_b), dishes_b in days[i + 1:]:
            if regime_a != regime_b:
                continue
            same_cycle_day = day_a == day_b
            if not same_cycle_day and rng.random() > SAMPLE_DIFFERENT_DAYS:
                continue
            rows.append((hall, regime_a, same_cycle_day, abs(cycle_a - cycle_b), jaccard(dishes_a, dishes_b),
                         season_of[date_a], season_of[date_b]))
pairs = pd.DataFrame(rows, columns=["hall", "regime", "same_cycle_day", "cycles_apart", "jaccard",
                                    "season_a", "season_b"])
pairs.to_csv(OUT / "cycle_model_eval.csv", index=False)

shared = pairs[pairs["hall"].isin(SHARED_CYCLE_HALLS)]
same = shared[shared["same_cycle_day"]]
print("same cycle day, mean Jaccard by cycles apart (halls:", ", ".join(SHARED_CYCLE_HALLS) + ")")
print(same.pivot_table(index="cycles_apart", columns="regime", values="jaccard", aggfunc="mean").round(2).head(12))
print("different cycle day:", shared[~shared["same_cycle_day"]].groupby("regime")["jaccard"].mean().round(3).to_dict())
fall_spring = same[(same["season_a"] == "Fall") & (same["season_b"] == "Spring")]
fall_fall = same[(same["season_a"] == "Fall") & (same["season_b"] == "Fall")]
print("same cycle day, fall vs spring:\n", fall_spring.groupby("regime")["jaccard"].agg(["mean", "size"]).round(2))
print("same cycle day, fall vs fall:\n", fall_fall.groupby("regime")["jaccard"].agg(["mean", "size"]).round(2))
print("same cycle day by hall (all halls):")
print(pairs[pairs["same_cycle_day"]].groupby(["regime", "hall"])["jaccard"].mean().round(2).unstack(0))
