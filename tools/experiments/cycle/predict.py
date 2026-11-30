"""Given an earlier menu, how much of a service's rotating menu could you have predicted?

Four predictors for a service (hall, meal, date), each an earlier service of the same hall and meal:
  yesterday       the previous service on record, if at most 3 days earlier
  last_week       the same weekday a week earlier (date - 7)
  one_cycle_ago   date - L, where L is the calendar cycle length in force (common.cycle_length_on)
  cycle_model     the latest earlier date with the same pause-aware cycle day (common.cycle_position;
                  academic year 2024-25 onward)
For each: recall (share of the service's rotating dishes that the predictor lists), precision
(share of the predictor's dishes that are served), and main_dish_hit (whether the predictor lists
the service's first-listed rotating dish).

The comparison table uses only services that have all of yesterday, last_week and one_cycle_ago,
so the three are measured on the same services; the cycle model is summarized on its own support.

Writes predict_services.csv (one row per service and predictor) and chart_data/predictability.csv
(hall x meal x academic year x predictor, plus all halls pooled).

    uv run tools/experiments/cycle/predict.py

Ported from analysis/cycle/predict.py (old table).
"""
from collections import defaultdict

import numpy as np
import pandas as pd

from common import (CHART_DATA, OUT, academic_year, ay_label, cycle_length_on, cycle_position, load,
                    rotating_services)

menu = load()
rotating = rotating_services(menu)
# Every service's dishes in listed order (the menu view is already ordered by position).
listed_order = menu.groupby(["hall", "meal", "dt"])["dish_key"].apply(list)

rows = []
for (hall, meal), by_date in rotating.items():
    dates = sorted(by_date)
    position = {date: cycle_position(date) for date in dates}
    dates_by_cycle_day = defaultdict(list)  # (regime, cycle day) -> dates, in order
    for date in dates:
        if position[date]:
            regime, _, _, cycle_day = position[date]
            dates_by_cycle_day[(regime, cycle_day)].append(date)

    for i, date in enumerate(dates):
        actual = by_date[date]
        main_dish = next((dish for dish in listed_order.get((hall, meal, date), []) if dish in actual), None)
        predictors = {}
        if i and (date - dates[i - 1]).days <= 3:
            predictors["yesterday"] = by_date[dates[i - 1]]
        predictors["last_week"] = by_date.get(date - pd.Timedelta(days=7))
        predictors["one_cycle_ago"] = by_date.get(date - pd.Timedelta(days=cycle_length_on(date)))
        if position[date]:
            regime, _, _, cycle_day = position[date]
            earlier_same_day = [d for d in dates_by_cycle_day[(regime, cycle_day)] if d < date]
            if earlier_same_day:
                predictors["cycle_model"] = by_date[earlier_same_day[-1]]
        for name, predicted in predictors.items():
            if predicted is None:
                continue
            rows.append(dict(hall=hall, meal=meal, date=date.date(), ay=academic_year(date), predictor=name,
                             n_actual=len(actual), n_predicted=len(predicted), hits=len(actual & predicted),
                             main_dish_hit=(main_dish in predicted) if main_dish else np.nan))
per_service = pd.DataFrame(rows)
per_service.to_csv(OUT / "predict_services.csv", index=False)


def scores(group: pd.DataFrame) -> pd.Series:
    return pd.Series({"services": len(group),
                      "precision": group["hits"].sum() / group["n_predicted"].sum(),
                      "recall": group["hits"].sum() / group["n_actual"].sum(),
                      "main_dish_hit": group["main_dish_hit"].mean()})


# Common support: the services that have yesterday, last_week and one_cycle_ago.
service = ["hall", "meal", "date"]
predictors_of = per_service.groupby(service)["predictor"].apply(set)
have_all_three = predictors_of[predictors_of.map(lambda names: {"yesterday", "last_week", "one_cycle_ago"} <= names)].index
common = per_service.set_index(service).loc[have_all_three].reset_index()

pooled = common.groupby(["ay", "meal", "predictor"]).apply(scores, include_groups=False).reset_index()
by_hall = common.groupby(["hall", "ay", "meal", "predictor"]).apply(scores, include_groups=False).reset_index()
chart = pd.concat([pooled.assign(scope="all halls"), by_hall.assign(scope="hall")])
chart["ay"] = chart["ay"].map(ay_label)
chart.round(3).to_csv(CHART_DATA / "predictability.csv", index=False)

print(pooled.round(2).to_string(index=False))
print("\ndinner recall by hall and predictor (common support, all years):")
dinner = common[common["meal"] == "Dinner"]
print(dinner.groupby(["hall", "predictor"]).apply(scores, include_groups=False)["recall"].unstack().round(2))
print("\ncycle model and one cycle ago, each on its own support:")
own_support = per_service[per_service["predictor"].isin(["cycle_model", "one_cycle_ago"])]
print(own_support.groupby(["ay", "meal", "predictor"]).apply(scores, include_groups=False).round(2))
