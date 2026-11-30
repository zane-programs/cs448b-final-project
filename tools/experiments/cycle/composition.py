"""How much of a menu is staples, rotating dishes and one-offs, each fall?

For each fall, a window of exactly two cycles from a cycle start, so that a rotating dish has the
chance to appear twice whatever the cycle length. Within each hall, meal and window, every dish
is put in one class:
  staple    listed on at least 50% of the window's service days
  rotating  listed at least twice (and less than 50%)
  once      listed exactly once (it did not come back one cycle later)
Per hall and meal (with at least one cycle's worth of service days): dishes per service, the share
of listed slots in each class, the number of distinct dishes in each class, and the number of
distinct non-staple dishes in the first cycle (the size of the rotating menu).

Writes composition.csv, composition_examples.csv (the most frequent dishes of each class) and
chart_data/meal_composition.csv (means over halls, per window and meal).

    uv run tools/experiments/cycle/composition.py

Ported from analysis/cycle/composition.py (old table). The classes are this script's own,
computed inside each two-cycle window, not the v1 `is_always_on` (which is per term): the result
depends on the window being exactly two cycles. Change: the `sources` column is now read from the
data (every source in the window) instead of a hand-written label.
"""
import numpy as np
import pandas as pd

from common import CHART_DATA, OUT, load

# (label, cycle length, first day of the window)
WINDOWS = [("2022 fall", 21, "2022-09-19"), ("2023 fall", 21, "2023-10-09"), ("2024 fall", 28, "2024-09-23"),
           ("2025 fall", 35, "2025-09-22"), ("2026 fall", 35, "2026-09-14")]
CLASSES = ("staple", "rotating", "once")

menu = load()
rows, examples = [], []
for label, L, first in WINDOWS:
    first = pd.Timestamp(first)
    last = first + pd.Timedelta(days=2 * L - 1)
    window = menu[(menu["dt"] >= first) & (menu["dt"] <= last)]
    sources = ", ".join(sorted(window["source"].unique()))
    for (hall, meal), group in window.groupby(["hall", "meal"]):
        n_days = group["dt"].nunique()
        if n_days < L:
            continue  # less than one cycle's worth of services: too little to classify
        days_listed = group.groupby("dish_key")["dt"].nunique()
        dish_class = pd.Series(np.where(days_listed / n_days >= 0.5, "staple",
                                        np.where(days_listed >= 2, "rotating", "once")), index=days_listed.index)
        slots = group["dish_key"].map(dish_class).value_counts()
        first_cycle = group[group["dt"] < first + pd.Timedelta(days=L)]
        rotating_menu_size = first_cycle[first_cycle["dish_key"].map(dish_class) != "staple"]["dish_key"].nunique()
        rows.append(dict(window=label, cycle_length=L, hall=hall, meal=meal, service_days=n_days, sources=sources,
                         dishes_per_service=len(group) / n_days,
                         **{f"slots_{name}": slots.get(name, 0) / len(group) for name in CLASSES},
                         **{f"distinct_{name}": int((dish_class == name).sum()) for name in CLASSES},
                         nonstaple_dishes_first_cycle=rotating_menu_size))
        names = group.drop_duplicates("dish_key").set_index("dish_key")["dish_name"]
        for name in CLASSES:
            most_listed = days_listed[dish_class == name].sort_values(ascending=False)
            examples.append(dict(window=label, hall=hall, meal=meal, dish_class=name,
                                 examples="; ".join(f"{names[key]} ({most_listed[key]}/{n_days})"
                                                    for key in most_listed.index[:8])))
composition = pd.DataFrame(rows)
composition.to_csv(OUT / "composition.csv", index=False)
pd.DataFrame(examples).to_csv(OUT / "composition_examples.csv", index=False)

numbers = ["service_days", "dishes_per_service", "slots_staple", "slots_rotating", "slots_once", "distinct_staple",
           "nonstaple_dishes_first_cycle"]
print(composition.groupby(["window", "meal"])[numbers].mean().round(2).to_string())
dinner = composition[composition["meal"] == "Dinner"]
for column in ("slots_once", "nonstaple_dishes_first_cycle", "dishes_per_service", "distinct_staple"):
    print(column)
    print(dinner.pivot_table(index="hall", columns="window", values=column).round(2))

group_by = ["window", "cycle_length", "sources", "meal"]
chart = composition.groupby(group_by)[["dishes_per_service", "slots_staple", "slots_rotating", "slots_once",
                                       "distinct_staple", "nonstaple_dishes_first_cycle"]].mean().reset_index()
chart["n_halls"] = composition.groupby(group_by).size().values
chart.round(3).to_csv(CHART_DATA / "meal_composition.csv", index=False)
