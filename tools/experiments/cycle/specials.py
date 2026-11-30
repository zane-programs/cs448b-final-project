"""Which days break the cycle?

(1) Event days: at the four halls that follow the cycle most strictly, a hall-day (rotating lunch
and dinner dishes, each marked with its meal) whose best Jaccard with the same hall one cycle
earlier or later is below 0.2, while the median of that measure over the surrounding 15 days is at
least 0.6. Dates where at least two of the four halls break at once are listed, with the first six
dinner dishes of the first such hall.
(2) Campus-wide one-day dishes: a dish served on exactly one date in an academic year, at 3 or
more halls that day.

Writes special_days.csv and event_dishes.csv.

    uv run tools/experiments/cycle/specials.py

Ported from analysis/cycle/specials.py (old table).
"""
import pandas as pd

from common import OUT, cycle_length_on, hall_days, jaccard, load, rotating_services

STRICT_HALLS = ["Arrillaga", "Wilbur", "Stern", "Florence Moore"]

menu = load()
by_hall = hall_days(rotating_services(menu[menu["meal"].isin(["Lunch", "Dinner"])]))

# (1) event days
frames = []
for hall in STRICT_HALLS:
    rows = []
    by_date = by_hall[hall]
    for date, dishes in by_date.items():
        L = cycle_length_on(date)
        neighbours = [date + pd.Timedelta(days=k) for k in (-L, L)]
        scores = [jaccard(dishes, by_date[day]) for day in neighbours if day in by_date]
        if scores:
            rows.append((hall, date, max(scores)))
    hall_scores = pd.DataFrame(rows, columns=["hall", "dt", "jaccard_cycle_neighbour"]).set_index("dt").sort_index()
    hall_scores["median_15d"] = hall_scores["jaccard_cycle_neighbour"].rolling("15D", center=True).median()
    frames.append(hall_scores.reset_index())
scores = pd.concat(frames)

breaks = scores[(scores["jaccard_cycle_neighbour"] < 0.2) & (scores["median_15d"] >= 0.6)]
special = breaks.groupby("dt")["hall"].agg(n_strict_halls="size", halls=lambda halls: ",".join(halls)).reset_index()
special = special[special["n_strict_halls"] >= 2]
special["weekday"] = special["dt"].dt.day_name()


def dinner_sample(date: pd.Timestamp, hall: str) -> str:
    dinner = menu[(menu["dt"] == date) & (menu["hall"] == hall) & (menu["meal"] == "Dinner")]
    return "; ".join(dinner.sort_values("position")["dish_name"].head(6))


special["dinner_sample"] = [dinner_sample(row.dt, row.halls.split(",")[0]) for row in special.itertuples()]
special.to_csv(OUT / "special_days.csv", index=False)
pd.set_option("display.max_colwidth", 120)
print(special.to_string(index=False))

# (2) campus-wide one-day dishes
per_year = menu.groupby(["ay", "dish_key"]).agg(n_dates=("dt", "nunique"), n_halls=("hall", "nunique"),
                                                 date=("dt", "min"), dish_name=("dish_name", "first"),
                                                 meal=("meal", "first"))
one_day = per_year[(per_year["n_dates"] == 1) & (per_year["n_halls"] >= 3)].reset_index().sort_values("date")
one_day.to_csv(OUT / "event_dishes.csv", index=False)
print(one_day.groupby("date").agg(n=("dish_name", "size"), halls=("n_halls", "max"),
                                  dishes=("dish_name", lambda names: "; ".join(names.head(5)))).to_string())
